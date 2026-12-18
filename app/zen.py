"""ZenSMU 0.13.9 integration. Use the upstream typed command interfaces, never raw SMU calls."""

from pathlib import Path
import datetime, json, math, os, signal, tempfile, threading, time, tomllib
from PySide6.QtCore import QObject, Property, Signal, Slot, QProcess, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
import tuning

ZEN = tuning.ZEN
WORKLOADS = ("mixed", "integer", "fp", "cache", "memory", "transient")
FORMATS = ("csv", "jsonl", "pts")
FIELDS = ("ppt_w", "tdc_a", "edc_a", "tctl_c", "scalar", "fmax_mhz")
HISTORY = (
    ("ppt_value_w", "ppt_limit_w"),
    ("tdc_value_a", "tdc_limit_a"),
    ("edc_value_a", "edc_limit_a"),
    ("tctl_value_c", "tctl_limit_c"),
)
CLOCKS = (("mclk_mhz", "MCLK"), ("uclk_mhz", "UCLK"), ("fclk_mhz", "FCLK"))
RAILS = (
    ("vddcr_soc_v", "SoC"),
    ("vddcr_misc_v", "Misc"),
    ("cldo_vddp_v", "VDDP"),
    ("cldo_vddg_iod_v", "VDDG IOD"),
    ("cldo_vddg_ccd_v", "VDDG CCD"),
)
TIMINGS = (
    ("data_rate_mts", "Data rate · MT/s"),
    ("tcl", "CAS latency · tCL"),
    ("trcd_rd", "tRCD RD"),
    ("trcd_wr", "tRCD WR"),
    ("trp", "tRP"),
    ("tras", "tRAS"),
    ("trc", "tRC"),
    ("tcwl", "tCWL"),
    ("trefi", "tREFI"),
    ("trfc1", "tRFC1"),
    ("trfc2", "tRFC2"),
    ("trfcsb_or_4", "tRFCsb"),
    ("tfaw", "tFAW"),
    ("trrds", "tRRDS"),
    ("trrdl", "tRRDL"),
    ("twtrs", "tWTRS"),
    ("twtrl", "tWTRL"),
    ("twr", "tWR"),
    ("trtp", "tRTP"),
    ("trdrdscl", "tRDRDSCL"),
    ("twrwrscl", "tWRWRSCL"),
    ("trdwr", "tRDWR"),
    ("twrrd", "tWRRD"),
    ("cmd_2t", "Command rate"),
    ("gear_down_mode", "Gear down"),
    ("power_down_en", "Power down"),
    ("ecc_enabled", "ECC"),
    ("bank_group_swap", "Bank group swap"),
    ("refresh_mode", "Refresh mode"),
)


def stamp():
    return datetime.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S-%f")


def read(*argv):
    return json.loads(tuning.call([ZEN, *map(str, argv), "--json"], timeout=12))


def clean(v):
    return type(v) in (float, int) and math.isfinite(v)


def display(v, unit="", places=0):
    if v is None:
        return "—"
    if type(v) == bool:
        return "On" if v else "Off"
    return (f"{v:.{places}f}" if clean(v) else str(v)) + unit


def measurements(values):
    return [{"key": name, "value": display(values.get(k), " MHz")} for k, name in CLOCKS] + [
        {"key": name, "value": display(values.get(k), " V", 3)} for k, name in RAILS
    ]


def memory_table(m):
    channels = m.get("umc_channels", [])
    rows = []
    for field, name in TIMINGS:
        values = [c.get(field) for c in channels]
        if all(v is None for v in values):
            continue
        cells = [
            ("2T" if v else "1T") if field == "cmd_2t" and type(v) == bool else display(v)
            for v in values
        ]
        rows.append({"label": name, "cells": cells, "differs": len(set(cells)) > 1})
    modules = []
    for m0 in m.get("spd_modules") or []:
        validated = []
        ignored = 0
        reason = ""
        for p in m0.get("profiles", []):
            rate = p.get("data_rate_mts")
            if (
                not clean(rate)
                or (m0.get("dram_type") == "DDR5" and not 1600 <= rate <= 12000)
                or m0.get("crc_valid") is False
            ):
                reason = (
                    "SPD integrity check failed"
                    if m0.get("crc_valid") is False
                    else f"Invalid SPD rate · {display(rate, ' MT/s')}"
                )
                ignored += 1
                continue
            timings = "–".join(display(p.get(k)) for k in ("tcl", "trcd", "trp", "tras"))
            validated.append(
                f"{p['name']}    ·    {timings}    ·    {display(p.get('vdd_v'), ' V', 2)}"
            )
        modules.append(
            {
                "slot": str(m0.get("slot") or "SPD"),
                "part": str(m0.get("part_number") or "Unknown module"),
                "size": display(m0.get("capacity_gb"), " GB"),
                "temp": display(m0.get("temp_c"), " °C", 1),
                "profiles": validated,
                "ignored": ignored,
                "reason": reason,
            }
        )
    return dict(
        channels=[f"Channel {c['channel']}" for c in channels],
        rows=rows,
        modules=modules,
        dram=m.get("dram_type") or "Memory",
        ratio=m.get("clocks", {}).get("mem_uclk_ratio") or "—",
        measured=measurements(m.get("clocks", {})),
    )


