"""Granite Ridge DDR5 editor. Firmware AOD only, no raw SMN access."""

import json, os, datetime, tempfile, threading
from dataclasses import dataclass
from PySide6.QtCore import QObject, Signal, Property, Slot
import zen, tuning

# Restrict writes to known AOD Set methods with independent UMC readback.
# Never take a method identifier or a firmware command from an input file.
GROUPS = (
    ("Clock", ((0x20001, "Mem Clock", "MCLK", "mclk_mhz"),)),
    (
        "Primary timings",
        (
            (0x20002, "Tcl", "tCL", "tcl"),
            (0x2003B, "Trcd", "tRCD", "trcd_rd", "trcd_wr"),
            (0x20006, "Trp", "tRP", "trp"),
            (0x20005, "Tras", "tRAS", "tras"),
            (0x20009, "Trc", "tRC", "trc"),
            (0x20010, "Twr", "tWR", "twr"),
        ),
    ),
    (
        "Secondary timings",
        (
            (0x2003C, "Trfc1", "tRFC1", "trfc1"),
            (0x2000B, "Trfc2", "tRFC2", "trfc2"),
            (0x2003D, "TrfcSb", "tRFCsb", "trfcsb_or_4"),
            (0x20015, "Trtp", "tRTP", "trtp"),
            (0x2000E, "TrrdS", "tRRDS", "trrds"),
            (0x2000F, "TrrdL", "tRRDL", "trrdl"),
            (0x2000D, "Tfaw", "tFAW", "tfaw"),
            (0x20011, "TwtrS", "tWTRS", "twtrs"),
            (0x20012, "TwtrL", "tWTRL", "twtrl"),
        ),
    ),
    (
        "Turnaround timings",
        (
            (0x20017, "TrdrdScL", "tRDRDSCL", "trdrdscl"),
            (0x20016, "TrdrdSc", "tRDRDSC", "trdrdsc"),
            (0x20018, "TrdrdSd", "tRDRDSD", "trdrdsd"),
            (0x20019, "TrdrdDd", "tRDRDDD", "trdrddd"),
            (0x2001B, "TwrwrScL", "tWRWRSCL", "twrwrscl"),
            (0x2001A, "TwrwrSc", "tWRWRSC", "twrwrsc"),
            (0x2001C, "TwrwrSd", "tWRWRSD", "twrwrsd"),
            (0x2001D, "TwrwrDd", "tWRWRDD", "twrwrdd"),
            (0x2001E, "Trdwr", "tRDWR", "trdwr"),
            (0x2001F, "Twrrd", "tWRRD", "twrrd"),
        ),
    ),
    (
        "DDR5 Nitro",
        (
            (0x2004D, "Nitro RX", "RX data", "nitro_rx_data"),
            (0x2004E, "Nitro TX", "TX data", "nitro_tx_data"),
            (0x2004F, "Nitro Control Line", "Control line", "nitro_ctrl_line"),
        ),
    ),
    ("Power management", ((0x20025, "PowerDwonEn", "Power down", "power_down_en"),)),
)
SPEC = {n: (name, label, keys) for _, rows in GROUPS for n, name, label, *keys in rows}
MCLK = 0x20001


@dataclass(frozen=True)
class Field:
    current: int
    low: int
    high: int
    step: int
    choices: tuple

    def check(self, x):
        tuning.checked(x, self.low, self.high)
        if (self.choices and x not in self.choices) or (x - self.low) % self.step:
            raise ValueError("Value is outside the firmware step or frequency list.")
        return x


def identify(info):
    if info.get("dram_type") != "DDR5":
        raise ValueError("DDR5 required.")
    aod = info.get("aod") or {}
    if not (
        aod.get("available") is True
        and aod.get("version") == 6
        and aod.get("command_buffer_supported") is True
    ):
        raise ValueError("No supported AOD v6 command buffer.")
    params = aod.get("parameters", [])
    rows = {p["id"]: p for p in params}
    if len(rows) != len(params) or rows.get(0x10003, {}).get("current") != 0:
        raise ValueError("Firmware control disabled or ambiguous.")
    channels = sorted(info.get("umc_channels") or [], key=lambda c: c["channel"])
    if [c["channel"] for c in channels] != [0, 1]:
        raise ValueError("Both DDR5 channel readings are required.")
    return rows, channels


