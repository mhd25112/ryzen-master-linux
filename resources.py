"""Extract Qt's version 3 resource table from the exact AMD PE32+ application."""

import hashlib
import struct
import zlib
from pathlib import Path
from collections import Counter

UI_SHA = "c9d072f48c894a274499c3a021beb18e6040717b93b4d092300b4db7bd4a2b41"


def unpack(src, output):
    data = Path(src).read_bytes()
    if hashlib.sha256(data).hexdigest() != UI_SHA:
        raise ValueError("Application build mismatch")
    # qRegisterResourceData(3, tree, names, blobs), relative to the PE .rdata section.
    rd = 0x152A00 - 0x154000
    tree, names, blobs = [rd + rva for rva in (0x2276E0, 0x224F90, 0x18B420)]
    seen = set()

    def walk(i, parent):
        if i in seen or i >= 1024:
            raise ValueError("Invalid resource tree")
        seen.add(i)
        name, flags, info, start = struct.unpack_from(">IHII", data, tree + i * 22)
        if i:
            n = struct.unpack_from(">H", data, names + name)[0]
            pos = names + name + 6
            component = data[pos : pos + 2 * n].decode("utf-16-be")
            if "/" in component or component in ("", "..", "."):
                raise ValueError("Invalid resource name")
            parent = parent / component
        if flags & 2:
            parent.mkdir(parents=True, exist_ok=True)
            for j in range(start, start + info):
                walk(j, parent)
        else:
            n = struct.unpack_from(">I", data, blobs + start)[0]
            raw = data[blobs + start + 4 : blobs + start + 4 + n]
            if flags == 1:
                raw = zlib.decompress(raw[4:])
            elif flags:
                raise ValueError("Unknown compression")
            parent.write_bytes(raw)

    walk(0, Path(output))
    print(Counter(p.suffix for p in Path(output).rglob("*") if p.is_file()))


if __name__ == "__main__":
    import sys

    unpack(*sys.argv[1:])