def inspect_system():
    d = read("doctor")
    info = read("info")
    driver = read("driver", "status")
    status = read("status")
    data = status.get("pbo") or {}
    ranks = dict(data.get("core_perf_scores") or [])
    cores = sorted(info["topology"]["cores"], key=lambda c: ranks.get(c["index"], 99))
    curve = {r["core_index"]: r["margin"] for r in (status.get("co") or {}).get("cores", [])}
    ordered = [
        dict(
            core=c["index"],
            rank=display(ranks.get(c["index"])),
            threads=" / ".join(str(n) for n in c["linux_cpus"]),
            margin=display(curve.get(c["index"])),
        )
        for c in cores
    ]
    fields = [
        ("Driver", driver.get("drv_version")),
        ("SMU", info["driver"].get("smu_version")),
        ("Boot guard", "Tripped" if status.get("guard_tripped") else "Clear"),
        ("Autoload", driver.get("autoload_configured")),
    ]
    for label, key in [("CPU tuning", "overclockable"), ("EXPO flag", "expo_active")]:
        fields.append((label, (data.get("flags") or {}).get(key)))
    shaper = status.get("curve_shaper")
    fields.append(("Curve Shaper", "Readable" if shaper else "Unavailable"))
    fields.append(("iGPU curve", (status.get("co") or {}).get("igpu")))
    fused = data.get("fused") or {}
    limits = []
    for (k, unit, *_), field, tag in zip(
        tuning.FIELDS,
        ("ppt_w", "vdd_tdc_a", "edc_a", "tjmax_c"),
        ("ppt_limit_w", "tdc_limit_a", "edc_limit_a", "tctl_limit_c"),
    ):
        unit = "°C" if unit == "C" else unit
        limits.append(
            dict(
                label=k,
                base=display(fused.get(field), " " + unit),
                current=display((status.get("telemetry") or {}).get(tag), " " + unit),
            )
        )
    try:
        cfg = read("persist", "status")
        fields.extend(
            [
                ("Apply at boot", cfg.get("service_enabled")),
                ("Enforcement", cfg.get("enforce_service_enabled")),
            ]
        )
    except Exception:
        pass
    checks = [
        dict(title=row["name"], status=row["status"], detail=row["message"]) for row in d["checks"]
    ]
    try:
        for c in read("conflicts", "status").get("conflicts", {}).get("conflicts", []):
            detail = c.get("detail", "")
            if detail and "root-only" not in detail:
                checks.append(
                    dict(
                        title=str(c.get("kind") or "Platform check"),
                        status=str(c.get("severity") or "info"),
                        detail=detail,
                    )
                )
    except Exception:
        pass
    return dict(
        name=info.get("codename_name", "CPU"),
        cores=ordered,
        limits=limits,
        checks=checks,
        boost=display(data.get("fmax_mhz"), " MHz"),
        scalar=display(data.get("scalar"), "×", 1),
        fields=[dict(key=k, value=display(v)) for k, v in fields],
        kernel=driver["kernel_release"],
        shaper=str(status.get("curve_shaper_error") or ""),
    )


RECORD_METRICS = (
    ("ppt_value_w", "ppt_w", "Package power", "W", 1),
    ("tdc_value_a", "tdc_a", "Sustained current", "A", 1),
    ("edc_value_a", "edc_a", "Peak current", "A", 1),
    ("tctl_value_c", "tctl_c", "Temperature", "°C", 1),
    *((k, k, label, "MHz", 0) for k, label in CLOCKS),
    *((k, k, label, "V", 3) for k, label in RAILS),
)


