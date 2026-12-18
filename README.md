# Ryzen Master for Linux

[![Offline tests](https://github.com/mhd25112/ryzen-master-linux/actions/workflows/tests.yml/badge.svg)](https://github.com/mhd25112/ryzen-master-linux/actions/workflows/tests.yml) [![Source releases](https://img.shields.io/github/v/release/mhd25112/ryzen-master-linux?label=source&color=e25b24)](https://github.com/mhd25112/ryzen-master-linux/releases)

Monitor a Ryzen 7 9800X3D, inspect both DDR5 channels, and review changes to Curve Optimizer, Precision Boost Overdrive and memory timings from a native Qt desktop app.

This independent port builds on the Qt Quick interface in **AMD Ryzen Master 3.1.2.5621**. The build extracts that interface from your copy of AMD’s installer. A Linux host supplies the sensor data and connects the controls to [ZenSMU](https://github.com/brauliobo/zensmu/tree/v0.13.9). AMD does not maintain this project.

[Build and install](#build-and-install) · [Screenshots](docs/screenshots.md) · [Controls and recovery](app/README.md) · [Test results](docs/verification.md)

![ZenSMU live telemetry showing package power, current, temperature, clocks, voltages and the recording controls](docs/screenshots/telemetry.png)

## What works

| Area | Features |
| --- | --- |
| Dashboard | Per-core frequency and load, temperatures, boost, memory use, and CPU power and current limits |
| CPU tuning | All-core and per-core Curve Optimizer, six PBO controls, and a separate integrated Radeon curve |
| DDR5 | Active channel timings, readable SPD profiles, memory clock, primary and secondary timings, turnaround timings, Nitro and power down |
| Profiles | Save staged settings, import ZenSMU TOML and compare a profile with live values before applying |
| Recording | Capture CSV, JSONL or Phoronix XML. Compare mean and peak readings across two recordings. |
| Stability | Native core cycling and DRAM verification, plus the original AMD stress engine through Wine or Proton |

| [CPU tuning](docs/screenshots/cpu.png) | [RAM tuning](docs/screenshots/ram.png) |
| --- | --- |
| [![PBO limits and eight per-core offsets](docs/screenshots/cpu.png)](docs/screenshots/cpu.png) | [![DDR5 memory clock and timings](docs/screenshots/ram.png)](docs/screenshots/ram.png) |

## Hardware and limits

Tested on **Pop!_OS 26.04 x86-64** with a Ryzen 7 9800X3D and an MSI MPG B650I EDGE WIFI. Firmware controls are gated to the eight-core, single-CCD 9800X3D. Other processors and boards are unverified.

- CPU and RAM reads and dry runs passed on the test system, including 30 RAM parameters. **Live firmware writes and rollback have not been hardware-tested.**
- Voltage, FCLK and UCLK are read-only. This build does not switch EXPO. The test system rejected Curve Shaper with `UNKNOWN_CMD`.
- The desktop runs as a regular user. Firmware changes require review and system authorization. Profiles never apply at startup.

> [!WARNING]
> Tuning can corrupt data, damage hardware or prevent boot. A successful preview does not establish stability. RAM changes can persist in firmware, and CPU rollback cannot undo them. Save important work and know how to recover your board before applying changes. Read [AMD’s warning](https://docs.amd.com/r/en-US/68886-ryzen-master-user-guide/Warning).

## Build and install

The [source release](https://github.com/mhd25112/ryzen-master-linux/releases/latest) includes the Linux code and interface adaptations. You supply [AMD’s installer](https://www.amd.com/en/products/software/ryzen-master.html). Use **`amd_ryzen_master_3.1.2.5621.exe`** and check the [published hash](https://www.amd.com/en/resources/support-articles/release-notes/RN-RYZEN-MASTER-3-1-2.html). Other builds are rejected.

On the tested distribution, place the installer in `~/Downloads`, then run the following from a terminal. Only the two `apt` steps require administrator rights.

```sh
sudo apt install git make gcc dpkg-dev desktop-file-utils msitools python3-dev python3-venv \
  libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3
git clone https://github.com/mhd25112/ryzen-master-linux.git
cd ryzen-master-linux
make deb
sudo apt install ./dist/ryzen-master-linux_3.1.2.5621-4_amd64.deb
```

Open **AMD Ryzen Master** from the desktop menu. For firmware telemetry and tuning, install [ZenSMU 0.13.9 and its driver](https://github.com/brauliobo/zensmu/releases/tag/v0.13.9) separately. The [build guide](BUILD.md) covers the driver check, custom installer paths, optional stress engine and package verification.

### First run

Check the sensors with `ryzen-master --check`. With the ZenSMU driver loaded, these commands read the current configuration and preview supported operations without applying them.

```sh
zensmu driver status
ryzen-master --check-smu
ryzen-master --check-ram
```

To explore a change, select **Tuning → CPU → Use current** or **Tuning → RAM**. Edit a field, open the review dialog, then cancel to keep the draft without writing it. See the [user guide](app/README.md) for individual controls and storage locations.

## How the port works

1. [The extractor](extract.py) checks the installer’s SHA-256 and unpacks its MSI payloads without launching Windows Setup.
2. [The resource reader](resources.py) recovers 106 QML files and 120 PNGs from the matching AMD executable. [The adapter](adapt.py) connects the original pages to the Linux models and adds the ZenSMU views.
3. [The native host](native.c) embeds CPython 3.14 in an ELF executable. Qt, compiled application modules and the adapted resources are packaged locally. Wine is only used for AMD’s optional stress workload.

Run `make test` for the offline suite without AMD software, root access, a display or Ryzen hardware. For changes to firmware handling, include a test for rejected or mismatched readback. Keep installers, locally built packages and hardware reports out of pull requests. See [component notices](licenses/COMPONENTS.md).
