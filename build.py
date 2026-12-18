"""Build the Linux desktop package and native stress worker."""

import argparse
import hashlib
import json
import marshal
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent
NAME = "ryzen-master-linux"
VERSION = "3.1.2.5621-5"
ID = "local.ryzenmaster.Linux"


def freeze(dest, temp):
    if sys.version_info[:2] != (3, 14):
        raise RuntimeError("Build with /usr/bin/python3 (3.14) on Pop!_OS 26.04")
    entries = []
    with (temp / "frozen.h").open("w") as out:
        for name in ("sensors", "stress", "tuning", "zen", "ram", "main"):
            data = (SRC / "app" / (name + ".py")).read_text()
            code = marshal.dumps(compile(data, "ryzen-master/" + name + ".py", "exec"))
            module = "ryzen_master_app" if name == "main" else name
            out.write(f"static const unsigned char frozen_{module}[] = {{\n")
            for i in range(0, len(code), 32):
                out.write(",".join(str(n) for n in code[i : i + 32]) + ",\n")
            out.write("};\n")
            entries.append(f'{{"{module}", frozen_{module}, sizeof(frozen_{module}), 0}},')
        out.write(
            "static const struct _frozen modules[] = {\n"
            + "\n".join(entries)
            + "\n{NULL,NULL,0,0}};\n"
        )
    flags = subprocess.check_output(
        ["/usr/bin/python3-config", "--embed", "--cflags", "--ldflags"], text=True
    ).split()
    subprocess.run(
        [
            "gcc",
            "-O2",
            "-fstack-protector-strong",
            "-D_FORTIFY_SOURCE=3",
            "-fPIE",
            "-pie",
            "-Wl,-z,relro,-z,now",
            "-s",
            "-I",
            str(temp),
            str(SRC / "native.c"),
            "-o",
            str(dest),
            *flags,
        ],
        check=True,
    )


def package(root, output):
    installed = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    control = root / "DEBIAN"
    control.mkdir()
    (control / "control").write_text(f"""Package: {NAME}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: mhd25112 <31133219+mhd25112@users.noreply.github.com>
Homepage: https://github.com/mhd25112/ryzen-master-linux
Installed-Size: {(installed + 1023) // 1024}
Depends: libc6 (>= 2.34), libpython3.14, python3-pyside6.qtquick, python3-pyside6.qtquickcontrols2, python3-pyside6.qtqml, python3-pyside6.qtgui, qml6-module-qtquick, qml6-module-qtquick-window, qml6-module-qtquick-layouts, qml6-module-qtquick-controls, qml6-module-qtquick-templates, qml6-module-qtquick-dialogs, qml6-module-qtqml-workerscript, qt6-svg-plugins, libqt6waylandclient6, pkexec
Suggests: zensmu (>= 0.13.9)
Description: Ryzen Master monitoring and tuning for Linux
 Live metrics, Curve Optimizer, PBO, DDR5 timings, profiles, recordings
 and native CPU and memory checks for Ryzen desktops.
 Requires ZenSMU and its kernel driver for firmware controls.
""")
    with (control / "md5sums").open("w") as out:
        for p in sorted((root / "usr").rglob("*")):
            if p.is_file() and not p.is_symlink():
                with p.open("rb") as f:
                    h = hashlib.file_digest(f, "md5").hexdigest()
                out.write(f"{h}  {p.relative_to(root)}\n")
    subprocess.run(
        [
            "dpkg-deb",
            "--root-owner-group",
            "-Zzstd",
            "-z7",
            "--threads-max=3",
            "--build",
            str(root),
            str(output),
        ],
        check=True,
    )


def copy_ui(folder):
    # Only include application sources, even in a checkout with local build artefacts.
    for pattern in ("*.qml", "*.js", "icons/*.svg"):
        for source in sorted((SRC / "qml").glob(pattern)):
            dest = folder / source.relative_to(SRC / "qml")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if source.is_symlink():
                raise ValueError(source)
            shutil.copyfile(source, dest)


def build(root, tmp):
    app = root / "usr/lib/ryzen-master"
    binary = root / "usr/bin/ryzen-master"
    app.mkdir(parents=True)
    binary.parent.mkdir(parents=True)
    freeze(binary, tmp)
    subprocess.run(
        [
            "gcc",
            "-std=c11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-fstack-protector-strong",
            "-D_FORTIFY_SOURCE=3",
            "-fPIE",
            "-pie",
            "-Wl,-z,relro,-z,now",
            "-pthread",
            "-s",
            str(SRC / "stress.c"),
            "-o",
            str(app / "rm-stress"),
        ],
        check=True,
    )
    subprocess.run([app / "rm-stress", "--self-test"], check=True)
    copy_ui(app / "qml")
    shutil.copyfile(SRC / "app/README.md", app / "README.md")
    (app / "version").write_text(VERSION + "\n")
    docs = root / "usr/share/doc" / NAME
    docs.mkdir(parents=True)
    for file in ("COMPONENTS.md", "ZenSMU-LICENSE"):
        shutil.copyfile(SRC / "licenses" / file, docs / file)
    entry = root / "usr/share/applications" / (ID + ".desktop")
    entry.parent.mkdir(parents=True)
    shutil.copyfile(SRC / entry.name, entry)
    subprocess.run(["desktop-file-validate", entry], check=True)
    icon = root / "usr/share/icons/hicolor/scalable/apps" / (ID + ".svg")
    icon.parent.mkdir(parents=True)
    shutil.copyfile(app / "qml/icons/app.svg", icon)
    hashes = {}
    for path in sorted((root / "usr").rglob("*")):
        if path.is_file():
            hashes[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    (app / "provenance.json").write_text(
        json.dumps({"version": VERSION, "sha256": hashes}, indent=2) + "\n"
    )
    for path in root.rglob("*"):
        path.chmod(0o755 if path.is_dir() or path in (binary, app / "rm-stress") else 0o644)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=SRC / "dist")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{NAME}_{VERSION}_amd64.deb"
    with tempfile.TemporaryDirectory(dir=args.out) as folder:
        tmp = Path(folder)
        root = tmp / "root"
        build(root, tmp)
        package(root, tmp / target.name)
        (tmp / target.name).replace(target)
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target)


if __name__ == "__main__":
    main()
