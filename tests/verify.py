"""Verify the unpacked binary resources of a Linux build against both inspection trees."""

import hashlib, json, sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
trees = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(root / "usr/lib/ryzen-master/python"))
from PySide6.QtCore import QResource, QFile, QIODevice

app = root / "usr/lib/ryzen-master"
m = json.loads((app / "provenance.json").read_text())
sha = lambda data: hashlib.sha256(data).hexdigest()
for path in [
    root / "usr/bin/ryzen-master",
    app / "ryzen.rcc",
    app / "sources.json",
    *(app / "stress").glob("*"),
]:
    if sha(path.read_bytes()) != m["sha256"][path.name]:
        raise ValueError(path)
assert m["resources"] == json.loads((app / "sources.json").read_text())
assert QResource.registerResource(str(app / "ryzen.rcc"))
same = changed = added = 0
for name, record in m["resources"].items():
    src, linux = trees / "amd" / name, trees / "linux" / name
    if record["amd_sha256"] is None:
        assert not src.exists()
        added += 1
    else:
        assert sha(src.read_bytes()) == record["amd_sha256"], name
        if record["amd_sha256"] == record["linux_sha256"]:
            same += 1
        else:
            changed += 1
    f = QFile(":/" + name)
    assert f.open(QIODevice.ReadOnly)
    data = bytes(f.readAll())
    f.close()
    assert data == linux.read_bytes() and sha(data) == record["linux_sha256"], name
assert same + changed == 226 and added == 3
print(
    f"Verified {same + changed + added} Qt resources. {same} unchanged, {changed} modified, {added} new."
)
