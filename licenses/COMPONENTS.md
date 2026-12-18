# Components

This independent project targets AMD Ryzen processors. AMD Ryzen Master is AMD’s product. AMD has no affiliation with this project.

The Linux interface follows the workflows of the earlier port of AMD Ryzen Master 3.1.2.5621. The current source tree contains its own QML components, SVG icons and CPU and memory worker. No AMD installer, extracted QML, images, stress engine, Windows libraries or Windows drivers are included or required.

The [ZenSMU](https://github.com/brauliobo/zensmu/tree/v0.13.9) integration adapts the upstream views under the MIT license. See `ZenSMU-LICENSE` in this directory. The separate upstream ZenSMU package supplies the CLI and the kernel driver.

The desktop dynamically loads [Qt for Python](https://doc.qt.io/qtforpython-6/), Qt Quick and CPython from the distribution. Its package manager supplies those libraries and their respective notices. On Pop!_OS, see `/usr/share/doc/` for the installed component licenses.
