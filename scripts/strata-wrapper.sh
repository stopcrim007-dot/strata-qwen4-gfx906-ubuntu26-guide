#!/usr/bin/env bash
# gfx906 engine wrapper for the Qwen4 stack (Strata-qwen4 clone).
# Installs as: $HOME/ai/Strata-qwen4/terminal/engine/strata
# (the compiled HIP binary must be renamed to engine/strata.bin first).
#
# Model flags are NOT injected or filtered here: every model flag (--pack,
# --native, --ple-gguf, --mtp, --expert-profile, --expert-cache, --spec,
# --spec-min-p, --prefill, --max-context, --kv, --vision) comes verbatim from
# the Strata Manager card config.json (GPU selection is the separate "gpu": [0,1]
# JSON key, not a CLI flag). The legacy wrapper from strata-gfx906-ubuntu26-guide
# strips --mtp and injects DFlash2 flags, silently disabling native MTP — do not
# reuse it here.
#
# What this wrapper DOES add: gfx906 runtime performance tunables (env vars),
# the «Замер №3» working standard. These are runtime knobs, NOT model flags, and
# each one is overridable by exporting it in the environment (no file edit):
#   STRATA_MMVQ_WAVE_R=2   multilane GEMV verification (R=2 optimum; R=4 gives no
#                          extra decode gain — attribution 3A/3B)
#   STRATA_PF_FUSED=1      fused prefill path
#   STRATA_HIP_PROMPT_F16=1 FP16 prompt processing
#   STRATA_SH_STREAM=0     shared-memory stream off (optimal at R=2)
#   STRATA_EXP_MODE        deliberately NOT set -> native gfx906 layout (mode 7);
#                          the mode-8 override lowered MTP draft-accept
#   STRATA_SPLIT_OWN       deliberately NOT set (anti-pattern #2461 at 100%
#                          residency in 32 GB HBM2)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

export ROCR_VISIBLE_DEVICES="${STRATA_VISIBLE_GPUS:-0,1}"
export GPU_MAX_ALLOC_PERCENT=100
export GPU_SINGLE_ALLOC_PERCENT=100
export LD_LIBRARY_PATH="/opt/rocm-6.0.2/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"

# gfx906 tunables (wave64 + anti-#2461 guards)
export STRATA_PF_FUSED="${STRATA_PF_FUSED:-1}"
export STRATA_HIP_PROMPT_F16="${STRATA_HIP_PROMPT_F16:-1}"
export STRATA_SH_STREAM="${STRATA_SH_STREAM:-0}"
export STRATA_MMVQ_WAVE_R="${STRATA_MMVQ_WAVE_R:-2}"
# Замер №3 (optimal): MMVQ_WAVE_R=2 — attribution 3A/3B showed R=4 gives no extra Decode gain (draft-accept identical 69.2%), so R=2 kept; STRATA_EXP_MODE override removed -> native gfx906 layout (mode 7)
# STRATA_SPLIT_OWN=1 is NOT set (anti-pattern #2461 at 100% residency in 32 GB HBM2)

exec distrobox enter rocm6-ubuntu22 -- env \
    ROCR_VISIBLE_DEVICES="${ROCR_VISIBLE_DEVICES}" \
    GPU_MAX_ALLOC_PERCENT="${GPU_MAX_ALLOC_PERCENT}" \
    GPU_SINGLE_ALLOC_PERCENT="${GPU_SINGLE_ALLOC_PERCENT}" \
    LD_LIBRARY_PATH="${LD_LIBRARY_PATH}" \
    STRATA_PF_FUSED="${STRATA_PF_FUSED}" \
    STRATA_HIP_PROMPT_F16="${STRATA_HIP_PROMPT_F16}" \
    STRATA_SH_STREAM="${STRATA_SH_STREAM}" \
    STRATA_MMVQ_WAVE_R="${STRATA_MMVQ_WAVE_R}" \
    "${SCRIPT_DIR}/strata.bin" "$@"