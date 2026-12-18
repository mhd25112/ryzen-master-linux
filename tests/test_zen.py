"""Offline tests for typed ZenSMU inputs, reports and guard paths."""

import json
from pathlib import Path
import sys
import unittest
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import zen, tuning

GROUPS = [[i, i + 8] for i in range(8)]
LIVE = ([0] * 8, {"igpu": 0, "ppt_limit_w": 162, "tdc_limit_a": 120, "edc_limit_a": 180})


class ZenTests(unittest.TestCase):
    def setUp(self):
        mock = patch("subprocess.run", side_effect=AssertionError("Offline test"))
        mock.start()
        self.addCleanup(mock.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_recordings(self):
        (self.folder / "a.csv").write_text("timestamp_unix_ms,ppt_w,tdc_a\n0,15,\n500,35,4\n")
        (self.folder / "b.jsonl").write_text(json.dumps(dict(timestamp_unix_ms=20, ppt_value_w=23)))
        result = zen.compare_recordings(self.folder, ["a.csv", "b.jsonl"])
        self.assertEqual(result["rows"][0]["values"], ["25.0", "35.0", "23.0", "23.0", "-2.0"])
        self.assertEqual(result["rows"][1]["values"][2:], ["—", "—", "—"])
        self.assertIn("0.5 s", result["summary"])

    def test_bad_input(self):
        (self.folder / "a.csv").write_text("timestamp_unix_ms,ppt_w\n2,NaN\n")
        (self.folder / "link.csv").symlink_to(self.folder / "a.csv")
        for name in ["a.csv", "../a.csv", "link.csv", "a.xml"]:
            with self.assertRaises(ValueError):
                zen.recording_stats(self.folder, name)
        with self.assertRaises(ValueError):
            zen.private_folder(self.folder, "../profiles")
        with self.assertRaises(ValueError):
            zen.profile_result(self.folder, "../bad.toml", GROUPS)

    def test_memory(self):
        info = zen.memory_table(
            dict(
                umc_channels=[
                    dict(channel=0, tcl=40, cmd_2t=False),
                    dict(channel=1, tcl=42, cmd_2t=True),
                ],
                spd_modules=[
                    dict(
                        dram_type="DDR5",
                        profiles=[
                            dict(data_rate_mts=77, name="wrong"),
                            dict(data_rate_mts=4800, name="valid"),
                        ],
                    )
                ],
            )
        )
        self.assertEqual(info["rows"][0]["cells"], ["40", "42"])
        self.assertTrue(info["rows"][0]["differs"])
        self.assertEqual(info["rows"][1]["cells"], ["1T", "2T"])
        self.assertEqual(info["modules"][0]["ignored"], 1)
        self.assertEqual(len(info["modules"][0]["profiles"]), 1)

    def test_bench(self):
        args, _, _, seconds = zen.bench_plan(0, 0, 10, 2, 8, 16)
        self.assertEqual(seconds, 160)
        self.assertNotIn("--cores", args)
        self.assertEqual(zen.bench_plan(5, 8, 1, 1, 8, 16)[0][3], "7")
        self.assertIn("--mem-percent", zen.bench_plan(6, 2, 3, 1, 8, 16, 20)[0])
        for cfg in [
            (6, 0, 10, 1, 0),
            (8, 0, 5, 2, 0),
            (2, 9, 5, 1, 0),
            (6, 2, 2, 1, 75),
            (0, 0, 300, 3, 0),
        ]:
            with self.assertRaises(ValueError):
                zen.bench_plan(*cfg[:4], 8, 16, cfg[4])

    def test_no_false_pass(self):
        single = dict(
            passed=True,
            cancelled=False,
            threads=1,
            status="passed",
            bytes_verified_gb=5,
            throughput_gb_s=10,
        )
        ok, report = zen.bench_result(0, json.dumps(single), "")
        self.assertTrue(ok)
        self.assertEqual(report["details"][0]["speed"], "10.00 GB/s")
        for change in [
            dict(status="failed-mce"),
            dict(cancelled=True),
            dict(mce_delta_corrected=1),
            dict(passed=False),
            dict(error="fault"),
        ]:
            self.assertFalse(zen.bench_result(0, json.dumps({**single, **change}), "")[0])
        self.assertFalse(zen.bench_result(0, json.dumps(single), "Thermal stop")[0])
        self.assertFalse(zen.bench_result(1, json.dumps(single), "")[0])
        self.assertFalse(zen.bench_result(0, '{"passed":true,"cancelled":false}', "")[0])
        self.assertFalse(zen.bench_result(0, "bad", "")[0])

    def profile(self, body):
        f = self.folder / "data.toml"
        f.write_text("schema=1\n" + body)
        with (
            patch.object(
                zen, "read", side_effect=[{"valid": True}, {"diffs": [], "identical": True}]
            ),
            patch.object(tuning, "status", return_value=LIVE),
        ):
            return zen.profile_result(self.folder, f.name, GROUPS)

    def test_target_and_bounds(self):
        with self.assertRaises(ValueError):
            self.profile('[target]\ncodename="unknown"')
        with self.assertRaises(ValueError):
            self.profile("[curve_optimizer.per_core]\n9=0")
        self.assertIsNone(self.profile("[pbo]\nppt_w=400")["staged"])
        self.assertIsNone(self.profile("[curve_optimizer]\nigpu=5")["staged"])
        staged = self.profile("[curve_optimizer.per_core]\n3=-5\n[pbo]\nppt_w=125")["staged"]
        self.assertEqual(staged["per"], [0, 0, 0, -5, 0, 0, 0, 0])
        self.assertEqual(staged["limits"], [125, 0, 0, 0, 0, 0])

    def test_gpu_guard(self):
        with (
            patch.object(tuning, "status", return_value=LIVE),
            patch.object(tuning, "call") as call,
        ):
            for tgt, reviewed in [(0, 0), (-26, 0), (-3, 1), (-3, None), (31, 0)]:
                with self.assertRaises(ValueError):
                    tuning.apply_igpu(tgt, GROUPS, reviewed)
            call.assert_not_called()

    def test_gpu_readback(self):
        for after, match in [
            (([0] * 8, {"igpu": -2}), True),
            (([0] * 8, {"igpu": -1}), False),
            (([1] * 8, {"igpu": -2}), False),
        ]:
            calls = [
                json.dumps(dict(dry_run=True, applied=False, operations=[{}])),
                json.dumps(dict(applied=True, rolled_back=False)),
            ]
            with (
                patch.object(tuning, "status", side_effect=[LIVE, after]),
                patch.object(tuning, "call", side_effect=calls) as call,
            ):
                if match:
                    self.assertEqual(tuning.apply_igpu(-2, GROUPS, 0), after)
                else:
                    with self.assertRaises(RuntimeError):
                        tuning.apply_igpu(-2, GROUPS, 0)
                self.assertIn("--dry-run", call.call_args_list[0].args[0])
                self.assertEqual(
                    call.call_args_list[1].args[0],
                    [tuning.PK, tuning.ZEN, "co", "set", "--igpu", "-2", "--yes", "--json"],
                )
