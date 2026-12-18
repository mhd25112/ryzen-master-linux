"""Run on an extracted build under the documented virtual display. No real workloads or writes."""

import os, sys, tempfile, json
from pathlib import Path
from unittest.mock import patch

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
temp = tempfile.TemporaryDirectory()
for key in ("STATE", "CACHE", "CONFIG"):
    os.environ["XDG_" + key + "_HOME"] = str(Path(temp.name) / key)
lib = root / "usr/lib/ryzen-master"
sys.path[:0] = [
    str(Path(__file__).resolve().parents[1] / "app"),
    str(lib / "python"),
    str(root / "usr/lib/python"),
]
import main

main.HERE = lib
from PySide6.QtCore import QTimer, QObject, Qt, QPoint
from PySide6.QtTest import QTest

# Force offline mode for the isolated profile and thermal guard fixtures.
with patch.object(main.tuning, "detection", return_value=(False, "Offline test")):
    app, b, e = main.start()
w = e.rootObjects()[0]
wait = QTest.qWait


def click(x, y):
    QTest.mouseMove(w, QPoint(x, y))
    QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    wait(320)


def shot(name):
    if out:
        out.mkdir(parents=True, exist_ok=True)
        wait(150)
        assert w.grabWindow().save(str(out / (name + ".png")))


def check():
    try:
        assert w.width() == 1328 and w.height() == 800
        assert b.snap["peak"] > 0 and b.snap["temp"] is not None
        assert len(b.s.cores) == 8
        assert w.findChild(QObject, "activePage").property("item")
        assert not b.saved and not b.running
        click(1110, 23)
        popup = w.findChild(QObject, "stressDialog")
        assert popup.property("visible") and popup.property("iStressTestHardwareIndex") == 1
        shot("dialog")
        QTest.keyClick(w, Qt.Key_Escape)
        wait(350)
        assert not popup.property("visible")
        click(420, 26)
        assert w.property("showEulaPopup")
        QTest.keyClick(w, Qt.Key_Return)
        wait(380)
        assert not w.property("showEulaPopup")
        click(426, 194)
        click(454, 475)
        shot("tuning")
        click(650, 536)
        click(594, 260)
        QTest.keyClick(w, Qt.Key_A, Qt.ControlModifier)
        for key in [Qt.Key_1, Qt.Key_2, Qt.Key_5, Qt.Key_Return]:
            QTest.keyClick(w, key)
        wait(230)
        click(940, 778)
        click(600, 414)
        for key in [Qt.Key_D, Qt.Key_E, Qt.Key_M, Qt.Key_O]:
            QTest.keyClick(w, key)
        click(754, 472)
        saved = json.loads((main.STATE / "profiles.json").read_text())["demo"]
        assert saved["mode"] == 1 and saved["curve"] == 2
        assert saved["per"] == [-1] + [0] * 7 and saved["limits"] == [125, 0, 0, 0, 0, 0], saved
        click(653, 536)
        click(355, 194)
        click(375, 350)
        click(337, 136)
        click(260, 209)
        assert "Loaded" in b.status
        assert saved == b.get_profile(1, 2, saved["linux"])
        click(535, 24)
        click(51, 151)
        click(294, 24)
        click(52, 217)
        click(52, 90)
        click(52, 155)
        shot("back")
        # Verify the stream and dry UI using invented readings in a temporary test only.
        b._ready = True
        b._state = "Fixture"
        fixture = {
            "ppt_limit_w": 100,
            "ppt_value_w": 50,
            "edc_limit_a": 123,
            "edc_value_a": 88,
            "tdc_limit_a": 93,
            "tdc_value_a": 56,
            "tctl_limit_c": 91,
        }
        with patch.object(main.tuning, "telemetry", return_value=fixture):
            b.finishAction(("read", ([-1, -2, -3, -4, -5, -6, -7, 0], fixture), ""))
            wait(350)
            assert len(b.more) == 3 and len(b.smuOffsets) == 8
            b.recordSMU(None)
            assert not b.more and not b.smuOffsets
        # Sensor loss or excessive heat must block launch before creating a process.
        for t in [None, 85.0, 92.0]:
            with patch.object(b.s, "temp", return_value=t):
                assert not b.startTest(1, 1) and not b.running
        assert not b.pending and not b.busy and not b.running
        print(
            "Passed dashboard, stress dialog, warning, save/load, tabs, simulated telemetry and thermal guard checks."
        )
        app.exit(0)
    except BaseException:
        import traceback

        traceback.print_exc()
        app.exit(1)


QTimer.singleShot(500, check)
with (
    patch.object(main.tuning, "call", side_effect=AssertionError("Power or SMU calls prohibited")),
    patch.object(main.stress, "command", side_effect=AssertionError("Workloads prohibited")),
):
    rc = app.exec()
e, w = None, None
temp.cleanup()
sys.exit(rc)
