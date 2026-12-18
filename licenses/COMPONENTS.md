# Components

The source repository includes the Linux host, adaptation code and screenshots of the running application. AMD Ryzen Master is AMD’s product. This independent project has no affiliation with AMD.

The build uses your copy of the AMD Ryzen Master 3.1.2.5621 installer. The generated package contains AMD interface resources and the AMD stress engine. It installs AMD’s notices, license and readme under `/usr/share/doc/ryzen-master-linux/`. Keep the generated package and extracted files local.

The Linux GUI loads the unmodified Qt libraries supplied with [PySide6-Essentials 6.11.1](https://pypi.org/project/PySide6-Essentials/6.11.1/) and [Shiboken6 6.11.1](https://pypi.org/project/shiboken6/6.11.1/). See the LGPL-3 and GPL-3 texts in the generated package and upstream [Qt sources](https://download.qt.io/archive/qt/6.11/6.11.1/) and [Qt for Python sources](https://download.qt.io/official_releases/QtForPython/pyside6/). The shared libraries are installed in /usr/lib/ryzen-master/python. They can be replaced with ABI-compatible Qt libraries in an extracted package.

Archive format references for the extractor include [ISx](https://github.com/lifenjoiner/ISx) and the [ras-commander extractor](https://github.com/gpt-cmdr/ras-commander/blob/main/containers/hecras-unsteady/extract_installer.py). Their license texts accompany this file.

The ZenSMU controls adapt [ZenSMU v0.13.9](https://github.com/brauliobo/zensmu/tree/v0.13.9) under the MIT license. See ZenSMU-LICENSE. The CLI and DKMS driver are supplied by the separate upstream zensmu package.
