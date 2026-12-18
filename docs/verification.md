# Verification for 3.1.2.5621-5

The test system ran Pop!_OS 26.04 x86-64 on an AMD Ryzen 7 9800X3D with an MSI MPG B650I EDGE WIFI and two active DDR5 channels. ZenSMU 0.13.9-1 reported the `ryzen_smu` 0.4.2 DKMS module loaded and configured for boot.

**No firmware settings were written during verification.** A preview tests the request that ZenSMU would submit. It cannot establish what the firmware will accept, persist or recover from.

## Build and desktop

| Check | Result |
| --- | --- |
| Independent build | Built the package with an empty home directory. A system call trace showed no access to the AMD installer, previous installation, Windows files or network. |
| Package audit | Verified all 44 payload files including the native desktop and workload executables. The remaining files are text, Qt Quick components and SVG artwork. |
| Installation | Upgraded the previous package on Pop!_OS. Verified the installed files with `dpkg -V`, compared the executable with the package and launched the desktop diagnostic under COSMIC and Xvfb. |
| Offline suite | All 32 tests passed, including incorrect core maps, invalid limits, mismatched readback, channel disagreement, stale previews, missing worker and malformed workload results. |
| Desktop UI | Passed navigation, warnings, stress dialog, profile edits, keyboard save, reload, simulated telemetry and temperature cutoff tests in a virtual display. |
| ZenSMU UI | Passed all seven pages, recording, comparison, import, export, diagnostics and profile handling. Reviewed and cancelled all-core and per-core CO, PBO, integrated graphics and RAM changes. The RAM draft survived a tab switch and was discarded. |
| Stress testing | Passed the native worker’s short calculation and memory self-test. The ZenSMU workload results and stop conditions used simulated data. No sustained workload ran during verification. |

## Hardware checks

The installed executable passed `--check` and the two diagnostics below. Measurements are specific to this machine.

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
- The [hardware UI test](../BUILD.md#testing) needs a compatible test system. GitHub Actions runs the package, offline and simulated desktop checks.

[Controls and recovery](../app/README.md) · [Screenshots](screenshots.md) · [Project overview](../README.md)
