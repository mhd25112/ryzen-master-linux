# Build and verify Ryzen Master

The target is Pop!_OS 26.04 on x86-64 with CPython 3.14. The entire application builds locally from the files in this repository. [Prebuilt packages](https://github.com/mhd25112/ryzen-master-linux/releases) are available.

## Build from source

```sh
sudo apt install git make gcc dpkg-dev desktop-file-utils python3-dev
git clone https://github.com/mhd25112/ryzen-master-linux.git
cd ryzen-master-linux
make verify
sudo apt install ./dist/ryzen-master-linux_3.1.2.5621-5_amd64.deb
ryzen-master --check
```

For a source archive, extract it and open the project directory in place of the clone step. The build runs as your regular user. `make deb` only builds the package. `make verify` also unpacks it, checks the file list and SHA-256 hashes, compares the interface sources and assets with the checkout and verifies that both executables are Linux ELF binaries. The build needs no downloads once the build tools are installed.

The `.deb` depends on the distribution’s Python, PySide6 and Qt Quick packages. Install with `apt` so it can resolve those dependencies. The desktop entry runs `/usr/bin/ryzen-master` directly. [native.c](native.c) embeds CPython using an isolated interpreter and [build.py](build.py) compiles the application modules into the executable. QML, icons and the native worker install to `/usr/lib/ryzen-master/`.

### Upgrading

Install the updated package over the previous one. The package manager removes the legacy resource bundle, bundled Qt runtime and AMD stress payload. The user profile directory remains `~/.local/state/ryzen-master-5621/` unless `XDG_STATE_HOME` overrides it. The installation does not modify your firmware settings or delete your original installer.

## Firmware support

The app looks for `/usr/bin/zensmu`. Download `zensmu_0.13.9_amd64.deb` and `SHA256SUMS.txt` from the [upstream 0.13.9 release](https://github.com/brauliobo/zensmu/releases/tag/v0.13.9) into the same directory. Verify the package against that release before installing it. The DKMS module requires headers for the running kernel.

```sh
sha256sum --check --ignore-missing SHA256SUMS.txt
sudo apt install dkms "linux-headers-$(uname -r)" ./zensmu_0.13.9_amd64.deb
zensmu driver status
```

Check for a loaded `ryzen_smu` module and a DKMS registration for the current kernel. If the module is missing, review the driver status and the [upstream instructions](https://github.com/brauliobo/zensmu/tree/v0.13.9). The upstream command `sudo zensmu driver install` builds and registers the module. For systems enforcing module signatures, follow your distribution’s signing and enrollment process. Check driver status after kernel updates.

Once the driver is loaded, run the following as your regular user. Both commands read live settings and use dry runs. See [verification results](docs/verification.md) and [controls and recovery](app/README.md) before trying any changes.

```sh
ryzen-master --check-smu
ryzen-master --check-ram
```

The optional power profile control uses System76 Power. The dashboard, native CPU and memory checks and offline profile editor work independently of ZenSMU.

## Testing

After installing the package, use `make test` for the offline tests. The UI tests use a fixed virtual display, temporary user state and a separate Qt Test dependency.

```sh
sudo apt install python3-pyside6.qttest xvfb xauth
make test
make ui
dpkg -V ryzen-master-linux
```

The offline UI test provides fixed sensor data. It checks the warning and stress dialogs, editing and reloading a profile, tab changes, telemetry loss and thermal cutoffs. The GitHub workflow also builds and installs the package and runs the desktop diagnostic in a fresh Ubuntu 26.04 container.

For the read-only integration test, use the tested 9800X3D configuration with ZenSMU and both DDR5 channels available. It expects the specific set of 30 verified AOD parameters. The test records samples, imports temporary profiles, reviews and cancels CPU and RAM changes, and substitutes fixture data for the workload process.

```sh
QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1 \
  xvfb-run -a -s '-screen 0 1680x1050x24' /usr/bin/python3 tests/zen_ui.py /
```

## Source map

| Source | Role |
| --- | --- |
| [Main.qml](qml/Main.qml) and [Dashboard.qml](qml/Dashboard.qml) | Desktop window, navigation, live gauges, core filters and per-core load |
| [CpuPage.qml](qml/CpuPage.qml), [RamPage.qml](qml/RamPage.qml) and [NumberField.qml](qml/NumberField.qml) | Profile controls, typed edits, firmware steps and review dialogs |
| [main.py](app/main.py) and [sensors.py](app/sensors.py) | Linux sensor readings, Qt properties and slots, review and test lifecycle |
| [tuning.py](app/tuning.py) | Processor and topology checks, Curve Optimizer and PBO previews and readback |
| [ram.py](app/ram.py) | Match [AOD memory parameters](https://github.com/brauliobo/zensmu/blob/v0.13.9/crates/zensmu-core/src/ops/memory/aod.rs) to live DDR5 channel readings |
| [ZenPage.qml](qml/ZenPage.qml) and [zen.py](app/zen.py) | Adapt [ZenSMU views](https://github.com/brauliobo/zensmu/tree/v0.13.9/crates/zensmu-gui/src/views), record samples, compare runs, and handle diagnostics |
| [stress.c](stress.c) and [stress.py](app/stress.py) | Bounded native workload, CPU affinity, memory pattern verification, argument and result checks |

See [component notices](licenses/COMPONENTS.md) for software dependencies and attribution.