def observed(ident, channels):
    return [c.get(k) for c in channels for k in SPEC[ident][2]]


def fields(info):
    params, channels = identify(info)
    result = {}
    for ident, (name, _, _) in SPEC.items():
        p = params.get(ident) or {}
        if p.get("name") != "Set " + name:
            continue
        current = p.get("current")
        if type(current) != int or any(v != current for v in observed(ident, channels)):
            continue
        bounds = p.get("bounds") or {}
        try:
            if "Discrete" in bounds:
                options = tuple(sorted(set(bounds["Discrete"]["options"])))
                if not options or any(type(k) != int or k < 0 or k > 6000 for k in options):
                    continue
                if ident == MCLK and min(options) < 1000:
                    continue
                f = Field(current, min(options), max(options), 1, options)
            else:
                if ident == MCLK:
                    continue
                b = bounds["Range"]
                f = Field(
                    current,
                    tuning.checked(b["min"], 0, 4095),
                    tuning.checked(b["max"], 1, 4095),
                    tuning.checked(b["step"], 1, 4095),
                    (),
                )
            f.check(current)
            if f.high > f.low:
                result[ident] = f
        except (KeyError, TypeError, ValueError):
            continue
    if not result:
        raise ValueError("No matching AOD and live controller readings.")
    return result


def snapshot():
    return zen.read("memory", "get", "--all-channels", "--aod-params")


def command(base, proposed):
    if not proposed:
        raise ValueError("No RAM changes.")
    args = ["memory", "set"]
    for ident, value in proposed.items():
        if type(ident) != int or ident not in SPEC or ident not in base:
            raise ValueError("Unverified memory parameter.")
        base[ident].check(value)
        args += ["--param", f"0x{ident:x}={value}"]
    return args


def preview(base, changes):
    args = command(base, changes)
    result = zen.read(*args, "--dry-run")
    operations = result.get("operations") or []
    if (
        result.get("action") != "memory set"
        or result.get("dry_run") is not True
        or result.get("applied") is not False
        or len(operations) != len(changes)
    ):
        raise ValueError("Firmware preview missing or incomplete.")
    # Verify ZenSMU resolved the exact AOD method, current value and arguments.
    pending = changes.copy()
    for row in operations:
        argv = row.get("args") or []
        if len(argv) != 6 or argv[0] not in pending:
            raise ValueError("Unexpected AOD parameter.")
        ident = argv[0]
        if (
            row.get("opcode") != 5
            or argv != [ident, pending[ident], 0, 0, 0, 0]
            or str(row.get("current")) != str(base[ident].current)
            or str(row.get("target")) != str(pending[ident])
        ):
            raise ValueError("AOD preview changed. Read RAM again.")
        del pending[ident]
    return args


def verified_plan(groups, base, changes):
    curves, t = tuning.status(groups)
    if len(curves) != 8 or t.get("locked"):
        raise ValueError("Firmware or CPU map unavailable.")
    live = fields(snapshot())
    if live != base:
        raise ValueError("Memory settings changed. Discard edits and read RAM again.")
    if any(k not in base or v == base[k].current for k, v in changes.items()):
        raise ValueError("Review only changed RAM fields.")
    return preview(base, changes)


def description(base, changes):
    def value(ident, v):
        if ident == MCLK:
            return f"{v} MHz ({2 * v} MT/s)"
        if ident == 0x20025:
            return "On" if v else "Off"
        return str(v)

    return "\n".join(
        f"{SPEC[k][1]}      {value(k, base[k].current)} → {value(k, v)}" for k, v in changes.items()
    )


def compare(info, changes):
    bios, channels = identify(info)
    pending = []
    missing = []
    for k, v in changes.items():
        if any(x != v for x in observed(k, channels)):
            pending.append(SPEC[k][1])
        if bios.get(k, {}).get("current") != v:
            missing.append(SPEC[k][1])
    text = []
    if pending:
        text.append("Unconfirmed on DDR5 channels  ·  " + ", ".join(pending))
    if missing:
        text.append("AOD mismatch  ·  " + ", ".join(missing))
    return "\n".join(text) or "Verified in AOD and on both memory channels."


