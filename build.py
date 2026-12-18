#!/usr/bin/env python3
"""Build a local Ryzen Master Linux Debian package directly from AMD's verified installer."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import PySide6
import shiboken6
import extract
import resources
import adapt
import native_build as native

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "app"))
import stress

MSI = "e2f357000f32e68a24c737f4ae3e6e53a2b5589d6715560eb35e9c7b7c1533ae"
NESTED = "8ca6e8977bfc7b80fa399649e7383fe5433a969f741e6a097754412bce3699a3"


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch in {path.name}")


def create_appdir(installer, tmp):
    if PySide6.__version__ != "6.11.1" or shiboken6.__version__ != "6.11.1":
        raise ValueError("Use PySide6-Essentials and shiboken6 version 6.11.1")
    payload = tmp / "payload"
    print("Checking and extracting the installer", flush=True)
    extract.extract(installer, payload)
    name = "AMD Ryzen Master.msi"
    verify(payload / name, MSI)
    inner = payload / "files/Packages" / name
    verify(inner, NESTED)
    subprocess.run(
        ["msiextract", "-C", str(payload / "program"), str(inner)],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    windows = payload / "program/Program Files 64/AMD/RyzenMaster/bin"
    original = tmp / "amd"
    resources.unpack(windows / "AMD Ryzen Master.exe", original)
    if (len(list(original.rglob("*.qml"))), len(list(original.rglob("*.png")))) != (106, 120):
        raise RuntimeError("Incomplete Qt resource tree")
    root = tmp / "AppDir"
    pkg = root / "usr/lib/ryzen-master"
    adapt.adapt(original, tmp / "stage", pkg)
    shutil.copy2(HERE / "app/README.md", pkg)
    (pkg / "stress").mkdir()
    for filename, h in stress.EXPECTED.items():
        verify(windows / filename, h)
        shutil.copy2(windows / filename, pkg / "stress")
    record = {
        "sha256": {
            "amd_ryzen_master_3.1.2.5621.exe": extract.AMD_SHA,
            name: MSI,
            "Packages/" + name: NESTED,
            "AMD Ryzen Master.exe": resources.UI_SHA,
            **stress.EXPECTED,
            "ryzen.rcc": digest(pkg / "ryzen.rcc"),
            "sources.json": digest(pkg / "sources.json"),
        },
        "original_files": {"Qml": 106, "Img": 120},
        "zensmu": {
            "source": "https://github.com/brauliobo/zensmu/tree/v0.13.9",
            "runtime": "/usr/bin/zensmu",
            "integration": "Linux Qt adaptation. Uses the separate ZenSMU CLI for hardware access, tests and recording.",
        },
        "resources": json.loads((pkg / "sources.json").read_text()),
    }
    (pkg / "provenance.json").write_text(json.dumps(record, indent=2) + "\n")
    docs = root / "usr/share/doc/ryzen-master"
    shutil.copytree(HERE / "licenses", docs)
    for f in ["License.docx", "NOTICE.txt", "Readme.rtf"]:
        shutil.copy2(windows.parent / f, docs)
    shutil.copy2(windows / "NOTICE.txt", docs / "bin-NOTICE.txt")
    for lic in ["GPL-3", "LGPL-3"]:
        shutil.copy2(Path("/usr/share/common-licenses") / lic, docs)
    for m in [PySide6, shiboken6]:
        src = Path(m.__file__).resolve().parent
        shutil.copytree(
            src,
            root / "usr/lib/python" / src.name,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        dist = "shiboken6" if m is shiboken6 else "pyside6_essentials"
        for d in src.parent.glob(dist + "-6.11.1.dist-info"):
            shutil.copytree(d, root / "usr/lib/python" / d.name)
    return root


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("installer", type=Path)
    ap.add_argument("--out", type=Path, default=Path("dist"))
    ap.add_argument("--work", type=Path, default=Path("build"))
    ap.add_argument("--inspect", type=Path, help="New directory to hold both resource trees")
    ap.add_argument("--keep", type=Path, help="New directory to hold the extracted Debian package")
    args = ap.parse_args()
    for path in [args.keep, args.inspect]:
        if path and path.exists():
            raise FileExistsError(path)
    args.out.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.work.resolve()) as d:
        tmp = Path(d)
        base = create_appdir(args.installer.resolve(), tmp)
        root = tmp / "package"
        native.populate(root, base, tmp)
        name = f"{native.NAME}_{native.VERSION}_amd64.deb"
        native.package(root, tmp / name)
        shutil.move(tmp / name, args.out / name)
        if args.inspect:
            shutil.copytree(tmp / "amd", args.inspect / "amd")
            shutil.copytree(tmp / "stage", args.inspect / "linux")
        if args.keep:
            shutil.move(root, args.keep)
        print(digest(args.out / name), args.out / name)


if __name__ == "__main__":
    main()
