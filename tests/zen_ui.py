"""Live read-only integration test. Xvfb, ZenSMU and matching hardware required.

All state is temporary. Never allow settings writes, real workloads, or root.
"""

import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

root = Path(sys.argv[1]).resolve()
shots = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
temp = tempfile.TemporaryDirectory()
for key in ("STATE", "CACHE", "CONFIG"):
    os.environ["XDG_" + key + "_HOME"] = str(Path(temp.name) / key)
lib = root / "usr/lib/ryzen-master"
sys.path[:0] = [
    str(Path(__file__).resolve().parents[1] / "app"),
]
import main
from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtTest import QTest

main.HERE = lib
main.stress.WORKER = lib / "rm-stress"
real_call = main.tuning.call


def reads_only(args, **kwargs):
    if (
        args[0] != main.tuning.ZEN
        or args[1]
        not in {
            "info",
            "driver",
            "status",
            "telemetry",
            "memory",
            "profile",
            "doctor",
            "conflicts",
            "persist",
            "report",
            "record",
        }
        or any(
            arg in args for arg in ("test", "apply", "--yes", "--allow-extreme", "--direct-smn")
        )
        or ("set" in args and not (args[1:3] == ["memory", "set"] and "--dry-run" in args))
    ):
        raise AssertionError(args)
    return real_call(args, **kwargs)


main.tuning.call = reads_only
app, bridge, engine = main.start()
w = engine.rootObjects()[0]
zen = bridge.tools


def wait(ms=200):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QTest.qWait(20)
        time.sleep(0.002)


def until(f, timeout=5):
    end = time.monotonic() + timeout
    while not f():
        assert time.monotonic() < end, ("Timed out", zen.message, zen.recLabel)
        wait(30)


from ui_tools import UI

ui = UI(w)
obj, press = ui.obj, ui.press


def click(x, y):
    QTest.mouseMove(w, QPoint(x, y))
    QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    wait(200)


def page(i):
    press("side" + str(i))
    assert obj("zenPage").property("page") == i
    until(lambda: not zen.loading)


def shot(name):
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
        wait(80)
        assert w.grabWindow().save(str(shots / (name + ".png")))


