"""Audit the packaged native application and compare it to the checkout."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
APP = Path("usr/lib/ryzen-master")
BIN = Path("usr/bin/ryzen-master")
WORKER = APP / "rm-stress"
ID = "local.ryzenmaster.Linux"


def verify(deb):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        subprocess.run(["dpkg-deb", "-x", deb, folder], check=True)
        payload = {f.relative_to(root) for f in root.rglob("*") if f.is_file()}
        assert not any(f.is_symlink() for f in root.rglob("*"))
        native = {BIN, WORKER}
        manifest = APP / "provenance.json"
        record = json.loads((root / manifest).read_text())
        expected_version = subprocess.check_output(
            ["dpkg-deb", "-f", deb, "Version"], text=True
        ).strip()
        assert (
            expected_version == record["version"] == (root / APP / "version").read_text().strip()
        )
        sources = {
            APP / "README.md": SRC / "app/README.md",
            Path("usr/share/applications") / (ID + ".desktop"): SRC / (ID + ".desktop"),
            Path("usr/share/icons/hicolor/scalable/apps") / (ID + ".svg"): SRC
            / "qml/icons/app.svg",
        }
        for file in ("COMPONENTS.md", "ZenSMU-LICENSE"):
            sources[Path("usr/share/doc/ryzen-master-linux") / file] = SRC / "licenses" / file
        for path in (SRC / "qml").rglob("*"):
            if path.is_file() and path.suffix in {".qml", ".js", ".svg"}:
                sources[APP / path.relative_to(SRC)] = path
        assert APP / "qml/Main.qml" in sources
        expected = native | set(sources) | {manifest, APP / "version"}
        assert payload == expected, payload ^ expected
        assert set(record["sha256"]) == {str(f) for f in payload - {manifest}}
        for f in payload - {manifest}:
            data = (root / f).read_bytes()
            assert hashlib.sha256(data).hexdigest() == record["sha256"][str(f)], f
            assert not data.startswith(b"MZ"), f
            if f in native:
                assert data.startswith(b"\x7fELF") and (root / f).stat().st_mode & 0o111
                for marker in (b"Stress.exe", b"/usr/bin/wine", b"ryzen.rcc", b"msiextract"):
                    assert marker not in data, (f, marker)
            else:
                data.decode("utf-8")
                if f in sources:
                    assert data == sources[f].read_bytes(), f
        print(
            f"Verified {len(payload)} files, including two native ELF binaries. No Windows payloads."
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass one Debian package to verify.")
    verify(Path(sys.argv[1]).resolve())
