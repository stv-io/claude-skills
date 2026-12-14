#!/usr/bin/env python3
"""Search the shape names the installed draw.io knows (mxgraph.aws4.*, mxgraph.gcp2.*, mxgraph.kubernetes.*, ...).

    find_shape.py nat                 # every shape whose name contains "nat"
    find_shape.py --lib aws4 load     # only mxgraph.aws4.*
    find_shape.py --libs              # libraries and how many shapes each has

Names come straight from the draw.io desktop app bundle (app.asar), so they match the version you
render with. Cached in ~/.cache/drawio-shapes-<size>.txt. Standard library only.
"""
import argparse
import base64
import json
import os
import pathlib
import re
import struct
import sys
import zlib

ASAR = pathlib.Path(os.environ.get("DRAWIO_ASAR", "/Applications/draw.io.app/Contents/Resources/app.asar"))
FILES = ("drawio/src/main/webapp/js/app.min.js", "drawio/src/main/webapp/js/stencils.min.js")


def asar_read(path, wanted):
    """Read files out of an Electron asar archive (Chromium pickle header + concatenated files)."""
    with open(path, "rb") as f:
        _, header_size = struct.unpack("<II", f.read(8))
        _, json_len = struct.unpack("<II", f.read(8))
        header = json.loads(f.read(json_len))
        base = 8 + header_size
        out = {}
        for w in wanted:
            node = header
            for part in w.split("/"):
                node = node["files"][part]
            f.seek(base + int(node["offset"]))
            out[w] = f.read(node["size"]).decode("utf-8", "replace")
        return out


def shapes():
    if not ASAR.exists():
        sys.exit(f"draw.io not found at {ASAR} (brew install --cask drawio, or set DRAWIO_ASAR)")
    cache = pathlib.Path.home() / ".cache" / f"drawio-shapes-{ASAR.stat().st_size}.txt"
    if cache.exists():
        return cache.read_text().split()
    names = set()
    files = asar_read(ASAR, FILES)
    for text in files.values():
        names.update(re.findall(r"mxgraph\.[a-z0-9_]+\.[A-Za-z0-9_]+", text))
    # stencils.min.js: f['aws4.xml'] = '<base64 raw-deflate>' in draw.io's own binary stencil format. Its
    # string table holds each <shapes name="mxgraph.x"> and every shape as "<name>\0<strokewidth>\0<aspect>".
    # Style name = library + "." + shape name with spaces as underscores (draw.io lower-cases on lookup).
    for _, blob in re.findall(r"f\['([^']+\.xml)'\] = '([^']+)'", files[FILES[1]]):
        raw = zlib.decompress(base64.b64decode(blob), -15)
        lib = re.search(rb"\x00(mxgraph\.[A-Za-z0-9_.]+)\x00", raw)
        if not lib:
            continue
        lib = lib.group(1).decode().lower()
        for shape in re.findall(rb"\x00([^\x00]{1,80})\x00(?:inherit|[0-9.]+)\x00(?:fixed|variable)\x00", raw):
            names.add(f"{lib}.{shape.decode('utf-8', 'replace').lower().replace(' ', '_')}")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text("\n".join(sorted(names)))
    return sorted(names)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("query", nargs="*")
    ap.add_argument("--lib", help="library, e.g. aws4, gcp2, gcp3, kubernetes, azure2")
    ap.add_argument("--libs", action="store_true")
    a = ap.parse_args()
    names = shapes()
    if a.libs:
        libs = {}
        for n in names:
            libs[n.split(".")[1]] = libs.get(n.split(".")[1], 0) + 1
        for k, v in sorted(libs.items(), key=lambda kv: -kv[1]):
            print(f"{v:6} {k}")
        return
    if a.lib:
        names = [n for n in names if n.split(".")[1] == a.lib]
    for q in a.query:
        names = [n for n in names if q.lower() in n.lower()]
    print("\n".join(names))


if __name__ == "__main__":
    main()
