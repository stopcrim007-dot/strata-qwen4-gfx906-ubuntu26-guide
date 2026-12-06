#!/usr/bin/env python3
"""Materialize the Qwen4 Strata Manager card config from the bundled template.

Usage:
  python3 scripts/materialize-config.py > qwen4-config.json
  python3 scripts/materialize-config.py --out qwen4-config.json

Replaces the __HOME__ placeholder with the real home directory and enforces the
three invariants that the Strata Manager import path requires (all three were
verified on live hardware):

  1. "gpu" must be an array of numbers ([0, 1]), NOT the string "0,1" — with a
     string only GPU[0] gets activated;
  2. "args" and "args_written" must stay in sync — the server reads arguments
     from "args_written";
  3. "--max-context" must be present explicitly — without it the engine caps
     the context at 32 768 tokens on first start.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "qwen4-card-config.json")


def main() -> None:
    if "--out" in sys.argv:
        idx = sys.argv.index("--out")
        if idx + 1 >= len(sys.argv):
            sys.exit("error: --out requires a file path argument")
        out = sys.argv[idx + 1]
    else:
        out = None
    with open(TEMPLATE, encoding="utf-8") as f:
        cfg = json.load(f)

    def fix(obj):
        if isinstance(obj, str):
            return obj.replace("__HOME__", os.path.expanduser("~"))
        if isinstance(obj, list):
            return [fix(x) for x in obj]
        if isinstance(obj, dict):
            return {k: fix(v) for k, v in obj.items()}
        return obj

    cfg = fix(cfg)
    assert isinstance(cfg, dict), "template must be a JSON object"
    assert cfg["gpu"] == [0, 1], "gpu must be the array [0, 1]"
    assert cfg["args"] == cfg["args_written"], "args and args_written must match"
    assert "--max-context" in cfg["args"], "--max-context must be set explicitly"

    text = json.dumps(cfg, indent=2, ensure_ascii=False) + "\n"
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote %s" % out)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
