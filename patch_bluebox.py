#!/usr/bin/env python3
"""Lower USB audio latency on the 1010music bluebox desktop, firmware 1.5.2 (shows 1.5.3u once patched).

Unofficial; not made, endorsed or supported by 1010music. Keep your original BLUEBOX.BIN.

    python3 patch_bluebox.py BLUEBOX.BIN --check
    python3 patch_bluebox.py BLUEBOX.BIN --output patched/BLUEBOX.BIN
    python3 patch_bluebox.py patched/BLUEBOX.BIN --restore --output original/BLUEBOX.BIN

Only the official desktop 1.5.2 file is patched, and only this patch's output is restored; restoring
gives the official file back byte for byte. What changes, and why: patches.json and docs/.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_manifest(path=os.path.join(HERE, "patches.json")):
    with open(path) as f:
        return json.load(f)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def apply(data, manifest, restore=False):
    """The file with every patch made (or undone); ValueError if a site isn't as expected."""
    base = int(manifest["base"], 16)
    out = bytearray(data)
    for p in manifest["patches"]:
        old, new = bytes.fromhex(p["old"]), bytes.fromhex(p["new"])
        src, dst = (new, old) if restore else (old, new)
        o = int(p["address"], 16) - base
        if o < 0 or o + len(src) > len(out) or out[o:o + len(src)] != src:
            raise ValueError("unexpected bytes at %s" % p["address"])
        out[o:o + len(dst)] = dst
    return bytes(out)


def identify(data, manifest):
    """'stock', 'patched' or None. Patched: every site patched and, undone, exactly the official file."""
    if len(data) != manifest["size"]:
        return None
    if sha256(data) == manifest["stock_sha256"]:
        return "stock"
    try:
        if sha256(apply(data, manifest, restore=True)) == manifest["stock_sha256"]:
            return "patched"
    except ValueError:
        pass
    return None


def convert(data, manifest, restore):
    """Patch or restore, then check the result both ways; ValueError if anything doesn't hold."""
    kind = identify(data, manifest)
    if kind is None:
        raise ValueError("not the official %s BLUEBOX.BIN, nor this patch's output" % manifest["firmware"])
    if restore != (kind == "patched"):
        raise ValueError("the file is already %s" % ("official" if kind == "stock" else "patched"))
    out = apply(data, manifest, restore)
    ok = (sha256(out) == manifest["stock_sha256"]) if restore else (identify(out, manifest) == "patched")
    if not ok or len(out) != manifest["size"]:
        raise ValueError("output integrity check failed")
    return out


def describe(kind, manifest):
    if kind == "stock":
        return "official %s" % manifest["firmware"]
    return "%s %s (%s, patched)" % (manifest["firmware"].rsplit(" ", 1)[0], manifest["shows"], manifest["firmware"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="bluebox desktop 1.5.2: lower USB audio latency (unofficial)")
    ap.add_argument("firmware", help="BLUEBOX.BIN")
    ap.add_argument("--output", "-o", help="where to write the new BLUEBOX.BIN")
    ap.add_argument("--restore", action="store_true", help="turn a patched file back into the official one")
    ap.add_argument("--check", action="store_true", help="say what the file is and what would change")
    a = ap.parse_args(argv)
    m = load_manifest()

    with open(a.firmware, "rb") as f:
        data = f.read()
    kind = identify(data, m)
    if kind is None:
        print("Not the official %s BLUEBOX.BIN, nor this patch's output. Refused." % m["firmware"])
        return 1
    print("%s: %s\n  sha256 %s" % (a.firmware, describe(kind, m), sha256(data)))
    for p in m["patches"]:
        print("  %s  %-12s %s" % (p["address"], p["group"], p["what"]))
    if a.check:
        return 0
    if not a.output:
        print("--output is needed")
        return 1
    try:
        out = convert(data, m, a.restore)
    except ValueError as e:
        print("Nothing written: %s." % e)
        return 1
    with open(a.output, "wb") as f:
        f.write(out)
    print("Wrote %s: %s\n  sha256 %s" % (a.output, describe(identify(out, m), m), sha256(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
