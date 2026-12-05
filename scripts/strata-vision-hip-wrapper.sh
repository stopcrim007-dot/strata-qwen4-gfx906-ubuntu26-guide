#!/usr/bin/env bash
# Vision-encoder wrapper for the Qwen4 stack (strata-vision-hip, GPU).
# Installs as: $HOME/ai/Strata-qwen4/terminal/engine/strata-vision-hip
# (the compiled HIP binary must be renamed to engine/strata-vision-hip.bin first).
#
# HSA_OVERRIDE_GFX_VERSION=9.0.6 is required here (the vision encoder uses the
# ROCm runtime dispatch path); the engine binary itself is built natively for
# gfx906 and does not need it.
exec distrobox enter rocm6-ubuntu22 -- env \
  LD_LIBRARY_PATH="/opt/rocm-6.0.2/lib:${LD_LIBRARY_PATH}" \
  HSA_OVERRIDE_GFX_VERSION=9.0.6 \
  "$HOME/ai/Strata-qwen4/terminal/engine/strata-vision-hip.bin" "$@"
