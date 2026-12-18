#!/usr/bin/python3
"""Host AMD Ryzen Master's embedded Qt Quick pages on Linux."""

import csv, datetime, json, os, sys, threading, time, re, tempfile
from pathlib import Path
from PySide6.QtCore import QObject, Property, QTimer, QResource, Signal, Slot, QUrl, QProcess
from PySide6.QtGui import QGuiApplication, QIcon, QDesktopServices
from PySide6.QtQml import QQmlApplicationEngine, QQmlPropertyMap, qmlRegisterSingletonType
from PySide6.QtQuickControls2 import QQuickStyle
import sensors, stress, tuning, zen, ram

HERE = (
    Path(sys.executable).resolve().parent.parent / "lib/ryzen-master"
    if __spec__ is not None and __spec__.origin == "frozen"
    else Path(__file__).resolve().parent
)
STATE = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state")) / "ryzen-master-5621"


def const(name, typ="QVariantList"):
    return Property(typ, lambda self: self.data[name], constant=True)


def load(path, default):
    try:
        value = json.loads(path.read_text())
        return value if type(value) == type(default) else default
    except (ValueError, OSError):
        return default


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(obj, f, indent=2)
    os.replace(f.name, path)


class Bridge(QObject):
    message = Signal(str)
    completed = Signal(object)
    change = Signal()
    ticked = Signal()
    fresh = Signal(object)
    gaugeListChanged = Signal()
    cpu = const("cpu", str)
    top = const("top", int)
    board = const("board", str)
    hardware = const("hardware")
    gauges = Property("QVariantList", lambda self: self.data["gauges"], notify=gaugeListChanged)
    chips = const("chips")
    systemGroups = const("systemGroups")
    memoryGroups = const("memoryGroups")
    controls = const("controls")
    limits = const("limits")
    offsets = const("offsets")
    allOffsets = const("allOffsets")
    threadChoices = const("threadChoices")
    engineName = const("engineName", str)
    modeAvailable = const("modeAvailable", bool)
    modeIndex = const("modeIndex", int)
    live = Property("QVariantMap", lambda self: self.snap, notify=ticked)
    ready = Property(bool, lambda self: self._ready, notify=change)
    busy = Property(bool, lambda self: self._busy, notify=change)
    smuState = Property(str, lambda self: self._state, notify=change)
    smuOffsets = Property("QVariantList", lambda self: self._co, notify=change)
    smuSummary = Property(str, lambda self: self._summary, notify=change)
    running = Property(bool, lambda self: self.process is not None, notify=change)
    status = Property(str, lambda self: self._status, notify=change)
    progress = Property(str, lambda self: self._progress, notify=ticked)
    history = Property("QVariantList", lambda self: self._history, notify=change)
    profiles = Property("QVariantList", lambda self: list(self.saved), notify=change)
    label = Property(str, lambda self: self._label, notify=change)
    scope = Property(int, lambda self: self._scope, notify=change)

    def node(self, **kw):
        obj = QQmlPropertyMap.create(self)
        for key, val in kw.items():
            obj.insert(key, val)
        self.nodes.append(obj)
        return obj

    def __init__(self):
        super().__init__()
        self.nodes = []
        self.s = s = sensors.Sensors()
        self.snap = z = s.snapshot()
        self.process = None
        self.pending = None
        self._busy = False
        self._label = ""
        self._scope = 0
        self.lastRead = ""
        self._progress = ""
        self._co = []
        self._fields = {}
        self._summary = ""
        self._status = ""
        self.last_notice = ""
        self.notice_since = 0
        self.filter = 0
        self.saved = load(STATE / "profiles.json", {})
        self._history = load(STATE / "runs.json", [])[:100]
        self.pollSMU = False
        self.reading = False
        self.more = {}
        self.fresh.connect(self.recordSMU)
        self.completed.connect(self.finishAction)
        self.detect()
        power = s.power.lower()
        data = self.data = dict(
            cpu=s.cpu,
            board=s.board,
            top=s.top or 6000,
            engineName=stress.available() or "Wine or Bubblewrap missing",
            modeIndex=sensors.MODES.index(power) if power in sensors.MODES else 1,
            modeAvailable=power in sensors.MODES,
            threadChoices=["All threads"] + ["Logical CPU " + str(i) for i in s.threads],
        )
        data["hardware"] = [
            self.node(
                strName=name,
                strShortName=short,
                iIndex=i,
                iType=t,
                strImagePath="qrc:/Img/" + short.lower() + "-icon.png",
                strImagePathSelected="qrc:/Img/" + short.lower() + "-icon-selected.png",
                bHardwareOverclockable=(t == 2 or (t == 4 and self.s.supported)),
                bHardwareModified=False,
                bIsHardwareCompatible=True,
                bShowHardwareNotCompatible=False,
                strHardwareNotCompatible="",
                iHardwareView=1,
                strHardwareHighlightColor="#ff671f",
            )
            for i, (name, short, t) in enumerate(
                [("CPU + RAM", "System", 1), ("CPU", "CPU", 2), ("RAM", "RAM", 4)]
            )
        ]
        self.values = {}
        desc = [
            (
                "peak",
                "Peak Speed",
                "MHz",
                data["top"],
                0,
                "#ff702c",
                "Highest sampled thread clock",
            ),
            ("temp", "CPU Tctl", "°C", 100, 1, "#fb924b", "CPU Tctl · cooling control sensor"),
            ("util", "CPU Usage", "%", 100, 1, "#cfabea", "Busy time across all online threads"),
            (
                "avg",
                "Average Clock",
                "MHz",
                data["top"],
                0,
                "#f6bd49",
                "Mean sampled physical core clock",
            ),
            ("ccd", "CCD 0", "°C", 100, 1, "#d27083", "First CCD sensor"),
            ("mem", "RAM Usage", "%", 100, 1, "#86bdce", "Total less available memory"),
            ("ramtemp", "DIMM Sensor", "°C", 100, 1, "#89d8b2", "SPD5118 memory temperature"),
            ("gputemp", "Radeon GPU", "°C", 100, 1, "#f56965", "AMDGPU edge temperature"),
        ]
        for k, name, unit, mx, precision, color, tip in desc:
            if z[k] is None:
                continue
            self.values[k] = self.node(
                name=name,
                strLiveStatusCompName=name,
                bLiveStatusCPUCompVisible=True,
                bLiveStatusSystemCompVisible=True,
                dLiveStatusCompMinimumVal=0,
                dLiveStatusCompMaximumVal=mx,
                strLiveStatusCompTooltip=tip,
                bLiveStatusCompTooltipMinMaxVisible=False,
                dLiveStatusCompCurrentVal=z[k],
                iLiveStatusCompPrecision=precision,
                strLiveStatusCompValueUnit=unit,
                strLiveStatusCompColor=color,
                iLiveStatusCompCurrentLimitVal=0,
                strLiveStatusCompLimitUnit="",
            )
        data["gauges"] = list(self.values.values())
        self.coreRows = []
        data["chips"] = []
        ranks = sorted(set(s.rank), reverse=True)
        for i, group in enumerate(s.cores):
            rank = ranks.index(s.rank[i])
            icon = (
                ["goldenstar-icon", "sliverstar-icon"][rank]
                if rank < 2 and len(ranks) > 1
                else None
            )
            self.coreRows.append(
                self.node(
                    iCCDNumber=list(dict.fromkeys(s.chips)).index(s.chips[i]),
                    iDispCoreNumber=i,
                    iPhyCoreNumber=i,
                    coreTypeLabel="",
                    coreTypeTooltip="",
                    bMetricsCoreEnabled=True,
                    bMetricsCoreVisible=True,
                    bCoreActive=True,
                    iEffectiveSpeed=z["clock"][i],
                    strCorePerformanceImg="qrc:/Img/" + icon + ".png" if icon else "",
                    strTooltipInfo=f"Logical CPUs {group}  •  CPPC rank {s.rank[i]}",
                )
            )
        for i, c in enumerate(dict.fromkeys(s.chips)):
            ccx = self.node(
                iCCXNumber=0,
                listCCXCoreModel=[row for j, row in enumerate(self.coreRows) if s.chips[j] == c],
            )
            data["chips"].append(
                self.node(
                    iCCDNumber=i,
                    listCCXModel=[ccx],
                    bCCDMetricsVisible=True,
                    bCCDMetricsSelectionPanelEnable=True,
                    bMetricsLCMDisabled=False,
                )
            )
        self.ctrl = {
            k: self.node(strCompName=n, strCompValueUnit=u, strCompCurrentVal=str(z[k]))
            for k, n, u in (
                ("boost", "CPU Boost", ""),
                ("cap", "Frequency Limit", "MHz"),
                ("power", "Power profile", ""),
            )
        }
        data["controls"] = list(self.ctrl.values())
        self.memRows = {
            k: self.node(
                strDisplayName=n,
                strUnitsMetrics=u,
                strMetricsVal=str(z[k]),
                strTooltip=n,
                bMetricsVisible=True,
            )
            for k, n, u in [
                ("total", "Total usable", "GiB"),
                ("used", "In use", "GiB"),
                ("avail", "Available", "GiB"),
                ("ramtemp", "DIMM sensor", "°C"),
            ]
            if z[k] != None
        }
        data["memoryGroups"] = [
            self.node(
                bIsMemoryControlMetricsExpanded=True,
                strMemoryControlGroupName="System memory",
                bMemoryControlMetricsVisible=True,
                listMemoryControl=list(self.memRows.values()),
            )
        ]
        self.sysData = [
            self.node(currentLiveStatusModel=data["gauges"]),
            self.node(
                strDisplayKeyName="Profile",
                strDisplayKeyValue=z["power"],
                strDisplayToolTip="System76 Power",
                strDisplayIconName="",
            ),
            self.node(strOCModeNameDashboard="Energy preference", strCurrentOcModeVal=z["epp"]),
            self.node(
                strEXPOModeTitle="",
                strEXPOModeValue="",
                bEXPOModeDashboardVisible=False,
                strEXPOProfileTitle="",
                strEXPOProfileValue="",
                bEXPOProfileDashboardVisible=False,
                strEXPOProfileActiveTitle="",
                strEXPOProfileActiveValue="",
                bEXPOProfileActiveDashboardVisible=False,
                memoryClockObjSystem=self.memRows["used"],
                fabricClockObjSystem=self.memRows["avail"],
            ),
        ]
        data["systemGroups"] = [
            self.node(
                iSystemModelControlCompIndex=i,
                bIsSystemModelControlCompExpanded=True,
                strSystemModelControlCompName=n,
                strSystemModelControlCompAdditionalText=t,
                objSystemModelControlComp=self.sysData[i],
            )
            for i, (n, t) in enumerate(
                [
                    ("Gauges", ""),
                    ("System", s.board),
                    ("CPU", s.cpu),
                    ("RAM", z["total"] + " GiB usable"),
                ]
            )
        ]
        data["limits"] = [
            self.node(
                strCompName=key,
                strCompValueUnit="°C" if unit == "C" else unit,
                strCompTooltip=tip + f" • 0 to skip or {lo}–{hi} {unit}",
                iCompMinimumVal=0,
                iCompMaximumVal=hi,
                iCompStepSize=1,
                varCompTuningVal=0,
                bCompSupported=True,
                bCompVisible=True,
            )
            for key, unit, lo, hi, tag, tip in tuning.FIELDS
        ]
        data["offsets"] = [
            self.node(label=f"Core {i}", iCpuCoOffsetValTuning=0) for i in range(len(s.cores))
        ]
        data["allOffsets"] = [self.node(label="Offset Value", iCpuCoOffsetValTuning=0)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.guard = QTimer(self)
        self.guard.timeout.connect(self.testGuard)
        self.tools = zen.Tools(self, STATE)
        self.ram = ram.Editor(self, STATE)
        self._igpu_stage = None
        self.zenTest = False
        if self.ready:
            QTimer.singleShot(0, self.readSMU)

    @Slot(int)
    def coreFilter(self, i):
        self.filter = i
        self.update_cores()

    def update_cores(self):
        for i, node in enumerate(self.coreRows):
            v = self.snap["clock"][i]
            active = self.snap["load"][i] >= 1
            node.insert(
                "bMetricsCoreVisible",
                self.filter == 0
                or (self.filter == 1 and self.s.rank[i] == max(self.s.rank))
                or (self.filter == 2 and active),
            )
            node.insert("iEffectiveSpeed", v)
            node.insert("bMetricsCoreEnabled", v > 0)
            node.insert(
                "strTooltipInfo",
                f"Logical CPUs {self.s.cores[i]}  •  CPPC rank {self.s.rank[i]}  •  {self.snap['load'][i]:.1f}% busy",
            )

    def tick(self):
        if self._status and not self.busy and not self.running:
            if self._status != self.last_notice:
                self.last_notice = self._status
                self.notice_since = time.monotonic()
            elif time.monotonic() - self.notice_since > 6 and self._status.startswith(
                ("Saved", "Loaded", "Current values loaded", "Exported", "Completed")
            ):
                self._status = self.last_notice = ""
                self.change.emit()
        self.snap = z = self.s.snapshot()
        for k, entry in self.values.items():
            if z[k] is not None:
                entry.insert("dLiveStatusCompCurrentVal", z[k])
            else:
                entry.insert("bLiveStatusCPUCompVisible", False)
                entry.insert("bLiveStatusSystemCompVisible", False)
        for k, entry in self.ctrl.items():
            entry.insert("strCompCurrentVal", str(z[k]))
        for k, entry in self.memRows.items():
            entry.insert(
                "strMetricsVal",
                (
                    f"{z[k]:.1f}"
                    if k == "ramtemp" and z[k] != None
                    else str(z[k] if z[k] != None else "—")
                ),
            )
        self.sysData[1].insert("strDisplayKeyValue", z["power"])
        self.sysData[2].insert("strCurrentOcModeVal", z["epp"])
        self.update_cores()
        if self.running:
            elapsed = round(time.monotonic() - self.started)
            self._progress = (
                f"{self.trial['test']}  •  {self.trial['scope']}  •  {elapsed} s elapsed"
                + ("" if self.zenTest else " including Wine startup")
            )
            self.clocks.append(z["peak"])
        self.ticked.emit()
        if self.pollSMU and not self.busy and not self.reading and self.s.frame % 2 == 0:
            self.reading = True
            threading.Thread(target=self.sampleSMU, daemon=True).start()
        if self.s.frame % 12 == 0 and not self.busy and not self.running:
            threading.Thread(target=self.refreshPower, daemon=True).start()

    def sampleSMU(self):
        try:
            values = tuning.telemetry()
        except Exception:
            values = None
        self.fresh.emit(values)

    @Slot(object)
    def recordSMU(self, values):
        self.reading = False
        if self.busy or not self.pollSMU:
            return
        self.tools.sample(values)
        if not values:
            self.pollSMU = False
            self.lastRead = ""
            self._co = []
            self._summary = "Read CPU again to refresh values."
            self.displayReadback([], {})
            self._state = "SMU stream paused. Read CPU again to refresh."
            self._status = "SMU stream paused. Read CPU again to refresh."
            self.change.emit()
        for name, unit, _, _, tag, help_text in tuning.FIELDS[:3]:
            val = (values or {}).get(tag.replace("limit", "value"))
            limit = (values or {}).get(tag)
            if (
                not isinstance(val, (float, int))
                or not isinstance(limit, (float, int))
                or limit <= 0
            ):
                self.more.pop(name, None)
                continue
            if name not in self.more:
                self.more[name] = self.node(
                    name=name,
                    strLiveStatusCompName=name,
                    bLiveStatusCPUCompVisible=True,
                    bLiveStatusSystemCompVisible=True,
                    dLiveStatusCompMinimumVal=0,
                    dLiveStatusCompMaximumVal=limit,
                    strLiveStatusCompTooltip=help_text,
                    bLiveStatusCompTooltipMinMaxVisible=True,
                    dLiveStatusCompCurrentVal=val,
                    iLiveStatusCompPrecision=1,
                    strLiveStatusCompValueUnit=unit,
                    strLiveStatusCompColor="#ff7c49",
                    iLiveStatusCompCurrentLimitVal=0,
                    strLiveStatusCompLimitUnit="",
                )
            self.more[name].insert("dLiveStatusCompMaximumVal", limit)
            self.more[name].insert("dLiveStatusCompCurrentVal", val)
        gauges = list(self.values.values()) + list(self.more.values())
        if self.data["gauges"] != gauges:
            self.data["gauges"] = gauges
            self.sysData[0].insert("currentLiveStatusModel", gauges)
            self.gaugeListChanged.emit()

    def refreshPower(self):
        self.s.power = sensors.system_profile()

    @Slot(str)
    def notify(self, text):
        self.message.emit(text)

    @Slot()
    def guide(self):
        path = HERE / "README.md"
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.notify("See " + str(path))

    @Slot()
    def detect(self):
        self._ready, self._state = tuning.detection(self.s.supported)
        if self._ready and self.lastRead:
            self._state = self.readLabel()
        if not self._ready:
            if self.lastRead:
                self.displayReadback([], {})
            self.lastRead = ""
            self._co = []
            self._summary = ""
            if self.pollSMU:
                self.recordSMU(None)
        self.change.emit()

    def addImported(self, name, profile):
        if name in self.saved:
            raise ValueError("That profile already exists.")
        profiles = {**self.saved, name: tuning.validate(profile, len(self.s.cores))}
        save(STATE / "profiles.json", profiles)
        self.saved = profiles
        self.change.emit()

    def get_profile(self, mode, curve, linux):
        return tuning.validate(
            dict(
                mode=mode,
                linux=linux,
                curve=curve,
                per=[int(x.value("iCpuCoOffsetValTuning")) for x in self.offsets],
                all=int(self.allOffsets[0].value("iCpuCoOffsetValTuning")),
                limits=[int(x.value("varCompTuningVal")) for x in self.limits],
            ),
            len(self.s.cores),
        )

    @Slot(str, int, int, int)
    def saveProfile(self, name, mode, curve, linux):
        name = name.strip()
        try:
            if not re.fullmatch(r"[\w][\w .()+-]{0,39}", name):
                raise ValueError("Start with a letter or digit and use a short profile name.")
            if name in self.saved:
                raise ValueError("That name already exists. Pick another name.")
            profiles = dict(self.saved)
            profiles[name] = self.get_profile(mode, curve, linux)
            save(STATE / "profiles.json", profiles)
            self.saved = profiles
            self._status = "Saved “" + name + "”"
            self.change.emit()
        except (ValueError, OSError, TypeError) as e:
            self.notify(str(e))

    @Slot(int, result="QVariantList")
    def loadProfile(self, i):
        try:
            name = list(self.saved)[i]
            p = tuning.validate(self.saved[name], len(self.s.cores))
            for row, v in zip(self.offsets, p["per"]):
                row.insert("iCpuCoOffsetValTuning", v)
            self.allOffsets[0].insert("iCpuCoOffsetValTuning", p["all"])
            for row, v in zip(self.limits, p["limits"]):
                row.insert("varCompTuningVal", v)
            self._status = "Loaded “" + name + "”  •  Staged only"
            self.change.emit()
            return [p["mode"], p["curve"], p["linux"]]
        except (IndexError, TypeError, ValueError) as e:
            self.notify(str(e))
            return []

    def readLabel(self):
        return self.lastRead[-8:]

    def displayReadback(self, co, data):
        self._fields = data
        for row, (key, unit, lo, hi, tag, tip) in zip(self.limits, tuning.FIELDS):
            v = data.get(tag)
            valid = type(v) in (int, float) and v > 0
            display_unit = "°C" if unit == "C" else unit
            name = f"{key}    ·    {v:g} {display_unit}" if valid else key
            row.insert("strCompName", name)
            row.insert("bCompSupported", valid or not data)
        for i, row in enumerate(self.offsets):
            row.insert("label", f"Core {i}    ·    {co[i]:d}" if co else f"Core {i}")

    @Slot()
    def useCurrent(self):
        if self.busy or self.running:
            return
        if not self.lastRead or not self._co:
            self.notify("Read CPU before loading a snapshot.")
            return
        if any(not -35 <= x <= 30 for x in self._co):
            self.notify("The CPU has curve margins outside this editor's supported range.")
            return
        for row, v in zip(self.offsets, self._co):
            row.insert("iCpuCoOffsetValTuning", v)
        if len(set(self._co)) == 1:
            self.allOffsets[0].insert("iCpuCoOffsetValTuning", self._co[0])
        for row, (_, _, lo, hi, tag, _) in zip(self.limits, tuning.FIELDS):
            current = self._fields.get(tag)
            value = (
                round(current)
                if type(current) in (float, int)
                and lo <= current <= hi
                and current == round(current)
                else 0
            )
            row.insert("varCompTuningVal", value)
        self._status = "Current values loaded"
        self.change.emit()

    @Slot()
    def verifySMU(self):
        if self.ready and not self.running and not self.busy:
            self.launchAction("verify", None)

    igpuAvailable = Property(
        bool, lambda self: type(self._fields.get("igpu")) is int, notify=change
    )
    igpuValue = Property(int, lambda self: self._fields.get("igpu", 0), notify=change)

    @Slot(int)
    def stageGpu(self, value):
        self._igpu_stage = value

    @Slot(str, int, int, result=str)
    def prepare(self, what, linux, curve):
        self.pending = None
        if self.busy or self.running:
            return ""
        try:
            p = self.get_profile(int(what == "pbo"), curve, linux)
            reviewed = None
            if what == "profile":
                if not self.modeAvailable:
                    raise ValueError("System76 Power is not available.")
                msg = (
                    "Switch the power profile from "
                    + self.snap["power"]
                    + " to "
                    + sensors.MODES[linux].title()
                    + "? This affects the whole system. Curve Optimizer and PBO are unchanged."
                )
            else:
                self.detect()
                if not self.ready:
                    raise ValueError(self._state + " See Settings for setup.")
                if what == "igpu":
                    if not self.lastRead or not self.igpuAvailable or self._fields.get("locked"):
                        raise ValueError("Read CPU to verify the integrated GPU margin.")
                    p = tuning.checked(self._igpu_stage, -25, 30)
                    reviewed = self.igpuValue
                    if p == reviewed:
                        raise ValueError("The integrated GPU already reports this margin.")
                    summary = f"Integrated Radeon curve only    {reviewed} → {p} steps"
                elif what == "rollback":
                    summary = "Restore the last system-wide ZenSMU snapshot. This may include changes made by other programs."
                else:
                    if not self.lastRead:
                        raise ValueError("Read CPU before reviewing changes.")
                    p, reviewed = tuning.proposed(what, p, self.s.cores, self._co, self._fields)
                    caption = "Curve Optimizer" if what == "co" else "Precision Boost Overdrive"
                    summary = (
                        caption
                        + "   ·   Current → requested\n"
                        + "\n".join(
                            "       ".join(reviewed[i : i + 2]) for i in range(0, len(reviewed), 2)
                        )
                    )
                    if what == "co" and p["curve"] == 2:
                        summary += (
                            "\nAll eight offsets are submitted. The changes are listed above."
                        )
                msg = (
                    summary
                    + "\n\nTuning can cause crashes, data loss or hardware damage and affect warranty coverage. Save your work first."
                )
            self.pending = what, p, reviewed
            return msg
        except (ValueError, TypeError) as e:
            self.notify(str(e))
            return ""

    @Slot()
    def clearPending(self):
        self.pending = None

    @Slot()
    def applyPending(self):
        if self.pending is not None and not self.running and not self.busy:
            action, p, reviewed = self.pending
            self.pending = None
            self.launchAction(action, p, reviewed)

    @Slot()
    def readSMU(self):
        if self.ready and not self.running and not self.busy:
            self.launchAction("read", None)

    def launchAction(self, what, p, reviewed=None):
        if what != "profile" and not tuning.detection(self.s.supported)[0]:
            return
        self._busy = True
        self._status = "Reading CPU…" if what == "read" else "Checking settings…"
        self.change.emit()

        def worker():
            try:
                result = None
                if what == "profile":
                    mode = sensors.MODES[p["linux"]]
                    tuning.call([sensors.POWER, "profile", mode])
                    self.refreshPower()
                    if self.s.power.lower() != mode:
                        raise RuntimeError("The system did not confirm the new profile.")
                elif what in ("read", "verify"):
                    if what == "verify":
                        tuning.diagnostic(self.s.cores)
                    result = tuning.status(self.s.cores)
                elif what == "igpu":
                    result = tuning.apply_igpu(p, self.s.cores, reviewed)
                else:
                    result = tuning.execute(what, p, self.s.cores, reviewed)
                self.completed.emit((what, result, ""))
            except Exception as e:
                self.completed.emit((what, None, str(e)))

        threading.Thread(target=worker, daemon=True).start()

    @Slot(object)
    def finishAction(self, item):
        what, result, error = item
        self._busy = False
        if error:
            self.displayReadback([], {})
            self._state = "Snapshot unavailable. Read CPU again."
            self._status = "Could not confirm settings. Check current values."
            self._summary = "Read CPU again to refresh values."
            self.lastRead = ""
            self._co = []
            if self.pollSMU:
                self.recordSMU(None)
            self.notify(error)
        else:
            if result is not None:
                first = not self.lastRead and not self._fields
                self._co, t = result
                self.displayReadback(self._co, t)
                if (
                    first
                    and self._co
                    and not any(row.value("iCpuCoOffsetValTuning") for row in self.offsets)
                    and all(-35 <= v <= 30 for v in self._co)
                ):
                    for row, v in zip(self.offsets, self._co):
                        row.insert("iCpuCoOffsetValTuning", v)
                    if len(set(self._co)) == 1:
                        self.allOffsets[0].insert("iCpuCoOffsetValTuning", self._co[0])
                self.pollSMU = any(
                    k in t for k in ("ppt_value_w", "edc_value_a", "tdc_value_a")
                ) or bool(self.more)
                if self.pollSMU:
                    self.recordSMU(t)
                limits = [
                    f"{key} {t[tag]:g} {'°C' if unit == 'C' else unit}"
                    for key, unit, _, _, tag, _ in tuning.FIELDS
                    if isinstance(t.get(tag), (int, float))
                ]
                self._summary = (
                    "  •  ".join(limits or ["PBO limits unavailable"])
                    + "\nCO by core  "
                    + (", ".join(map(str, self._co)) or "unavailable")
                )
                self.lastRead = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
            self._status = {
                "profile": "Power profile updated",
                "read": "",
                "verify": "CO and PBO dry runs passed  •  CPU settings unchanged",
                "rollback": "ZenSMU rollback completed",
                "pbo": "PBO readback confirmed",
                "co": "Curve readback confirmed",
                "igpu": "Integrated GPU curve readback confirmed",
            }[what]
        if not error and result is not None and self.lastRead:
            self._state = self.readLabel()
            if what == "verify":
                self.notify("Readback and dry runs passed for 8 cores and 6 PBO limits.")
        self.change.emit()
        self.tick()

    @Slot(str)
    def setLabel(self, text):
        self._label = "".join(c for c in text if c.isprintable() and c not in "<>")[:36]
        self.change.emit()

    @Slot(int)
    def setScope(self, i):
        if 0 <= i < len(self.threadChoices):
            self._scope = i
            self.change.emit()

    @Slot(int, int, result=bool)
    def startTest(self, choice, duration):
        if self.running or self.busy:
            return False
        temp = self.s.temp()
        if temp is None or temp >= 85:
            self.notify("The test requires a working Tctl sensor below 85 °C.")
            return False
        if choice != 1 and float(self.snap["avail"]) < 4:
            self.notify("Free more memory before running an AMD memory test.")
            return False
        try:
            thread = self.s.threads[self._scope - 1] if self._scope else None
            argv = stress.command(choice, duration, thread, self.s.threads)
        except (ValueError, OSError) as e:
            self.notify(str(e))
            return False
        self.trial = {
            "date": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
            "test": ["CPU + RAM", "CPU", "RAM"][choice],
            "seconds": duration,
            "scope": self.threadChoices[self._scope],
            "label": self._label or "Unlabeled",
            "profile": self.snap["power"] + " / " + self.snap["epp"],
        }
        self.zenTest = False
        return self.beginTest(argv, temp)

    @Slot(int, int, int, int, int, result=bool)
    def runZenTest(self, idx, scope, seconds, passes, percent):
        if self.running or self.busy or self.tools.loading:
            return False
        temp = self.s.temp()
        if not self.ready or temp is None or temp >= 85:
            self.notify("A working driver and a Tctl reading below 85 °C are required.")
            return False
        if idx in (4, 6) and float(self.snap["avail"]) < 4:
            self.notify("Free more memory before running a memory test.")
            return False
        try:
            argv, name, cores, duration = zen.bench_plan(
                idx, scope, seconds, passes, len(self.s.cores), len(self.s.threads), percent
            )
        except ValueError as e:
            self.notify(str(e))
            return False
        self.trial = dict(
            date=datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
            test=name,
            seconds=duration,
            scope=cores,
            label=self._label or "ZenSMU",
            profile=self.snap["power"] + " / " + self.snap["epp"],
        )
        self.zenTest = True
        return self.beginTest(argv, temp)

    def beginTest(self, argv, temp):
        self.trial["last_cpu_read"] = self.lastRead
        self.trial["snapshot"] = self._summary.replace("\n", "  •  ") if self.lastRead else ""
        self.started = time.monotonic()
        self.clocks = []
        self.peaktemp = temp
        self.stopReason = ""
        self._progress = "Starting ZenSMU…" if self.zenTest else "Starting AMD Stress.exe…"
        self.process = proc = QProcess(self)
        if not self.zenTest:
            proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.finished.connect(self.testFinished)
        proc.errorOccurred.connect(self.processError)
        self.guard.start(250)
        proc.start(argv[0], argv[1:])
        self.change.emit()
        return True

    def processError(self, err):
        if err == QProcess.FailedToStart and self.process:
            self.stopReason = "Launch failed"
            self.testFinished(-1)

    def testGuard(self):
        if not self.running:
            return
        t = self.s.temp()
        if t is not None:
            self.peaktemp = max(self.peaktemp, t)
        if t is None:
            self.stopTest("Lost temperature signal")
        elif t >= 85:
            self.stopTest("Temperature stop")
        elif time.monotonic() - self.started > self.trial["seconds"] + 45:
            self.stopTest("Timed out")

    @Slot()
    def stopTest(self, reason="Stopped"):
        if self.process:
            self.stopReason = reason
            self.guard.stop()
            self.process.kill()

    def testFinished(self, rc, *args):
        self.guard.stop()
        if not self.process:
            return
        output = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        diagnostics = (
            bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
            if self.zenTest
            else ""
        )
        self.process.deleteLater()
        self.process = None
        if self.zenTest:
            try:
                ok = self.tools.finishBench(rc, output or diagnostics, self.stopReason, self.trial)
            except (ValueError, TypeError, KeyError, AttributeError) as ex:
                ok = False
                diagnostics += "\nUnable to parse ZenSMU response: " + str(ex)
        else:
            ok = stress.passed(rc, output)
        if diagnostics:
            output += "\n" + diagnostics
        end = self.stopReason or ("Completed" if ok else "Failed")
        self.trial.update(
            temp=f"{self.peaktemp:.1f}",
            clock=str(round(sum(self.clocks) / len(self.clocks))) if self.clocks else "—",
            result=end,
        )
        self._history = ([self.trial] + self._history)[:100]
        self._status = (
            end + "  •  " + self.trial["test"] + "  •  " + self.trial["temp"] + " °C peak"
        )
        self.change.emit()
        try:
            save(STATE / "runs.json", self._history)
            (STATE / "last-test.log").write_text(output[-20000:])
        except OSError as e:
            self.notify("Result could not be saved. " + str(e))
            return
        extra = (
            (
                "ZenSMU checks completed. See ZenSMU → Stability for details."
                if self.zenTest
                else "AMD CST returned 0. Longer testing may still uncover instability."
            )
            if end == "Completed"
            else (
                "Inspect " + str(STATE / "last-test.log")
                if end == "Failed"
                else "The workload was interrupted."
            )
        )
        self.notify(self._status + "\n" + extra)

    @Slot()
    def exportCsv(self):
        try:
            if not self._history:
                return
            path = STATE / ("runs-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".csv")
            with path.open("x", newline="") as f:
                w = csv.DictWriter(
                    f, fieldnames=list(dict.fromkeys(k for item in self._history for k in item))
                )
                w.writeheader()
                for row in self._history:
                    w.writerow(
                        {
                            k: (
                                "'" + v
                                if isinstance(v, str)
                                and v.lstrip().startswith(("=", "+", "-", "@"))
                                else v
                            )
                            for k, v in row.items()
                        }
                    )
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
            self._status = "Exported " + str(path)
            self.change.emit()
        except (ValueError, OSError) as e:
            self.notify(str(e))

    def shutdown(self):
        self.timer.stop()
        self.tools.shutdown()
        if self.process is not None:
            p = self.process
            self.stopTest()
            p.waitForFinished(3000)


def start():
    QGuiApplication.setApplicationName("AMD Ryzen Master")
    QGuiApplication.setDesktopFileName("local.ryzenmaster.Linux")
    app = QGuiApplication(sys.argv[:1])
    QQuickStyle.setStyle("Basic")
    if not QResource.registerResource(str(HERE / "ryzen.rcc")):
        raise RuntimeError("Missing AMD resource bundle")
    app.setWindowIcon(QIcon(":/Img/app-logo.png"))
    qmlRegisterSingletonType(QUrl("qrc:/Qml/Common/Style/Style.qml"), "AouStyle", 1, 0, "AouStyle")
    host = Bridge()
    app.aboutToQuit.connect(host.shutdown)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("bridge", host)
    engine.rootContext().setContextProperty("zen", host.tools)
    engine.rootContext().setContextProperty("memTune", host.ram)
    engine.rootContext().setContextProperty("enableUIAutomationFlag", True)
    engine.load(QUrl("qrc:/Qml/PageHandler.qml"))
    if not engine.rootObjects():
        raise RuntimeError("Cannot load AMD PageHandler")
    return app, host, engine


def main():
    if os.geteuid() == 0:
        sys.exit("Run this application as a regular user.")
    if "--check-smu" in sys.argv or "--check-ram" in sys.argv:
        cpu = sensors.Sensors()
        ready, reason = tuning.detection(cpu.supported)
        if not ready:
            print(reason, file=sys.stderr)
            return 1
        try:
            print(
                json.dumps(
                    ram.diagnostic(cpu.cores)
                    if "--check-ram" in sys.argv
                    else tuning.diagnostic(cpu.cores)
                )
            )
            return 0
        except Exception as e:
            print(str(e), file=sys.stderr)
            return 1
    app, host, engine = start()
    if len(sys.argv) > 1 and sys.argv[1] == "--check":

        def check():
            win = engine.rootObjects()[0]
            active = win.findChild(QObject, "activePage")
            success = bool(
                active and active.property("item") and len(host.coreRows) and host.snap["peak"]
            )
            print(
                json.dumps(
                    {
                        "ok": success,
                        "processor": host.cpu,
                        "cores": len(host.coreRows),
                        "telemetry": host.snap,
                        "engine": host.engineName,
                        "smu_enabled": host.ready,
                        "smu_readback": host.smuSummary,
                        "smu_gauges": list(host.more),
                    },
                    ensure_ascii=False,
                )
            )
            if len(sys.argv) == 3:
                success = win.grabWindow().save(sys.argv[2]) and success
            app.exit(0 if success else 1)

        QTimer.singleShot(1700, check)
    rc = app.exec()
    del engine
    return rc


if __name__ == "__main__":
    sys.exit(main())
