# Ryzen Master for Linux

[![Build and tests](https://github.com/mhd25112/ryzen-master-linux/actions/workflows/tests.yml/badge.svg)](https://github.com/mhd25112/ryzen-master-linux/actions/workflows/tests.yml) [![Releases](https://img.shields.io/github/v/release/mhd25112/ryzen-master-linux?label=release&color=e25b24)](https://github.com/mhd25112/ryzen-master-linux/releases)

Monitor a Ryzen 7 9800X3D, inspect both DDR5 channels, and review changes to Curve Optimizer, Precision Boost Overdrive and memory timings from a native Qt desktop app.

**[Download the Debian package](https://github.com/mhd25112/ryzen-master-linux/releases/download/v3.1.2.5621-5/ryzen-master-linux_3.1.2.5621-5_amd64.deb)** for Pop!_OS 26.04 x86-64. The app builds, installs and runs entirely on Linux. No AMD installer, Windows libraries, Wine or Proton are required.

The controls follow the Ryzen Master 3.1.2.5621 workflows from the original port. This release includes its own Qt Quick interface, icons and CPU and memory tests. Linux sensors supply dashboard data. [ZenSMU](https://github.com/brauliobo/zensmu/tree/v0.13.9) supplies firmware telemetry and tuning. AMD does not maintain this project.

[Installation](#installation) · [Build from source](BUILD.md) · [Screenshots](docs/screenshots.md) · [Controls and recovery](app/README.md) · [Test results](docs/verification.md)

![Live CPU dashboard with core clocks, loads and curve offsets on a Ryzen 7 9800X3D](docs/screenshots/dashboard.png)

## What works

| Area | Features |
| --- | --- |
| Dashboard | Per-core frequency and load, temperatures, boost, memory use, and CPU power and current limits |
| CPU tuning | All-core and per-core Curve Optimizer, six PBO controls, and a separate integrated Radeon curve |
| DDR5 | Active channel timings, readable SPD profiles, memory clock, primary and secondary timings, turnaround timings, Nitro and power down |
| Profiles | Save staged settings, import ZenSMU TOML and compare a profile with live values before applying |
| Recording | Capture CSV, JSONL or Phoronix XML. Compare mean and peak readings across two recordings. |
| Stability | Native CPU, RAM and combined tests, plus ZenSMU core cycling and DRAM verification |

| [CPU tuning](docs/screenshots/cpu.png) | [RAM tuning](docs/screenshots/ram.png) |
| --- | --- |
| [![PBO limits and eight per-core offsets](docs/screenshots/cpu.png)](docs/screenshots/cpu.png) | [![DDR5 memory clock and timings](docs/screenshots/ram.png)](docs/screenshots/ram.png) |

## Installation

Download the `.deb` and `SHA256SUMS` from [release 3.1.2.5621-5](https://github.com/mhd25112/ryzen-master-linux/releases/tag/v3.1.2.5621-5) into the same folder. Run these commands there. The package manager resolves Qt and Python dependencies.

```sh
sha256sum --check --ignore-missing SHA256SUMS
sudo apt install ./ryzen-master-linux_3.1.2.5621-5_amd64.deb
```

Open **AMD Ryzen Master** from the desktop menu or run `ryzen-master` as your regular user. Upgrading from the previous package keeps saved profiles and recordings. The new native stress worker uses different calculations from AMD’s earlier engine.

The dashboard and built-in stress tests can run without a firmware driver. For firmware readings, tuning and the ZenSMU pages, install [ZenSMU 0.13.9 and its driver](BUILD.md#firmware-support). See [the build guide](BUILD.md) for an alternative installation from source.

## Hardware and limits

Tested on **Pop!_OS 26.04 x86-64** with a Ryzen 7 9800X3D and an MSI MPG B650I EDGE WIFI. Firmware controls are gated to the eight-core, single-CCD 9800X3D. Other processors and boards are unverified.

- CPU and RAM reads and dry runs passed on the test system, including 30 RAM parameters. **Live firmware writes and rollback have not been hardware-tested.**
- Voltage, FCLK and UCLK are read-only. This build does not switch EXPO. The test system rejected Curve Shaper with `UNKNOWN_CMD`.
- The desktop runs as a regular user. Firmware changes require review and system authorization. Profiles never apply at startup.

> [!WARNING]
> Tuning can corrupt data, damage hardware or prevent boot. A successful preview does not establish stability. RAM changes can persist in firmware, and CPU rollback cannot undo them. Save important work and know how to recover your board before applying changes. Read [AMD’s warning](https://docs.amd.com/r/en-US/68886-ryzen-master-user-guide/Warning).

## First run

Check the sensors with `ryzen-master --check`. With the ZenSMU driver loaded, these commands read the current configuration and preview supported operations without applying them.

```sh
zensmu driver status
ryzen-master --check-smu
ryzen-master --check-ram
```

To explore a change, select **Tuning → CPU → Use current** or **Tuning → RAM**. Edit a field, open the review dialog, then cancel to keep the draft without writing it. See the [user guide](app/README.md) for individual controls and storage locations.

![Live package power chart, clock and voltage readings, and recording controls](docs/screenshots/telemetry.png)

## Development

Run `make deb` to build a Debian package with the [documented dependencies](BUILD.md#build-from-source). The build needs only the checkout and distribution tools. `make verify` checks the package contents against the source and confirms both executables are ELF files.

The [native host](native.c) embeds CPython 3.14 and loads the [Qt Quick pages](qml/) with system Qt. The [stress worker](stress.c) runs independently of ZenSMU. The [Linux adapters](app/) handle monitoring, firmware requests and readback.

Run `make test` for the offline suite and `make ui` for a virtual desktop test with simulated sensors. Keep personal profiles, raw diagnostics and recordings out of pull requests. See [component notices](licenses/COMPONENTS.md).