def store(path, values):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(values, tmp, indent=2)
    os.replace(tmp.name, path)


def apply(groups, base, changes, path):
    args = verified_plan(groups, base, changes)
    # Record the pre-change values locally. No automatic rollback or boot action.
    journal = dict(
        time=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        before={k: v.current for k, v in base.items()},
        requested=changes,
        description=description(base, changes),
    )
    store(path, journal)
    done = json.loads(tuning.call([tuning.PK, tuning.ZEN, *args, "--yes", "--json"], timeout=None))
    if (
        done.get("applied") is not True
        or done.get("dry_run") is not False
        or done.get("rolled_back") is not False
    ):
        raise RuntimeError("Unconfirmed RAM write. Check BIOS settings.")
    info = snapshot()
    return info, compare(info, changes)


def diagnostic(groups):
    active, t = tuning.status(groups)
    if len(active) != 8 or t.get("locked"):
        raise ValueError("Firmware control unavailable.")
    data = snapshot()
    base = fields(data)
    preview(base, {k: f.current for k, f in base.items()})
    if fields(snapshot()) != base:
        raise ValueError("RAM values changed while checking.")
    return dict(
        dram=data["dram_type"],
        channels=len(data["umc_channels"]),
        aod=data["aod"]["version"],
        validated={SPEC[k][1]: v.current for k, v in base.items()},
        dry_run_operations=len(base),
        writes=0,
    )


