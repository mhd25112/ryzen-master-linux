"""Unpack AMD's verified Ryzen Master 3.1.2.5621 without starting the installer.
ISSetupStream v4 format documented by YX Hao in https://github.com/lifenjoiner/ISx
"""

import hashlib
from pathlib import Path
import struct
import subprocess
import sys
import zlib

AMD_SHA = "d77e40677c81e4492a60d05b945b4c87bbca4d268fc7d89a8c040c2b139fed4a"


def extract(exe, dest):
    buf = Path(exe).read_bytes()
    if hashlib.sha256(buf).hexdigest() != AMD_SHA:
        raise ValueError("Expected AMD Ryzen Master 3.1.2.5621 with the AMD release hash")
    base = buf.rindex(b"ISSetupStream\0")
    count, revision = struct.unpack_from("<HI", buf, base + 14)
    if revision != 4:
        raise ValueError("Unexpected archive revision")
    pos = base + 46
    dest.mkdir(parents=True, exist_ok=True)
    for _ in range(count):
        namesz, flags, size, packed = struct.unpack_from("<II2xI8xH", buf, pos)
        pos += 48
        name = buf[pos : pos + namesz].decode("utf-16-le")
        pos += namesz
        print(f"{name} @ {pos} ({size:,} packed bytes)")
        if name in ("AMD Ryzen Master.msi", "Setup.ini", "setup.ini"):
            if (flags, packed) != (6, 1):
                raise ValueError("Unexpected member format")
            mask = bytes(b ^ b"\x13\x35\x86\x07"[i % 4] ^ 255 for i, b in enumerate(name.encode()))
            pattern = (mask * 1024)[:1024] * 64
            swap = bytes((i % 16) * 16 + i // 16 for i in range(256))
            stream = zlib.decompressobj()
            with (dest / name).open("wb") as f:
                for p in range(pos, pos + size, len(pattern)):
                    chunk = buf[p : min(pos + size, p + len(pattern))].translate(swap)
                    k = int.from_bytes(pattern[: len(chunk)], "little")
                    raw = int.from_bytes(chunk, "little") ^ k
                    f.write(stream.decompress(raw.to_bytes(len(chunk), "little")))
                f.write(stream.flush())
                if not stream.eof or stream.unused_data:
                    raise ValueError("Invalid compressed data")
        pos += size
    msi = dest / "AMD Ryzen Master.msi"
    print(f"MSI SHA-256 {hashlib.sha256(msi.read_bytes()).hexdigest()}", flush=True)
    subprocess.run(
        ["msiextract", "-C", str(dest / "files"), str(msi)], check=True, stdout=subprocess.DEVNULL
    )


if __name__ == "__main__":
    extract(sys.argv[1], Path(sys.argv[2]))
