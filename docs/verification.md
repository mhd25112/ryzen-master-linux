# Verification for 3.1.2.5621-4

The test system ran Pop!_OS 26.04 x86-64 on an AMD Ryzen 7 9800X3D with an MSI MPG B650I EDGE WIFI and two active DDR5 channels. ZenSMU 0.13.9-1 reported the `ryzen_smu` 0.4.2 DKMS module loaded and configured for boot.

**No firmware settings were written during verification.** A preview tests the request that ZenSMU would submit. It cannot establish what the firmware will accept, persist or recover from.

## Build and desktop

| Check | Result |
| --- | --- |
| Independent build | Built the Debian package in a clean Python environment with the pinned Qt wheels and the verified AMD installer. The extracted ELF matched the installed executable byte for byte. |
| Resource verification | Verified 229 resources inside the Qt bundle against the two inspection trees. 186 matched AMD’s originals, 40 were adapted and 3 were added. |
| Offline suite | All 31 tests passed, including incorrect core maps, out-of-range limits, mismatched readback, channel disagreement, stale previews and unrecognized stress binaries. |
| Desktop UI | Passed navigation, warnings, stress dialog, profile save/load, simulated telemetry and temperature cutoff tests in a virtual display. |
| ZenSMU UI | Passed all seven pages, recording and comparison, file import and export, diagnostics, profile handling, cancelling an iGPU change and editing, reviewing and discarding a RAM change. |
| Stress testing | A brief single-thread AMD engine run was checked during development. The ZenSMU workload results and stop conditions were tested using simulated data. No sustained stability test was performed. |

## Hardware checks

The rebuilt executable passed `--check` and the two diagnostics below. Measurements are specific to this machine.

| Command | Operations previewed | Writes |
| --- | --- | ---: |
| `ryzen-master --check-smu` | 8 per-core, 1 all-core, 6 PBO and 1 integrated Radeon | 0 |
| `ryzen-master --check-ram` | 30 AOD v6 parameters checked against both active channels | 0 |

The CPU returned zero for all eight curve offsets and the integrated graphics offset. Reported limits were 162 W PPT, 120 A TDC, 180 A EDC, 95 °C Tctl, 1× scalar and 5250 MHz Fmax. The firmware rejected Curve Shaper with `UNKNOWN_CMD`.

The memory controller reported 2400 MHz MCLK, or 4800 MT/s, with primary timings of 40-40-40-77. The following controls passed preview on this board.

| Group | Fields |
| --- | --- |
| Clock and primary timings | MCLK, tCL, tRCD, tRP, tRAS, tRC, tWR |
| Secondary timings | tRFC1, tRFC2, tRFCsb, tRTP, tRRDS, tRRDL, tFAW, tWTRS, tWTRL |
| Turnaround timings | tRDRDSCL, tRDRDSC, tRDRDSD, tRDRDDD, tWRWRSCL, tWRWRSC, tWRWRSD, tWRWRDD, tRDWR, tWRRD |
| Nitro and power | RX data, TX data, control line, power down |

## Limits

- Live writes, post-write readback, rollback, training after a cold boot and recovery from a failed boot remain unverified on hardware.
- The editor requires agreement between the firmware and both channels. Other boards and firmware revisions may expose fewer fields.
- GitHub Actions runs the offline suite only. Repeating the [build and UI checks](../BUILD.md) requires the matching installer and local hardware.

[Controls and recovery](../app/README.md) · [Screenshots](screenshots.md) · [Project overview](../README.md)
