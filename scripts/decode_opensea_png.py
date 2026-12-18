#!/usr/bin/env python3
"""Decode opensea-images-b64/<num>.png.b64 -> opensea-images/<num>.png.
Idempotent: skips files already decoded with matching size."""
import base64, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = root / "opensea-images-b64"
out = root / "opensea-images"
out.mkdir(exist_ok=True)
files = sorted(src.glob("*.png.b64"), key=lambda p: int(p.name.split(".")[0]))
done = 0
for f in files:
    num = f.name.split(".")[0]
    data = base64.b64decode(f.read_bytes())
    dest = out / f"{num}.png"
    if not dest.exists() or dest.stat().st_size != len(data):
        dest.write_bytes(data)
    done += 1
print(f"decoded {done} PNGs to {out}")
if done != 2222:
    print(f"WARNING: expected 2222, got {done}", file=sys.stderr)
