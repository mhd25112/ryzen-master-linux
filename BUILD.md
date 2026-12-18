# Build and verify the Debian package

The tested target is Pop!_OS 26.04 on x86-64 with the distribution’s CPython 3.14, matching development headers and a working desktop. Allow at least 2 GB of free space. Run the build as your regular user.

## Dependencies

```sh
sudo apt install git make gcc dpkg-dev desktop-file-utils msitools python3-dev python3-venv \
  libegl1 libgl1 libxkbcommon0 libfontconfig1 libdbus-1-3
/usr/bin/python3 --version
git clone https://github.com/mhd25112/ryzen-master-linux.git
cd ryzen-master-linux
```

If you downloaded the source archive, extract it and open its directory in place of the last two commands. The application embeds CPython and links against `libpython3.14`. Check the system Python version before building. The Makefile creates `.venv` and installs the two Linux wheels pinned in [requirements-build.txt](requirements-build.txt). An internet connection is needed the first time unless the wheels are already available locally.

To run the unit tests without Ryzen hardware, a display, a driver or AMD software, use `make test`. A separate CPython 3.14 installation can run this target with `make test PYTHON=/path/to/python3.14`.

## Package

Obtain [AMD Ryzen Master 3.1.2.5621](https://www.amd.com/en/products/software/ryzen-master.html) from AMD. The extractor accepts only the installer matching the [release notes](https://www.amd.com/en/resources/support-articles/release-notes/RN-RYZEN-MASTER-3-1-2.html).

| Input | SHA-256 |
| --- | --- |
| `amd_ryzen_master_3.1.2.5621.exe` | `d77e40677c81e4492a60d05b945b4c87bbca4d268fc7d89a8c040c2b139fed4a` |

```sh
make deb
sudo apt install ./dist/ryzen-master-linux_3.1.2.5621-4_amd64.deb
ryzen-master --check
```

The default installer location is `~/Downloads/amd_ryzen_master_3.1.2.5621.exe`. For another path, use `make deb INSTALLER="/path/to/amd_ryzen_master_3.1.2.5621.exe"`. The build runs the unit tests, checks the installer, extracts its resources without running Windows Setup and produces a local `.deb` in `dist/`. Keep the installer, generated package and extracted assets local. See [component notices](licenses/COMPONENTS.md).

The desktop entry opens `/usr/bin/ryzen-master` directly. The ELF loads the application modules, its Qt libraries and the adapted resources without using the build directory. The app runs as a regular user and requests authorization for reviewed changes through Polkit.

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

The optional power profile control uses System76 Power. AMD’s original stress workload uses Steam Proton Experimental or Wine inside Bubblewrap. The Qt desktop and ZenSMU tools run natively.

## Inspect the port

The build checks the two MSI packages, the embedded Ryzen Master executable and six stress files. [resources.py](resources.py) recovers 106 Qt Quick files and 120 PNG images from the exact PE build. [adapt.py](adapt.py) and [patches](patches/) connect AMD’s pages to the Linux host. Some Windows-only pages remain inactive in the resource tree.

Use fresh directories for `--keep` and `--inspect`. The verification script checks every resource inside the compiled Qt bundle against both the original and adapted trees.

```sh
make test
.venv/bin/python -B build.py "$HOME/Downloads/amd_ryzen_master_3.1.2.5621.exe" \
  --out dist --work build --keep unpacked --inspect inspection
/usr/bin/python3 -B tests/verify.py unpacked inspection
./unpacked/usr/bin/ryzen-master --check
```

To review the changes to a page, run the command below. A status of 1 means that `diff` found differences.

```sh
diff -u --strip-trailing-cr inspection/amd/Qml/CPU/CPUTuningPage.qml inspection/linux/Qml/CPU/CPUTuningPage.qml
```

The package records input and output hashes in `/usr/lib/ryzen-master/provenance.json`. Timestamps in Qt archives and package metadata can vary between builds.

## UI tests

These checks use temporary user state and a fixed virtual display. They need a working desktop stack, Linux sensors and the eight-core test configuration. The first test simulates the firmware connection. The second requires the live ZenSMU driver and compatible hardware. It reads sensors, records samples, imports and exports temporary files and cancels the iGPU and RAM reviews. Both tests block real tuning changes and substitute test data for workload results.

```sh
sudo apt install xvfb xauth
export QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software QT_SCALE_FACTOR=1
xvfb-run -a -s '-screen 0 1680x1050x24' /usr/bin/python3 -B tests/ui.py unpacked
xvfb-run -a -s '-screen 0 1680x1050x24' /usr/bin/python3 -B tests/zen_ui.py unpacked
```

## Source map

| Source | Role |
| --- | --- |
| [native.c](native.c) and [native_build.py](native_build.py) | Initialize the embedded interpreter, compile the ELF and package the application and its desktop entry |
| [main.py](app/main.py), [sensors.py](app/sensors.py) and [stress.py](app/stress.py) | Supply Qt properties and slots, Linux sensor readings and AMD stress process handling |
| [tuning.py](app/tuning.py) | Check processor identity and core mapping, validate requests, preview changes and compare firmware readback |
| [ZenPage.qml](patches/ZenPage.qml) and [zen.py](app/zen.py) | Adapt the [ZenSMU views](https://github.com/brauliobo/zensmu/tree/v0.13.9/crates/zensmu-gui/src/views), handle local files and compare recordings |
| [ram.py](app/ram.py) | Match [AOD memory parameters](https://github.com/brauliobo/zensmu/blob/v0.13.9/crates/zensmu-core/src/ops/memory/aod.rs) to live readings from each DDR5 channel and feed AMD’s memory editor |

ZenSMU supplies the firmware interface, native stress algorithms and recording formats through its separate CLI. See the [upstream license](licenses/ZenSMU-LICENSE).
