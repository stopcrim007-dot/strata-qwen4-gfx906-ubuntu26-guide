#!/usr/bin/env python3
"""Ensure ~/.config/strata/settings.json knows about the Qwen4 stack.

Merges (never clobbers): data_dir = ~/ai/Strata-data and the
~/ai/Strata-qwen4/terminal entry in `installs`. Safe to re-run.
"""
import json
import os
import time

home = os.path.expanduser("~")
path = os.path.join(home, ".config", "strata", "settings.json")
os.makedirs(os.path.dirname(path), exist_ok=True)

cfg = {}
if os.path.exists(path):
    with open(path) as f:
        cfg = json.load(f)

cfg["data_dir"] = os.path.join(home, "ai", "Strata-data")
installs = cfg.get("installs", [])
target = os.path.join(home, "ai", "Strata-qwen4", "terminal")
if target not in installs:
    installs.append(target)
cfg["installs"] = installs
cfg["data_dir_at"] = time.time()

with open(path, "w") as f:
    json.dump(cfg, f, indent=2)

print("wrote", path)
print("  data_dir:", cfg["data_dir"])
print("  installs:")
for i in installs:
    print("   ", i)