def local_file(folder, name, suffixes, maximum):
    if not isinstance(name, str) or Path(name).name != name or not name.endswith(suffixes):
        raise ValueError("Choose a file in the requested folder.")
    path = folder / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("File missing, linked or larger than the supported size.")
    return path


def recording_stats(folder, name):
    import csv

    path = local_file(folder, name, (".csv", ".jsonl"), 32 * 1024 * 1024)
    stats = [[0, 0, float("-inf")] for _ in RECORD_METRICS]
    start = end = None
    count = 0
    with path.open(encoding="utf-8-sig", newline="") as handle:
        stream = (
            csv.DictReader(handle)
            if path.suffix == ".csv"
            else (json.loads(line) for line in handle if line.strip())
        )
        for row in stream:
            if not isinstance(row, dict) or "timestamp_unix_ms" not in row:
                raise ValueError("Choose a ZenSMU CSV or JSONL recording.")
            epoch = int(row["timestamp_unix_ms"])
            if start is None:
                start = epoch
            if end is not None and epoch < end:
                raise ValueError("Recording timestamps are out of order.")
            end = epoch
            count += 1
            if count > 100000:
                raise ValueError("Compare up to 100,000 samples per file.")
            for stat, (key, alternate, *_) in zip(stats, RECORD_METRICS):
                v = row.get(key, row.get(alternate))
                if v in (None, ""):
                    continue
                v = float(v)
                if not math.isfinite(v) or abs(v) > 100000:
                    raise ValueError("Invalid telemetry value.")
                stat[0] += 1
                stat[1] += v
                stat[2] = max(stat[2], v)
    if not any(s[0] for s in stats):
        raise ValueError("No supported readings in this file.")
    return dict(
        name=name,
        count=count,
        seconds=round((end - start) / 1000, 2),
        stats=[(total / n, peak) if n else None for n, total, peak in stats],
    )


def compare_recordings(folder, names):
    if not 1 <= len(names) <= 2:
        raise ValueError("Select one or two recordings.")
    logs = [recording_stats(folder, n) for n in names]
    rows = []
    for i, (_, _, label, unit, places) in enumerate(RECORD_METRICS):
        series = [log["stats"][i] for log in logs]
        if not any(series):
            continue
        values = []
        for pair in series:
            values.extend([display(x, "", places) for x in pair] if pair else ["—", "—"])
        if len(series) == 2:
            difference = round(series[1][0] - series[0][0], places) if all(series) else None
            values.append(
                f"{difference:+.{places}f}"
                if difference
                else display(difference or (0 if difference is not None else None), "", places)
            )
        rows.append(dict(name=f"{label} · {unit}", values=values))
    return dict(
        rows=rows,
        names=names,
        summary="     /     ".join(
            f"{'AB'[i]}    {l['count']:,} samples over {l['seconds']:g} s"
            for i, l in enumerate(logs)
        ),
    )


def profile_result(folder, name, groups):
    # Imported files are untrusted data. Work with a bounded private copy.
    src = local_file(folder, name, (".toml",), 262144)
    data = src.read_bytes()
    values = tomllib.loads(data.decode("utf-8"))
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        local = Path(tmp) / "profile.toml"
        local.write_bytes(data)
        validation = read("profile", "validate", local)
        if validation.get("valid") is not True:
            raise ValueError("ZenSMU rejected this profile.")
        result = read("profile", "diff", local)
    target = values.get("target", {})
    if target.get("codename") not in (None, "granite-ridge") or target.get(
        "physical_cores"
    ) not in (None, len(groups)):
        raise ValueError("Profile targets a different processor or core count.")
    co, t = tuning.status(groups)
    if len(co) != len(groups):
        raise ValueError("Readback of all current CPU curves is required.")
    curve = values.get("curve_optimizer") or {}
    all_val = curve.get("all", curve.get("all_cores"))
    per = curve.get("per_core") or {}
    mode = 2 if per else 1 if all_val is not None else 0
    if any(key not in {str(i) for i in range(len(co))} for key in per):
        raise ValueError("Unrecognized core index in TOML.")
    offsets = [per.get(str(i), all_val if all_val is not None else v) for i, v in enumerate(co)]
    limits = [values.get("pbo", {}).get(k, 0) for k in FIELDS]
    staged = None
    note = ""
    if mode or any(limits):
        try:
            staged = tuning.validate(
                dict(mode=1, linux=1, curve=mode, per=offsets, all=all_val or 0, limits=limits),
                len(groups),
            )
            if any(limits):
                tuning.plan("pbo", staged, len(groups), t)
        except ValueError as ex:
            staged = None
            note = str(ex)
    else:
        note = "This file has no CPU curve or PBO settings to copy."
    diffs = [
        dict(name=str(r["field"]), now=display(r.get("current")), want=display(r.get("desired")))
        for r in result.get("diffs", [])
    ]
    overview = [
        dict(key=k, value=display(v, " " + ("°C" if unit == "C" else unit)))
        for (k, unit, *_), v in zip(tuning.FIELDS, limits)
        if v
    ]
    if curve.get("igpu") is not None:
        overview.append(dict(key="iGPU curve", value=display(curve.get("igpu"))))
    return dict(
        name=name,
        diffs=diffs,
        staged=staged,
        note=note,
        identical=result.get("identical") is True,
        overview=overview,
        margins=", ".join(str(v) for v in offsets) if mode else "",
    )


