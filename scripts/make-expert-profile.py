#!/usr/bin/env python3
"""make-expert-profile.py OUT.bin — neutral expert profile (STRP v1) for
Qwen4-35B-A3B: 40 layers x 256 experts = 10 240 pairs, expert-major ranking
(layer index cycles fastest), header "STRP" + 5 little-endian uint32
(version=1, layers=40, experts=256, npairs, npairs), then 10 240 pairs of
<HH (uint16 layer, uint16 expert). Output: 40 984 bytes.

This is the exact layout the Strata engine accepts for --expert-profile on the
40x256 Qwen4 shape; the bundled generator is byte-identical to the profile
verified on dual gfx906 (Dec 2026).

NOTE: upstream tools/qwen4_neutral_profile.py takes the output path as a
POSITIONAL argument (not --out — passing --out writes a junk file literally
named "--out"), and the current upstream script additionally appends a 40x256
int32 rank table (81 944 bytes total). The engine on gfx906 was verified
against the header+pairs-only layout produced here.
"""
import struct
import sys

NL, NE = 40, 256
if len(sys.argv) != 2:
    sys.exit("usage: make-expert-profile.py OUT.bin")
out = sys.argv[1]
ranked = [(l, e) for e in range(NE) for l in range(NL)]  # expert-major
with open(out, "wb") as f:
    f.write(b"STRP" + struct.pack("<5I", 1, NL, NE, len(ranked), len(ranked)))
    for l, e in ranked:
        f.write(struct.pack("<HH", l, e))
print("wrote %s: %d ranked pairs (%d bytes)" % (out, len(ranked), 24 + 4 * len(ranked)))