class Editor(QObject):
    refreshed = Signal()
    changed = Signal()
    complete = Signal(object)
    reviewReady = Signal(str)
    changes = Property(int, lambda s: len(s.draft), notify=changed)
    status = Property(str, lambda s: s.message, notify=changed)
    details = Property(str, lambda s: s.detailsText, notify=refreshed)
    speed = Property(
        str,
        lambda s: (
            f"{2 * s.base[MCLK].current} → {2 * s.draft[MCLK]} MT/s"
            if MCLK in s.draft
            else f"{2 * s.base[MCLK].current} MT/s"
            if MCLK in s.base
            else ""
        ),
        notify=changed,
    )
    groups = Property("QVariantList", lambda s: s.model(), notify=refreshed)
    last = Property(str, lambda s: s.lastText, notify=refreshed)

    def __init__(self, host, root):
        super().__init__(host)
        self.host = host
        self.generation = 0
        self.root = root / "zensmu" / "ram"
        self.base = {}
        self.draft = {}
        self.review = None
        self.detailsText = self.lastText = self.message = ""
        self.complete.connect(self.finish)

    def model(self):
        result = []
        for title, items in GROUPS:
            rows = []
            for ident, _, label, *_ in items:
                f = self.base.get(ident)
                if f is None:
                    continue
                rows.append(
                    dict(
                        iConfigID=ident,
                        strDisplayName=label,
                        strTooltip="Memory clock"
                        if ident == MCLK
                        else "Power down (0 off, 1 on)"
                        if ident == 0x20025
                        else label,
                        varTuningVal=self.draft.get(ident, f.current),
                        current=f.current,
                        strUnitsTuning="MHz" if ident == MCLK else "",
                        iDataType=1,
                        strUnitsMetrics="",
                        varlDataBuffer=list(f.choices),
                        bReadBufferValues=bool(f.choices),
                        varMinValue=f.low,
                        varMaxValue=f.high,
                        varStepSize=f.step,
                        bMemMappingReq=False,
                        bBufferListInReverseOrder=False,
                        iDecimalPrecision=0,
                    )
                )
            if rows:
                result.append(
                    dict(
                        generation=self.generation,
                        strMemoryControlGroupName=title,
                        listMemoryControl=rows,
                    )
                )
        return result

    def renew(self):
        # A QML spin box owns edited text. Even a discarded draft equal to
        # the original model must instantiate fresh controls.
        self.generation += 1
        self.refreshed.emit()

    @Slot(int, int)
    def edit(self, ident, value):
        if self.host.busy or ident not in self.base:
            return
        try:
            f = self.base[ident]
            f.check(value)
        except ValueError as exc:
            self.message = str(exc)
            self.renew()
            self.changed.emit()
            return
        if value == f.current:
            self.draft.pop(ident, None)
        else:
            self.draft[ident] = value
        self.review = None
        self.message = ""
        self.changed.emit()

    @Slot()
    def discard(self):
        if self.host.busy:
            return
        self.draft = {}
        self.review = None
        self.message = ""
        self.renew()
        self.changed.emit()

    @Slot()
    def cancel(self):
        self.review = None

    @Slot(str)
    def action(self, kind):
        host = self.host
        if (
            kind not in ("read", "review", "apply", "check")
            or host.running
            or host.busy
            or host.tools.loading
        ):
            return
        if not host.ready or not tuning.detection(host.s.supported)[0]:
            host.notify("Ryzen SMU unavailable.")
            return
        if kind == "read" and self.draft:
            return
        base = self.base.copy()
        edits = self.draft.copy()
        if kind == "apply" and self.review != (base, edits):
            return
        self.review = None
        host._busy = True
        self.message = {
            "read": "Reading RAM…",
            "check": "Checking AOD…",
            "review": "Validating…",
            "apply": "Waiting for firmware…",
        }[kind]
        self.changed.emit()
        host.change.emit()

        def run():
            try:
                if kind == "read":
                    result = snapshot()
                elif kind == "review":
                    verified_plan(host.s.cores, base, edits)
                    result = (base, edits)
                elif kind == "check":
                    result = diagnostic(host.s.cores)
                else:
                    result = apply(host.s.cores, base, edits, self.root / "last-request.json")
                msg = (kind, result, "")
            except Exception as exc:
                msg = (kind, None, str(exc)[:350])
            self.complete.emit(msg)

        threading.Thread(target=run, daemon=True).start()

    def update(self, info):
        self.lastText = ""
        self.detailsText = ""
        self.base = {}
        self.draft = {}
        self.host.tools.mem = zen.memory_table(info)
        self.host.tools.changed.emit()
        rates = info.get("clocks") or {}
        voltages = info.get("aod_summary") or {}
        self.detailsText = "     ·     ".join(
            [
                k + " " + zen.display(rates.get(key), " MHz")
                for k, key in (("UCLK", "uclk_mhz"), ("FCLK", "fclk_mhz"))
            ]
            + [
                k + " " + zen.display(voltages.get(key), " mV")
                for k, key in (
                    ("VDDIO", "mem_vddio_mv"),
                    ("VDDQ", "mem_vddq_mv"),
                    ("VPP", "mem_vpp_mv"),
                )
            ]
        )
        self.base = fields(info)
        try:
            last = json.loads((self.root / "last-request.json").read_text())
            changes = {int(k): v for k, v in last["requested"].items()}
            self.lastText = (
                last["time"]
                + "\n"
                + description(
                    {k: Field(last["before"][str(k)], 0, 0, 1, ()) for k in changes}, changes
                )
                + "\n\n"
                + compare(info, changes)
            )
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass

    @Slot(object)
    def finish(self, item):
        kind, result, error = item
        self.host._busy = False
        self.message = ""
        prompt = ""
        notice = ""
        try:
            if error:
                if kind == "apply":
                    self.draft = {}
                    self.base = {}
                    self.detailsText = ""
                    self.lastText = ""
                    notice = error + "\n\nRead RAM again before retrying."
                if kind == "read":
                    self.base = {}
                    self.detailsText = ""
                    self.lastText = ""
                self.message = error
            elif kind == "review":
                self.review = result
                prompt = description(*result)
            elif kind == "check":
                self.message = f"{result['dry_run_operations']} AOD dry runs passed"
            elif kind == "read":
                self.update(result)
            else:
                info, notice = result
                self.update(info)
                if "Unconfirmed" in notice or "mismatch" in notice:
                    notice += (
                        "\n\nFirmware may defer or ignore changes. Check BIOS before retrying."
                    )
        except Exception as exc:
            self.message = str(exc)[:250]
        if kind in ("apply", "read"):
            self.renew()
        self.changed.emit()
        self.host.change.emit()
        if prompt:
            self.reviewReady.emit(prompt)
        if notice:
            self.host.notify(notice)
