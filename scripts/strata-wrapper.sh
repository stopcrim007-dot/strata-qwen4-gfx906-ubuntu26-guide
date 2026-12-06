#!/usr/bin/env bash
# Minimal engine wrapper for the Qwen4 stack (Strata-qwen4 clone).
# Installs as: $HOME/ai/Strata-qwen4/terminal/engine/strata
# (the compiled HIP binary must be renamed to engine/strata.bin first).
#
# Unlike the legacy wrapper from strata-gfx906-ubuntu26-guide, this one does NOT
# filter or inject any model flags: every flag (--pack, --native, --ple-gguf,
# --mtp, --expert-profile, --expert-cache, --spec, --spec-min-p, --prefill,
# --max-context, --kv, --vision) comes verbatim from the Strata Manager
# card config.json (the GPU selection is the separate "gpu": [0, 1] JSON
# key, not a CLI flag). The legacy wrapper strips --mtp and injects DFlash2 flags,
# which silently disables native MTP — do not reuse it here.
exec distrobox enter rocm6-ubuntu22 -- env \
  LD_LIBRARY_PATH="/opt/rocm-6.0.2/lib:${LD_LIBRARY_PATH}" \
  "$HOME/ai/Strata-qwen4/terminal/engine/strata.bin" "$@"
