"""Qt desktop integration with temporary storage, fixed sensors and blocked hardware access."""

import json
import os
import sys
import tempfile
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
]
import main

main.HERE = lib
main.stress.WORKER = lib / "rm-stress"
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from ui_tools import UI


class Sensors:
    cpu = "Ryzen 7 9800X3D test fixture"
    board = "Test fixture"
    top = 5250
    supported = True
    power = "Balanced"
    threads = list(range(16))
    cores = [[i, i + 8] for i in range(8)]
    chips = [0] * 8
    rank = list(range(8))
    frame = 0

    def snapshot(self):
        self.frame += 1
        return dict(
            peak=4200,
            clock=[4200] * 8,
            load=[6.5] * 8,
            util=6.5,
            avg=4200,
            temp=52,
            tempText="52 °C",
            ccd=49.0,
            mem=25,
            total="32.0",
            avail="24.0",
            used="8.0",
            ramtemp=None,
            gputemp=None,
            boost="Enabled",
            power="Balanced",
            driver="fixture",
            epp="Balance",
            cap=5250,
        )

    def temp(self):
        return 52.0


with (
    patch.object(main.sensors, "Sensors", Sensors),
    patch.object(main.tuning, "detection", return_value=(False, "Offline test")),
):
    app, b, e = main.start()
w = e.rootObjects()[0]
ui = UI(w)
obj, press = ui.obj, ui.press
wait = QTest.qWait


def shot(name):
    if out:
        out.mkdir(parents=True, exist_ok=True)
        wait(150)
        assert w.grabWindow().save(str(out / (name + ".png")))


def check():
    try:
        assert w.width() == 1328 and w.height() == 800
        assert len(b.s.cores) == 8 and obj("activePage").property("visible")
        assert not b.saved and not b.running
        press("stressButton")
        popup = obj("stressDialog")
        assert popup.property("visible") and popup.property("workload") == 1
        shot("dialog")
        QTest.keyClick(w, Qt.Key_Escape)
        wait(200)
        assert not popup.property("visible")
        press("tuningButton")
        assert w.property("warningVisible")
        QTest.keyClick(w, Qt.Key_Return)
        wait(300)
        assert not w.property("warningVisible")
        press("controlMode0")
        press("controlMode1")
        press("curveMode2")
        press("curve0Down")
        ui.number("pbo0", 125)
        shot("tuning")
        press("saveProfile")
        assert obj("saveDialog").property("visible")
        for key in [Qt.Key_D, Qt.Key_E, Qt.Key_M, Qt.Key_O, Qt.Key_Return]:
            QTest.keyClick(w, key)
        wait(220)
        assert not obj("alert").property("visible") and not obj("saveDialog").property("visible")
        saved = json.loads((main.STATE / "profiles.json").read_text())["demo"]
        assert saved["mode"] == 1 and saved["curve"] == 2, saved
        assert saved["per"] == [-1] + [0] * 7 and saved["limits"] == [125, 0, 0, 0, 0, 0], saved
        press("curve0Up")
        press("controlMode0")
        press("profileList")
        shot("profile-picker")
        QTest.keyClick(w, Qt.Key_Down)
        QTest.keyClick(w, Qt.Key_Return)
        wait(350)
        assert "Loaded" in b.status, b.status
        assert saved == b.get_profile(1, 2, saved["linux"])
        assert obj("curve0").property("value") == -1
        press("settingsButton")
        press("side1")
        press("dashboardButton")
        for side in (2, 0, 1):
            press("side" + str(side))
            assert w.property("panel") == side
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
    patch.object(
        main.tuning, "call", side_effect=AssertionError("Power or SMU calls prohibited")
    ),
    patch.object(main.stress, "command", side_effect=AssertionError("Workloads prohibited")),
    patch.object(main.sensors, "system_profile", return_value="Balanced"),
):
    rc = app.exec()
e, w = None, None
temp.cleanup()
sys.exit(rc)