def bench_plan(index, scope, seconds, passes, cores, threads, percent=0):
    tuning.checked(index, 0, len(WORKLOADS))
    tuning.checked(seconds, 1, 300)
    tuning.checked(passes, 1, 5)
    if index == len(WORKLOADS):
        tuning.checked(scope, 1, threads)
        if type(percent) is not int or percent not in (0, 10, 20, 30, 50):
            raise ValueError("Unknown memory allocation.")
        size = ["--mem-percent", str(percent)] if percent else []
        footprint = (
            f"{percent}% available" if percent else f"{scope * (128 if scope <= 2 else 32)} MiB"
        )
        return (
            [
                ZEN,
                "memory",
                "test",
                "--threads",
                str(scope),
                "--duration",
                str(seconds) + "s",
                *size,
                "--json",
            ],
            "DRAM verification",
            f"{scope} thread" + ("s" if scope > 1 else "") + f" · {footprint}",
            seconds,
        )
    tuning.checked(scope, 0, cores)
    target = [] if not scope else ["--cores", str(scope - 1)]
    duration = seconds * passes * (cores if not scope else 1)
    if duration > 3600:
        raise ValueError("Choose a shorter test. The whole run can last up to one hour.")
    return (
        [
            ZEN,
            "test",
            *target,
            "--workload",
            WORKLOADS[index],
            "--passes",
            str(passes),
            "--duration",
            f"{seconds}s",
            "--json",
        ],
        "Core cycle · " + WORKLOADS[index],
        ("All physical cores" if not scope else f"Core {scope - 1}")
        + f" · {passes} pass"
        + ("es" if passes > 1 else ""),
        duration,
    )


def bench_result(rc, output, stopped):
    try:
        data = json.loads(output)
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    ok = rc == 0 and data.get("passed") is True and data.get("cancelled") is False and not stopped
    rows = data.get("results") or ([data] if "bytes_verified_gb" in data else [])
    if not isinstance(rows, list) or not all(
        isinstance(r, dict) and (("core_index" in r and "pass" in r) or "threads" in r)
        for r in rows
    ):
        rows = []
    ok = bool(
        ok
        and rows
        and all(
            r.get("status") == "passed"
            and not r.get("mce_delta_corrected")
            and not r.get("mce_delta_uncorrected")
            and not r.get("error")
            for r in rows
        )
    )
    summary = stopped or ("Completed" if ok else "Failed")
    details = []
    for r in rows:
        details.append(
            dict(
                name=(
                    f"Core {r['core_index']}  ·  Pass {r['pass']}"
                    if "core_index" in r
                    else f"{r['threads']} threads"
                ),
                state=str(r.get("status", "unknown")),
                temp=display(r.get("peak_temp_c"), " °C", 1),
                power=display(r.get("peak_power_w"), " W", 1),
                speed=(
                    display(r.get("peak_freq_mhz"), " MHz")
                    if "core_index" in r
                    else display(r.get("throughput_gb_s"), " GB/s", 2)
                ),
                errors=str(
                    (r.get("mce_delta_corrected") or 0) + (r.get("mce_delta_uncorrected") or 0)
                ),
            )
        )
    failure = data.get("error") or next((r["error"] for r in rows if r.get("error")), None)
    return ok, dict(
        result=summary,
        details=details,
        log=data.get("dmesg_readable"),
        error=str(failure or "")[:180],
    )


