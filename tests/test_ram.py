"""Offline AOD tests. Never launches a process."""

import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import ram

CL = 0x20002
CLK = ram.MCLK


def info():
    def parameter(n, name, cur, bounds):
        return dict(id=n, name=name, current=cur, bounds=bounds)

    return dict(
        dram_type="DDR5",
        aod=dict(
            available=True,
            command_buffer_supported=True,
            version=6,
            parameters=[
                parameter(0x10003, "Get OC Disable", 0, {}),
                parameter(
                    CLK, "Set Mem Clock", 2400, {"Discrete": {"options": [2300, 2400, 2500]}}
                ),
                parameter(CL, "Set Tcl", 40, {"Range": {"min": 22, "max": 62, "step": 2}}),
                parameter(
                    0x30001, "Set VDDIO", 1100, {"Range": {"min": 800, "max": 1650, "step": 10}}
                ),
            ],
        ),
        umc_channels=[dict(channel=i, mclk_mhz=2400, tcl=40) for i in range(2)],
    )


def preview():
    return dict(
        action="memory set",
        dry_run=True,
        applied=False,
        operations=[dict(opcode=5, args=[CL, 42, 0, 0, 0, 0], current="40", target="42")],
    )


class MemoryEditor(unittest.TestCase):
    def setUp(self):
        guard = patch("subprocess.run", side_effect=AssertionError("Firmware calls prohibited"))
        guard.start()
        self.addCleanup(guard.stop)
        self.snap = info()
        self.base = ram.fields(self.snap)

    def test_no_raw_or_voltage(self):
        self.assertEqual(set(self.base), {CL, CLK})
        for edits in (
            {0x30001: 1100},
            {0x10003: 1},
            {CL: 41},
            {CL: True},
            {CL: 64},
            {CLK: 2450},
            {},
        ):
            with self.assertRaises(ValueError):
                ram.command(self.base, edits)

    def test_unsupported_firmware(self):
        for key, value in [
            ("version", 5),
            ("command_buffer_supported", False),
            ("available", False),
        ]:
            s = info()
            s["aod"][key] = value
            with self.assertRaises(ValueError):
                ram.fields(s)
        self.snap["aod"]["parameters"][0]["current"] = 1
        with self.assertRaises(ValueError):
            ram.fields(self.snap)

    def test_channel_agreement(self):
        self.snap["umc_channels"][1]["tcl"] = 42
        self.assertNotIn(CL, ram.fields(self.snap))
        self.assertIn("Unconfirmed", ram.compare(self.snap, {CL: 42}))
        self.snap["umc_channels"][0]["tcl"] = 42
        self.assertIn("AOD mismatch", ram.compare(self.snap, {CL: 42}))
        self.snap["aod"]["parameters"][2]["current"] = 42
        self.assertIn("Verified", ram.compare(self.snap, {CL: 42}))

    def test_mislabeled_field(self):
        self.snap["aod"]["parameters"][2]["name"] = "Set SMTEn"
        self.assertNotIn(CL, ram.fields(self.snap))

    def test_verify_exact_preview(self):
        for k, v in [
            ("opcode", 2),
            ("args", [CLK, 42, 0, 0, 0, 0]),
            ("target", "41"),
            ("current", "39"),
        ]:
            plan = preview()
            plan["operations"][0][k] = v
            with patch.object(ram.zen, "read", return_value=plan), self.assertRaises(ValueError):
                ram.preview(self.base, {CL: 42})
        with patch.object(ram.zen, "read", return_value=preview()) as run:
            self.assertEqual(
                ram.preview(self.base, {CL: 42}), ["memory", "set", "--param", "0x20002=42"]
            )
            self.assertEqual(run.call_args.args[-1], "--dry-run")

    def test_drift_blocks_apply(self):
        self.snap["umc_channels"][0]["mclk_mhz"] = 2500
        with (
            patch.object(ram.tuning, "status", return_value=([0] * 8, {})),
            patch.object(ram, "snapshot", return_value=self.snap),
            self.assertRaisesRegex(ValueError, "settings changed"),
        ):
            ram.verified_plan([], self.base, {CL: 42})

    def test_unverified_is_not_success(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(ram.tuning, "status", return_value=([0] * 8, {})),
            patch.object(ram, "snapshot", return_value=self.snap),
            patch.object(ram.zen, "read", return_value=preview()),
            patch.object(
                ram.tuning,
                "call",
                return_value=json.dumps(dict(applied=True, dry_run=False, rolled_back=False)),
            ) as run,
        ):
            path = Path(tmp) / "request.json"
            _, result = ram.apply([], self.base, {CL: 42}, path)
            self.assertIn("Unconfirmed", result)
            self.assertEqual(json.loads(path.read_text())["before"][str(CL)], 40)
            self.assertEqual(
                run.call_args.args[0],
                [
                    ram.tuning.PK,
                    ram.tuning.ZEN,
                    "memory",
                    "set",
                    "--param",
                    "0x20002=42",
                    "--yes",
                    "--json",
                ],
            )
