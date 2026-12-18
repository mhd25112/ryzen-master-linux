"""Offline tests. No subprocess, firmware operation or CPU workload is permitted."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "app"))
import sensors
import stress
import tuning

GROUPS = [[i, i + 8] for i in range(8)]
PREVIEW = dict(dry_run=True, applied=False, rolled_back=False, operations=[{"label": "test"}])
APPLIED = dict(dry_run=False, applied=True, rolled_back=False)


def state(margins=None, ppt=130):
    rows = [
        dict(core_index=i, linux_cpus=cpus, margin=(margins or [0] * 8)[i])
        for i, cpus in enumerate(GROUPS)
    ]
    return dict(
        codename="granite-ridge",
        guard_tripped=False,
        co={"cores": rows},
        telemetry=dict(ppt_limit_w=ppt, tdc_limit_a=90, edc_limit_a=125, tctl_limit_c=95),
    )


class Offline(unittest.TestCase):
    def setUp(self):
        block = patch("subprocess.run", side_effect=AssertionError("Subprocesses disabled"))
        block.start()
        self.addCleanup(block.stop)
        self.p = dict(mode=1, linux=1, curve=2, per=[-1] + [0] * 7, all=-2, limits=[125, 0, 0, 0])

    def test_native_workloads(self):
        with patch.object(stress, "available", return_value="native"):
            self.assertEqual(
                stress.command(0, 60, None, [0, 1]), [str(stress.WORKER), "mixed", "60", "all"]
            )
            self.assertEqual(stress.command(1, 1, 0, [0, 1])[1:], ["cpu", "1", "0"])
            self.assertEqual(stress.command(2, 600, 1, [0, 1])[1:], ["ram", "600", "1"])

    def test_missing_worker(self):
        with patch.object(stress, "available", return_value=""):
            with self.assertRaises(ValueError):
                stress.command(1, 1, None, [0, 1])

    def test_shape_and_types(self):
        for k, v in (
            ("all", True),
            ("all", -36),
            ("all", 31),
            ("curve", 3),
            ("per", [0] * 7),
            ("mode", -1),
            ("limits", [0, 0, 0, 96]),
            ("other", 0),
        ):
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                tuning.validate({**self.p, k: v}, 8)

    def test_curve_commands(self):
        cmd = tuning.plan("co", self.p, 8)
        self.assertEqual(cmd, ["co", "set", "--core", "0=-1,1=0,2=0,3=0,4=0,5=0,6=0,7=0"])
        self.p["curve"] = 1
        self.assertEqual(tuning.plan("co", self.p, 8), ["co", "set", "--all", "-2"])
        self.p["curve"] = 0
        with self.assertRaises(ValueError):
            tuning.plan("co", self.p, 8)

    def test_pbo_units_omission_and_bounds(self):
        live = state()["telemetry"]
        self.assertEqual(tuning.plan("pbo", self.p, 8, live), ["pbo", "set", "--ppt", "125W"])
        self.p["limits"] = [0, 84, 105, 82]
        self.assertEqual(
            tuning.plan("pbo", self.p, 8, live)[2:],
            ["--tdc", "84A", "--edc", "105A", "--tctl", "82C"],
        )
        for invalid in (
            [0, 0, 0, 0],
            [30, 0, 0, 0],
            [231, 0, 0, 0],
            [0, 0, 82, 0],
            [0, 90, 85, 0],
            [0, 0, 0, 58],
        ):
            self.p["limits"] = invalid
            with self.subTest(values=invalid), self.assertRaises(ValueError):
                tuning.plan("pbo", self.p, 8, live)

    def test_unknown_live_limits(self):
        for value in (None, float("nan"), True, 0, -12):
            with self.assertRaises(ValueError):
                tuning.plan("pbo", self.p, 8, state(ppt=value)["telemetry"])

    def test_six_controls_and_profile_upgrade(self):
        live = dict(state()["telemetry"], scalar=1, fmax_mhz=5250)
        self.assertEqual(tuning.validate(self.p, 8)["limits"], [125, 0, 0, 0, 0, 0])
        self.p["limits"] = [140, 0, 0, 0, 2, 5300]
        self.assertEqual(
            tuning.plan("pbo", self.p, 8, live),
            ["pbo", "set", "--ppt", "140W", "--scalar", "2", "--fmax", "5300MHz"],
        )
        for scalar, clock in [(5, 0), (0, 5451), (0, 1999)]:
            self.p["limits"] = [0, 0, 0, 0, scalar, clock]
            with self.assertRaises(ValueError):
                tuning.plan("pbo", self.p, 8, live)
        self.p["limits"] = [0, 0, 0, 0, 1, 5450]
        with self.assertRaises(ValueError):
            tuning.plan("pbo", self.p, 8, {**live, "fmax_mhz": 5100})
        with self.assertRaises(ValueError):
            tuning.plan("pbo", self.p, 8, state()["telemetry"])

    def test_skip_unchanged_and_check_mismatch(self):
        live = state()["telemetry"]
        self.p["limits"] = [130, 90, 125, 95, 0, 0]
        with self.assertRaisesRegex(ValueError, "already match"):
            tuning.proposed("pbo", self.p, GROUPS, [0] * 8, live)
        self.p["limits"][0] = 128
        chosen, review = tuning.proposed("pbo", self.p, GROUPS, [0] * 8, live)
        self.assertEqual(chosen["limits"], [128, 0, 0, 0, 0, 0])
        with patch.object(tuning, "call", return_value=json.dumps(state(ppt=129))) as call:
            with self.assertRaisesRegex(ValueError, "after review"):
                tuning.execute("pbo", chosen, GROUPS, review)
            self.assertEqual(call.call_count, 1)
        with self.assertRaisesRegex(ValueError, "disabled"):
            tuning.proposed("pbo", self.p, GROUPS, [0] * 8, {**live, "locked": True})

    def test_read_only_diagnostic(self):
        st = state()
        st["pbo"] = dict(fmax_mhz=5250, scalar=1.0)
        replies = list(map(json.dumps, [st, PREVIEW, PREVIEW, PREVIEW, st]))
        with patch.object(tuning, "call", side_effect=replies) as call:
            result = tuning.diagnostic(GROUPS)
            self.assertEqual(result["writes"], 0)
            self.assertEqual(len(result["pbo"]), 6)
            for item in call.call_args_list:
                args = item.args[0]
                self.assertNotIn(tuning.PK, args)
                self.assertNotIn("--yes", args)
                self.assertTrue(args[1] == "status" or "--dry-run" in args)

    def test_unsupported_host(self):
        self.assertFalse(tuning.detection(False)[0])
        for invalid in (dict(guard_tripped=True), dict(codename="other"), dict(co=None)):
            with patch.object(
                tuning, "call", return_value=json.dumps({**state(), **invalid})
            ) as call:
                with self.assertRaises(ValueError):
                    tuning.execute("co", self.p, GROUPS)
                self.assertEqual(call.call_count, 1)

    def test_wrong_mapping(self):
        with patch.object(tuning, "call", return_value=json.dumps(state())) as call:
            with self.assertRaises(ValueError):
                tuning.execute("co", self.p, GROUPS[::-1])
            self.assertEqual(call.call_count, 1)

    def test_failed_preview_cannot_write(self):
        for error in (dict(operations=[]), dict(applied=True), dict(dry_run=False)):
            with patch.object(
                tuning,
                "call",
                side_effect=[json.dumps(state()), json.dumps({**PREVIEW, **error})],
            ) as call:
                with self.assertRaises(ValueError):
                    tuning.execute("co", self.p, GROUPS)
                self.assertEqual(call.call_count, 2)
                self.assertIn("--dry-run", call.call_args.args[0])
                self.assertNotIn(tuning.PK, call.call_args.args[0])

    def test_mock_success_and_verification_order(self):
        for mode, readback in [("co", state(self.p["per"])), ("pbo", state(ppt=125))]:
            with patch.object(
                tuning,
                "call",
                side_effect=list(map(json.dumps, [state(), PREVIEW, APPLIED, readback])),
            ) as call:
                result = tuning.execute(mode, self.p, GROUPS)
                self.assertEqual(result[1], readback["telemetry"])
                args = [item.args[0] for item in call.call_args_list]
                self.assertEqual(args[0], args[3])
                self.assertIn("--dry-run", args[1])
                self.assertEqual(args[2][:2], [tuning.PK, tuning.ZEN])
                self.assertIn("--yes", args[2])
                self.assertEqual(args[1][1:-2], args[2][2:-2])

    def test_mismatched_readback(self):
        for mode, st in (("co", state()), ("pbo", state()), ("pbo", state(ppt=None))):
            with patch.object(
                tuning, "call", side_effect=list(map(json.dumps, [state(), PREVIEW, APPLIED, st]))
            ):
                with self.assertRaisesRegex(RuntimeError, "verification failed"):
                    tuning.execute(mode, self.p, GROUPS)

    def test_tick_deltas(self):
        self.assertEqual(sensors.busy({"cpu": (10, 8)}, {"cpu": (110, 40)}, "cpu"), 68.0)
        self.assertEqual(sensors.busy({}, {}, "cpu"), 0)

    def test_stress_outcome(self):
        ok = json.dumps(dict(passed=True, workers=4, rounds=40))
        self.assertTrue(stress.passed(0, ok))
        self.assertFalse(stress.passed(1, ok))
        for result in (
            [],
            {},
            {"passed": True},
            {"passed": 1, "workers": 1, "rounds": 4},
            dict(passed=False, workers=4, rounds=40),
            dict(passed=True, workers=4, rounds=3),
            dict(passed=True, workers=False, rounds=1),
        ):
            self.assertFalse(stress.passed(0, json.dumps(result)))
        self.assertFalse(stress.passed(0, "interrupted"))

    def test_invalid_test_inputs(self):
        with patch.object(stress, "available", return_value="simulated"):
            for args in (
                (3, 1, 0),
                (1, 0, 0),
                (1, 601, 0),
                (1, 1, 2),
                (True, 1, 1),
                (1, 1, False),
                (1, 1.0, 0),
            ):
                with self.assertRaises(ValueError):
                    stress.command(*args, [0, 1])


if __name__ == "__main__":
    unittest.main()