def private_folder(root, kind):
    if kind not in ("profiles", "recordings", "reports", "tests"):
        raise ValueError("Unknown folder")
    dest = root / kind
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    return dest


class Tools(QObject):
    changed = Signal()
    sampleChanged = Signal()
    recorded = Signal()
    complete = Signal(object)
    loading = Property(bool, lambda s: s._loading, notify=changed)
    message = Property(str, lambda s: s._message, notify=changed)
    memory = Property("QVariantMap", lambda s: s.mem, notify=changed)
    health = Property("QVariantMap", lambda s: s.diag, notify=changed)
    profileFiles = Property("QVariantList", lambda s: s.files, notify=changed)
    recordings = Property("QVariantList", lambda s: s.logs, notify=changed)
    stats = Property("QVariantMap", lambda s: s.statsData, notify=changed)
    comparison = Property("QVariantMap", lambda s: s.diff, notify=changed)
    lastTest = Property("QVariantMap", lambda s: s.test, notify=changed)
    history = Property("QVariantList", lambda s: s.traces, notify=sampleChanged)
    rails = Property("QVariantList", lambda s: s.measured, notify=sampleChanged)
    sampleTime = Property(str, lambda s: s._stamp, notify=sampleChanged)
    recording = Property(bool, lambda s: s.rec is not None, notify=recorded)
    recLabel = Property(str, lambda s: s.label, notify=recorded)
    activePath = Property(str, lambda s: str(s.root), constant=True)

    def __init__(self, host, root):
        super().__init__(host)
        self.host = host
        self.root = root / "zensmu"
        self.diag = {}
        self.mem = {}
        self.diff = {}
        self.test = {}
        self.files = []
        self.traces = []
        self.statsData = {}
        self.logs = []
        self.measured = []
        self.rec = None
        self._stamp = ""
        self._loading = False
        self._message = ""
        self.label = ""
        self._stopRequested = False
        self.complete.connect(self.finish)
        try:
            last = self.root / "tests/last.json"
            if last.is_file() and last.stat().st_size < 262144:
                self.test = json.loads(last.read_text())
        except (ValueError, OSError):
            pass

    def sample(self, t):
        if not t:
            self._stamp = ""
            self.measured = []
            self.traces = []
        else:
            self._stamp = datetime.datetime.now().strftime("%H:%M:%S")
            self.measured = measurements(t)
            row = {"epoch": time.monotonic()}
            for field, cap in HISTORY:
                if clean(t.get(field)) and clean(t.get(cap)) and t[cap] > 0:
                    row[field] = float(t[field])
                    row[cap] = float(t[cap])
            if len(row) > 1:
                self.traces = [
                    r
                    for r in self.traces
                    if r["epoch"] > row["epoch"] - 120 and row["epoch"] - r["epoch"] > 0.25
                ] + [row]
        self.sampleChanged.emit()

    @Slot(str)
    def folder(self, which):
        try:
            path = private_folder(self.root, which)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                self.host.notify(str(path))
        except Exception as exc:
            self.host.notify(str(exc))

    def listfiles(self):
        return sorted(
            [
                p.name
                for p in private_folder(self.root, "profiles").glob("*.toml")
                if p.is_file() and not p.is_symlink()
            ],
            reverse=True,
        )[:120]

    @Slot(str, QUrl)
    def importData(self, kind, url):
        if not url.isLocalFile() or kind not in ("profile", "recording"):
            self.host.notify("Select a local file.")
            return
        self.request("import-" + kind, url.toLocalFile())

    def import_local(self, kind, source):
        isprofile = kind == "import-profile"
        dest = private_folder(self.root, "profiles" if isprofile else "recordings")
        path = Path(source)
        allowed = (".toml",) if isprofile else (".csv", ".jsonl")
        maximum = 262144 if isprofile else 32 * 1024 * 1024
        path = local_file(path.parent, path.name, allowed, maximum)
        if not path.is_absolute():
            raise ValueError("Select a local file.")
        with path.open("rb") as data:
            raw = data.read(maximum + 1)
        if len(raw) > maximum:
            raise ValueError("File exceeds the import size limit.")
        import re

        base = re.sub(r"[^A-Za-z0-9._ -]", "_", path.stem)[:52].strip(" .") or "import"
        name = base + path.suffix
        if (dest / name).exists() or (dest / name).is_symlink():
            name = base + "-" + stamp() + path.suffix
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            f = Path(tmp) / name
            f.write_bytes(raw)
            f.chmod(0o600)
            if isprofile:
                result = profile_result(f.parent, name, self.host.s.cores)
            else:
                result = compare_recordings(f.parent, [name])
            os.link(f, dest / name)
        return result

    @Slot(str, str)
    def analyze(self, a, b):
        self.request("stats", [a, b] if b and b != a else [a])

    @Slot(str, str)
    def request(self, kind, name=""):
        if self._loading:
            return
        if kind not in ("logs", "stats", "export") and (self.host.busy or self.host.running):
            self.host.notify("Finish the current action before requesting a snapshot.")
            return
        if kind in ("diff", "list", "capture", "import-profile"):
            self.diff = {}
        if kind in ("logs", "stats", "import-recording"):
            self.statsData = {}
        active = self.path.name if self.rec else None
        self._loading = True
        self._message = "Working…" if kind in ("stats", "export") else "Reading ZenSMU…"
        self.changed.emit()

        def run():
            try:
                if kind == "memory":
                    v = memory_table(read("memory", "get", "--all-channels"))
                elif kind == "health":
                    v = inspect_system()
                elif kind == "report":
                    output = private_folder(self.root, "reports") / ("zen-" + stamp() + ".md")
                    tuning.call(
                        [ZEN, "report", "--no-mailbox", "--output", str(output)], timeout=20
                    )
                    if not output.is_file():
                        raise ValueError("No diagnostic report was created.")
                    output.chmod(0o600)
                    v = output.name
                elif kind == "list":
                    v = self.listfiles()
                elif kind in ("import-profile", "import-recording"):
                    v = self.import_local(kind, name)
                elif kind in ("logs", "stats", "export"):
                    folder = private_folder(self.root, "recordings")
                    if kind == "logs":
                        v = sorted(
                            [
                                f.name
                                for f in folder.iterdir()
                                if f.name != active
                                and f.suffix in (".jsonl", ".csv")
                                and f.is_file()
                                and not f.is_symlink()
                            ],
                            reverse=True,
                        )[:120]
                    elif kind == "stats":
                        v = compare_recordings(folder, name)
                    else:
                        src = local_file(folder, name, (".csv", ".jsonl"), 32 * 1024 * 1024)
                        out = folder / ("pts-" + stamp() + ".xml")
                        read("record", "export-pts", src, "--output", out)
                        if not out.is_file() or not out.stat().st_size:
                            raise ValueError("No XML output.")
                        out.chmod(0o600)
                        v = out.name
                elif kind in ("capture", "diff"):
                    folder = private_folder(self.root, "profiles")
                    profile = name
                    if kind == "capture":
                        profile = "Live-" + stamp() + ".toml"
                        read("profile", "save", folder / profile)
                        (folder / profile).chmod(0o600)
                    v = (self.listfiles(), profile_result(folder, profile, self.host.s.cores))
                else:
                    raise ValueError("Unknown action.")
                item = kind, v, None
            except Exception as e:
                item = kind, None, str(e)
            self.complete.emit(item)

        threading.Thread(target=run, daemon=True).start()

    @Slot(object)
    def finish(self, item):
        self._loading = False
        kind, v, error = item
        self._message = ""
        if error:
            self._message = error[:220]
            if kind == "health":
                self.diag = {}
            if kind == "memory":
                self.mem = {}
        elif kind == "import-profile":
            self.files = [v["name"]] + self.files[:119]
            self.diff = v
        elif kind == "import-recording":
            self.logs = [v["names"][0]] + self.logs[:119]
            self.statsData = v
        elif kind == "logs":
            self.logs = v
        elif kind == "stats":
            self.statsData = v
        elif kind == "export":
            self._message = "Saved in recordings  ·  " + v
        elif kind == "health":
            self.diag = v
        elif kind == "memory":
            self.mem = v
        elif kind == "list":
            self.files = v
        elif kind in ("diff", "capture"):
            self.files, self.diff = v
            self._message = "Snapshot saved" if kind == "capture" else ""
        elif kind == "report":
            self._message = "Saved   " + v
        self.changed.emit()

    @Slot()
    def stage(self):
        p = self.diff.get("staged")
        if not p or self._loading or self.host.busy or self.host.running:
            return
        try:
            profile = {**p, "linux": self.host.modeIndex}
            name = "ZenSMU " + datetime.datetime.now().strftime("%Y-%m-%d %H%M%S-%f")
            self.host.addImported(name, profile)
            self._message = f"Copied as {name}"
        except Exception as e:
            self._message = str(e)[:220]
        self.changed.emit()

    @Slot(int, int, int)
    def record(self, format_index, duration, period):
        if self.rec is not None:
            return
        try:
            tuning.checked(format_index, 0, 2)
            tuning.checked(duration, 1, 3600)
            if period not in (250, 500, 1000, 2000):
                raise ValueError("Unknown sample rate")
            folder = private_folder(self.root, "recordings")
            fmt = FORMATS[format_index]
            self.path = folder / ("zen-" + stamp() + "." + ("xml" if fmt == "pts" else fmt))
            self.recStart = time.monotonic()
            self.recDuration = duration
            self.rec = proc = QProcess(self)
            proc.finished.connect(self.recordEnd)
            proc.errorOccurred.connect(self.recordError)
            proc.setProgram(ZEN)
            proc.setArguments(
                [
                    "record",
                    "--output",
                    str(self.path),
                    "--format",
                    fmt,
                    "--duration",
                    f"{duration}s",
                    "--interval",
                    f"{period}ms",
                    "--json",
                ]
            )
            self._stopRequested = False
            self.progress = QTimer(self)
            self.progress.timeout.connect(self.recordTick)
            self.progress.start(500)
            self.label = "Starting recorder…"
            proc.start()
            self.recorded.emit()
        except Exception as e:
            self.host.notify(str(e))

    def recordTick(self):
        if self.rec:
            elapsed = int(time.monotonic() - self.recStart)
            self.label = f"Recording  ·  {elapsed} / {self.recDuration} s"
            if elapsed > self.recDuration + 10:
                self.rec.kill()
            self.recorded.emit()

    def recordError(self, err):
        if err == QProcess.FailedToStart and self.rec:
            self.recordEnd(-1)

    @Slot()
    def stopRecord(self):
        if self.rec and self.rec.processId() > 0 and not self._stopRequested:
            self._stopRequested = True
            try:
                os.kill(self.rec.processId(), signal.SIGINT)
            except ProcessLookupError:
                pass
            proc = self.rec
            QTimer.singleShot(2500, lambda: proc.kill() if self.rec is proc else None)

    def recordEnd(self, rc, *_):
        if not self.rec:
            return
        proc = self.rec
        self.rec = None
        self.progress.stop()
        self.progress.deleteLater()
        out = bytes(proc.readAllStandardOutput())
        err = bytes(proc.readAllStandardError()).decode("utf-8", "replace")
        try:
            if rc != 0:
                raise ValueError(err[:160] or "Interrupted recording")
            res = json.loads(out)
            count = res["samples_written"]
            if not count or not self.path.is_file() or self.path.stat().st_size == 0:
                raise ValueError("No samples recorded")
            self.path.chmod(0o600)
            self.label = f"Saved {count} samples  ·  {self.path.name}"
        except Exception as e:
            self.label = "Recorder  ·  " + str(e)[:140]
        proc.deleteLater()
        self.recorded.emit()

    def finishBench(self, rc, output, stopped, trial):
        ok, report = bench_result(rc, output, stopped)
        try:
            path = private_folder(self.root, "tests")
            filename = "bench-" + stamp() + ".json"
            report.update(name=trial["test"], date=trial["date"], file=filename)
            try:
                raw = json.loads(output)
            except ValueError:
                raw = {"console": output[-8000:]}
            (path / filename).write_text(
                json.dumps({"run": trial, "report": raw, "result": report["result"]}, indent=2)
            )
            (path / "last.json").write_text(json.dumps(report, indent=2))
        except OSError as ex:
            self.host.notify("Test report could not be saved. " + str(ex))
        self.test = report
        self.changed.emit()
        return ok

    def shutdown(self):
        if self.rec:
            proc = self.rec
            self.stopRecord()
            if not proc.waitForFinished(3000):
                proc.kill()
                proc.waitForFinished(1500)
