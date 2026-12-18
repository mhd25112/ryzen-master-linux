"""Build the installed ELF and a dpkg archive from the verified Linux port."""

import hashlib
import json
import marshal
from pathlib import Path
import shutil
import subprocess
import sys

SRC = Path(__file__).resolve().parent
NAME = "ryzen-master-linux"
VERSION = "3.1.2.5621-4"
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


def populate(root, base, staging):
    lib = root / "usr/lib/ryzen-master"
    binary = root / "usr/bin/ryzen-master"
    lib.mkdir(parents=True)
    binary.parent.mkdir(parents=True)
    freeze(binary, staging)
    shutil.copytree(
        base / "usr/lib/python",
        lib / "python",
        symlinks=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    donor = base / "usr/lib/ryzen-master"
    from importlib.util import spec_from_file_location, module_from_spec

    spec = spec_from_file_location("cst", SRC / "app/stress.py")
    st = module_from_spec(spec)
    spec.loader.exec_module(st)
    for name, h in st.EXPECTED.items():
        if hashlib.sha256((donor / "stress" / name).read_bytes()).hexdigest() != h:
            raise ValueError(name)
    shutil.copytree(donor / "stress", lib / "stress")
    shutil.copy2(SRC / "app/README.md", lib)
    shutil.copytree(base / "usr/share/doc/ryzen-master", root / "usr/share/doc" / NAME)

    sys.path.insert(0, str(base / "usr/lib/python"))
    original = staging / "amd"
    if not original.is_dir():
        raise ValueError("Missing original resource tree")
    expected = json.loads((donor / "provenance.json").read_text())
    for n, v in expected["resources"].items():
        if (
            v["amd_sha256"]
            and hashlib.sha256((original / n).read_bytes()).hexdigest() != v["amd_sha256"]
        ):
            raise ValueError(n)
    for name in ("ryzen.rcc", "sources.json"):
        shutil.copy2(donor / name, lib / name)
    expected["resources"] = json.loads((lib / "sources.json").read_text())
    for f in [lib / "ryzen.rcc", lib / "sources.json", binary]:
        expected["sha256"][f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    expected["local_version"] = VERSION
    (lib / "provenance.json").write_text(json.dumps(expected, indent=2) + "\n")
    dest = root / "usr/share/applications" / (ID + ".desktop")
    dest.parent.mkdir(parents=True)
    dest.write_text((SRC / (ID + ".desktop")).read_text())
    subprocess.run(["desktop-file-validate", str(dest)], check=True)
    icon = root / "usr/share/icons/hicolor/48x48/apps" / (ID + ".png")
    icon.parent.mkdir(parents=True)
    shutil.copy2(original / "Img/app-logo.png", icon)
    for path in root.rglob("*"):
        if path.is_symlink():
            continue
        path.chmod(0o755 if path.is_dir() or path.stat().st_mode & 0o111 else 0o644)
    return lib


def package(root, output):
    installed = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    control = root / "DEBIAN"
    control.mkdir()
    (control / "control").write_text(f"""Package: {NAME}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: Local build <local@localhost>
Installed-Size: {(installed + 1023) // 1024}
Depends: libc6, libpython3.14, libstdc++6, libgcc-s1, libgl1, libegl1, libdbus-1-3, libfontconfig1, libxkbcommon0, libwayland-client0, libxcb1, libxcb-cursor0, libx11-6, libxkbcommon-x11-0, libxcb-keysyms1, libxcb-icccm4, libxcb-image0, libxcb-render-util0, libxcb-xkb1, libxcb-randr0, pkexec, bubblewrap, util-linux
Suggests: zensmu (>= 0.13.9)
Description: Ryzen Master for Linux, local Qt port of AMD build 5621
 Live metrics, Curve Optimizer, PBO, ZenSMU diagnostics, profiles,
 telemetry recordings, native stress tests and the AMD stress engine.
 Requires a separately installed ZenSMU driver for firmware controls.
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