def check():
    try:
        until(lambda: bridge.ready and not bridge.busy and zen.sampleTime)
        assert w.title() == "AMD Ryzen Master"
        shot("Dashboard")
        press("zenButton")
        assert len(zen.rails) == 8 and zen.history
        click(1112, 154)
        assert obj("zenPage").property("selected") == 3
        press("zenRecord")
        wait(1150)
        assert zen.recording
        press("zenRecord")
        until(lambda: not zen.recording)
        assert zen.recLabel.startswith("Saved"), zen.recLabel
        for fmt in (1, 2):
            zen.record(fmt, 1, 250)
            until(lambda: not zen.recording)
            assert zen.recLabel.startswith("Saved"), zen.recLabel
            if fmt == 1:
                for row in zen.path.read_text().splitlines():
                    assert "ppt_value_w" in json.loads(row)
            else:
                assert ElementTree.parse(zen.path).getroot().tag == "PhoronixTestSuite"
        page(1)
        assert zen.mem.get("channels") and zen.mem["rows"], zen.message
        shot("Memory")
        page(2)
        shot("Stability")
        press("reviewBench")
        assert obj("confirmBench").property("visible")
        QTest.keyClick(w, Qt.Key_Escape)
        wait(250)
        assert not bridge.running
        page(3)
        press("captureProfile")
        until(lambda: not zen.loading)
        assert zen.diff.get("staged") and zen.diff["identical"], zen.message
        shot("Profiles")
        copied = (zen.root / "profiles" / zen.diff["name"]).read_text()
        import re

        alternate = Path(temp.name) / "comparison.toml"
        alternate.write_text(
            re.sub(
                r"ppt_w = (\d+)",
                lambda m: "ppt_w = " + ("151" if m[1] == "150" else "150"),
                copied,
            )
        )
        zen.importData("profile", QUrl.fromLocalFile(str(alternate)))
        until(lambda: not zen.loading)
        assert zen.diff.get("staged") and zen.diff["diffs"], zen.message
        zen.stage()
        assert len(bridge.saved) == 1 and not bridge.pending
        assert bridge.loadProfile(0)[:2] == [1, 2]
        page(4)
        assert len(zen.diag.get("cores", [])) == 8
        shot("Processor")
        page(5)
        assert zen.diag.get("checks"), zen.message
        shot("Diagnostics")
        press("saveReport")
        until(lambda: not zen.loading)
        assert len(list((zen.root / "reports").glob("*.md"))) == 1
        page(6)
        assert len(zen.logs) == 2, zen.message
        press("compareRuns")
        until(lambda: not zen.loading)
        assert len(zen.statsData["rows"][0]["values"]) == 2
        obj("zenPage").setProperty("secondLog", zen.logs[1])
        wait(90)
        press("compareRuns")
        until(lambda: not zen.loading)
        assert len(zen.statsData["rows"][0]["values"]) == 5
        shot("Recordings")
        zen.request("export", zen.logs[0])
        until(lambda: not zen.loading)
        assert len(list((zen.root / "recordings").glob("pts-*.xml"))) == 1
        zen.importData(
            "recording", QUrl.fromLocalFile(str(zen.root / "recordings" / zen.logs[0]))
        )
        until(lambda: not zen.loading)
        assert len(zen.logs) == 3 and len(zen.statsData.get("names", [])) == 1, zen.message
        page(0)
        click(230, 152)
        shot("Telemetry")
        press("settingsButton")
        shot("Settings")
        press("tuningButton")
        assert w.property("warningVisible")
        QTest.keyClick(w, Qt.Key_Return)
        wait(390)
        assert bridge.igpuAvailable
        press("useCurrent")
        shot("Tuning")

        def preview(button, kind):
            press(button)
            assert obj("reviewDialog").property("visible") and bridge.pending[0] == kind
            QTest.keyClick(w, Qt.Key_Escape)
            wait(180)
            assert not bridge.pending and not bridge.busy

        # Stage each group through the real controls, then cancel every review.
        press("pbo0Down" if bridge.limits[0].value("staged") > 45 else "pbo0Up")
        preview("reviewMode", "pbo")
        press("useCurrent")
        press("curve0Down" if bridge.smuOffsets[0] > -35 else "curve0Up")
        preview("reviewCurve", "co")
        press("curveMode1")
        ui.number("curve0", -1 if any(x != -1 for x in bridge.smuOffsets) else 0)
        preview("reviewCurve", "co")
        press("useCurrent")
        v = bridge.igpuValue
        obj("gpuCurve").setProperty("value", -1 if v != -1 else 0)
        press("gpuReview")
        assert obj("reviewDialog").property("visible") and bridge.pending[0] == "igpu"
        QTest.keyClick(w, Qt.Key_Escape)
        wait(280)
        assert not bridge.pending and not bridge.busy
        press("side1")
        until(lambda: not bridge.busy)
        editor = bridge.ram
        assert len(editor.base) == 30 and not editor.draft, editor.status
        shot("RAM")
        ident = 0x20002
        clock = 0x20001
        cl = editor.base[ident].current
        freq = editor.base[clock].current
        direction = 1 if cl < editor.base[ident].high else -1
        step = direction * editor.base[ident].step
        target = editor.base[clock].choices[editor.base[clock].choices.index(freq) - 1]
        press("ram" + str(ident) + ("Up" if direction == 1 else "Down"))
        assert editor.draft == {ident: cl + step}
        press("ram" + str(ident) + ("Down" if direction == 1 else "Up"))
        assert not editor.draft
        ui.number("ram" + str(clock), target)
        assert editor.draft == {clock: target}
        press("ram" + str(ident) + ("Up" if direction == 1 else "Down"))
        press("settingsButton")
        press("tuningButton")
        assert editor.draft == {clock: target, ident: cl + step}
        press("reviewRAM")
        until(lambda: obj("ramReview").property("visible"))
        assert editor.review is not None
        QTest.keyClick(w, Qt.Key_Escape)
        wait(400)
        assert editor.review is None
        press("discardRAM")
        assert not editor.draft
        press("ram" + str(ident) + ("Up" if direction == 1 else "Down"))
        assert editor.draft == {ident: cl + step}
        press("discardRAM")
        assert not editor.draft and not (editor.root / "last-request.json").exists()
        press("zenButton")
        page(2)
        # Exercise the Qt subprocess, report persistence and stop guard
        # with a JSON fixture. The executable is explicitly /usr/bin/printf.
        fixture = dict(
            passed=True,
            cancelled=False,
            dmesg_readable=False,
            results=[dict(status="passed", core_index=0, **{"pass": 1})],
        )
        with (
            patch.object(
                main.zen,
                "bench_plan",
                return_value=(
                    ["/usr/bin/printf", "%s", json.dumps(fixture)],
                    "Fixture",
                    "Core 0",
                    1,
                ),
            ),
            patch.object(bridge.s, "temp", return_value=70),
        ):
            assert bridge.runZenTest(0, 1, 1, 1, 0)
            until(lambda: not bridge.running)
            assert (
                zen.test["result"] == "Completed" and bridge.history[0]["result"] == "Completed"
            )
            QTest.keyClick(w, Qt.Key_Escape)
            wait(240)
            for value in [None, 85.0]:
                with patch.object(bridge.s, "temp", return_value=value):
                    assert not bridge.runZenTest(0, 1, 1, 1, 0) and not bridge.running
        print(
            "PASS • 7 pages, CSV/JSONL/XML, stop, comparison, import, export, report, profiles, CO/PBO/iGPU cancel, RAM edit/review/discard, synthetic test and guard",
            flush=True,
        )
        app.exit(0)
    except BaseException:
        traceback.print_exc()
        app.exit(1)


QTimer.singleShot(660, check)
rc = app.exec()
engine, w = None, None
temp.cleanup()
sys.exit(rc)
