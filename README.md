**English** | [Русский](README.ru.md)

![STRATA & RUBY · QWEN4-35B-A3B](docs/assets/banner.svg)

# Local AI Station on 2× AMD Radeon Instinct MI50 16 GB (`gfx906`, flashed BIOS) + Ubuntu 26.04: Qwen4-35B-A3B, Native MTP, GPU Vision

[![Featured in Strata Manager Docs](https://img.shields.io/badge/Featured_in-Strata_Manager_Docs-1f6feb.svg)](https://strata-manager.cosfoc.com/docs/community-gfx906.en)
[![Upstream PR #279](https://img.shields.io/badge/Upstream_PR-%23279-1f6feb.svg)](https://github.com/hongfaqiu/strata-manager/pull/279)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Telegram: @aurora_devbot](https://img.shields.io/badge/Telegram-@aurora__devbot-2CA5E0)](https://t.me/aurora_devbot)
![ROCm 6.0.2](https://img.shields.io/badge/ROCm-6.0.2-990000.svg)
![GPU 2x MI50 gfx906](https://img.shields.io/badge/GPU-2x_MI50_gfx906-760902.svg)
![Ubuntu 26.04](https://img.shields.io/badge/Ubuntu-26.04-E95420.svg?logo=ubuntu&logoColor=white)

> **Detailed Write-ups & Benchmarks (Habr, RU):** [Part 1 — 32 GB HBM2 for 32K RUB: Strata & Qwen4-35B-A3B @ 131K](https://habr.com/ru/articles/1118624/) · [Part 2 — Wave64 Tuning, 256K in HBM2 & Ruby 2.1.3 (137–148 tok/s, 1M Context)](https://habr.com/ru/articles/1122692/)

A practical runbook for running the **Strata** stack (custom `gfx906` build) with the **Qwen4-35B-A3B (UD-Q4_K_XL)** model, a **native MTP drafter**, a **GPU vision encoder**, **Strata Manager**, **Hermes Agent** and **Hermes Desktop** on a dual AMD Radeon Instinct MI50 16 GB (`gfx906` / Vega 20, flashed BIOS, 190 W limit) rig under Ubuntu 26.04.

**Two inference stacks are covered for this 2× MI50 rig:** ① **Strata** (ROCm 6.0.2, `gfx906` patch with wave64 `R=2`) — the production standard with server-side telemetry; ② **Ruby 2.1.3** (ROCm 7.14 + MTP-1207) — **137–148 tok/s** decode, up to **1M context** (KV-offload to RAM). Full engine comparison: [results/ARTICLE_BENCHMARKS.md](results/ARTICLE_BENCHMARKS.md).

> [!IMPORTANT]
> **Upstream Recognition:** This runbook is officially indexed in the **Strata Manager** documentation ([English](https://strata-manager.cosfoc.com/docs/community-gfx906.en) | [简体中文](https://strata-manager.cosfoc.com/docs/community-gfx906)) via [PR #279](https://github.com/hongfaqiu/strata-manager/pull/279). Benchmark telemetry (150 generation cycles) and documented runtime constraints directly contributed to upstream Qwen4 improvements in [PR #282](https://github.com/hongfaqiu/strata-manager/pull/282) (drafting controls) and [PR #283](https://github.com/hongfaqiu/strata-manager/pull/283) (IQ2/IQ3 quantization tiers).

> [!NOTE]
> **Verified on real hardware:** December 5, 2026. 150 generations recorded in Strata Manager telemetry: decode P50 **63.0** / P95 **85.2** tok/s, context **131,072**, 100% of experts resident in VRAM (zero PCIe swap).

This repository succeeds the [strata-gfx906-ubuntu26-guide](https://github.com/stopcrim007-dot/strata-gfx906-ubuntu26-guide) guide (Qwen3.8-Flash-Next IQ3_XXS + DFlash2 + CPU vision). The host side (Ubuntu 26.04, Distrobox container with ROCm 6.0.2) is identical; the model, drafter, vision encoder and launch flags are new.

---

## What's new compared to the old guide

| Parameter | Old guide (Qwen3.8-Flash-Next) | This guide (Qwen4-35B-A3B) |
| :--- | :--- | :--- |
| Model / quantization | Qwen3.8-Flash-Next IQ3_XXS (~71 GB) | Qwen4-35B-A3B UD-Q4_K_XL (~36 GB) |
| Experts in VRAM | 15,251 / 24,576 (88–94%, PCIe swap) | **10,240 / 10,240 (100%, 0 MiB/s)** |
| Drafter | DFlash2 (external pack, `--spec 6`) | **Native MTP** (IQ4_NL pack, `--spec 4 --spec-min-p 0.5`) |
| Vision encoder | CPU AVX2 (`strata-vision`) | **GPU HIP** (`strata-vision-hip`) |
| Decode P50 / P95 | 33.1 / 48.6 tok/s (5,137 generations) | **63.0 / 85.2** tok/s (150 generations) |
| Prefill P50 | 181.4 tok/s | **519.2** tok/s |
| Context | 64K | **131,072** |
| HBM2 used | ~31.2 GB | **~26.6 GiB** (13.9 + 12.7 GiB) |
| Engine wrapper | Injects flags, filters `--mtp` | Injects no model flags (all in the Manager `config.json`); sets gfx906 runtime tuning (Замер №3) |
| Strata clone | `~/ai/Strata` | Separate `~/ai/Strata-qwen4` (v0.2.27+) |

---

## Architecture and hardware

* **Host OS:** Ubuntu 26.04 LTS
* **Hardware:** 2× AMD Radeon Instinct MI50 16 GB (`gfx906` / Vega 20, flashed BIOS, 190 W power limit — 32 GB HBM2 total), Intel Core i7-13700HX (engineering sample) CPU, 64 GB DDR4-2400, MSI PRO B760-P DDR4 II motherboard
* **Compute stack:** ROCm 6.0.2, isolated inside a Distrobox container running Ubuntu 22.04
* **Inference stack:** Strata (built from source for `gfx906`) + Strata Manager + Hermes Agent & Hermes Desktop

### Why this setup?
ROCm 6.0.2 officially requires Ubuntu 22.04, and ready-made Strata releases ship no kernels for `gfx906` — hence the container and the manual engine build. Unlike the old stack, Qwen4-35B-A3B UD-Q4_K_XL **fits entirely** into 32 GB of HBM2 together with the KV cache for a 131K context (thanks to `--kv q4_0`): all 10,240 experts are resident, no PCIe swap. The native MTP drafter replaces the external DFlash2, and the vision encoder moved from CPU to GPU.

---

## System requirements

* **Disk:** ~10 GB for the Ubuntu 22.04 container + ROCm, and **~64 GB** for the new stack (38 GB of downloads + ~24 GB `trunk40` + ~1.5 GB of packs). When migrating from the old guide you can free ~72 GB by deleting `~/ai/Strata-data/models/IQ3_XXS`.
* **CPU:** x86_64 with AVX2.
* **GPUs:** 2× AMD Radeon Instinct MI50 16 GB (`gfx906`); any Vega 20 card works (`gfx906`): Radeon Pro VII, Radeon VII, Instinct MI50/MI60.

> [!NOTE]
> All commands below are run **from the root of this repository** (scripts live in `scripts/`, the patch in `patches/`) unless stated otherwise.

---

## Step-by-step installation

### Step 0. Host preparation (Ubuntu 26.04)

> [!WARNING]
> **ROCm is never installed on the host** — it lives exclusively inside the container.

If ROCm packages were previously installed on the host, remove them:

```bash
sudo apt purge -y 'rocm*' 'hip*' 'hsa*' 'amdgpu*'
sudo rm -f /etc/apt/sources.list.d/rocm.list /etc/apt/sources.list.d/amdgpu.list
```

Install the base packages and containerization tools on the host:

```bash
sudo apt update
sudo apt install -y git curl wget cmake ninja-build g++ python3-venv python3-pip \
  python3-regex python3-jinja2 podman distrobox nodejs npm nvtop
```

---

### Step 1. Ubuntu 22.04 container with ROCm 6.0.2

> [!NOTE]
> `distrobox` on top of `podman` passes `/dev/kfd` and `/dev/dri` into the container by default (`label=disable`, `apparmor=unconfined`, `unmask=all`). No extra `--device` or `--security-opt` flags are needed.

Create the container on the **host** and enter it:

```bash
distrobox create --name rocm6-ubuntu22 --image docker.io/library/ubuntu:22.04
distrobox enter rocm6-ubuntu22
```

**Inside the container**, install ROCm 6.0.2 and the HIP SDK:

```bash
sudo apt update && sudo apt install -y wget sudo
wget https://repo.radeon.com/amdgpu-install/6.0.2/ubuntu/jammy/amdgpu-install_6.0.60002-1_all.deb
sudo apt install -y ./amdgpu-install_6.0.60002-1_all.deb
sudo apt update
sudo amdgpu-install --usecase=rocm,hiplibsdk --no-dkms -y
sudo apt install -y rocm-hip-sdk rocminfo rocm-smi-lib cmake ninja-build g++

echo 'export PATH=$PATH:/opt/rocm-6.0.2/bin' >> ~/.bashrc
echo 'export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:/opt/rocm-6.0.2/lib' >> ~/.bashrc
source ~/.bashrc

# Check: the container sees both GPUs as gfx906
rocminfo | grep -E "gfx906"
```

> [!TIP]
> If you already built the `rocm6-ubuntu22` container following the old guide, skip Steps 0–1 and continue at Step 2 (but clone Strata **separately**, into `~/ai/Strata-qwen4`).

---

### Step 2. Clone Strata and build for `gfx906`

On the **host**:

```bash
mkdir -p "$HOME/ai"
git clone https://github.com/Niko1221/Strata.git "$HOME/ai/Strata-qwen4"
```

Apply the patch from this repository (6 files — mandatory for `gfx906`):

```bash
git -C "$HOME/ai/Strata-qwen4" apply "$PWD/patches/gfx906-qwen4-build.patch"
```

| File | What it does | Why |
| :--- | :--- | :--- |
| `engine/include/strata/kernels/kv_fp8.hpp` | `+ #include <hip/hip_runtime.h>` | compiles under HIP |
| `engine/include/strata/platform/hip_compat/strata_hip.h` | +4 `cuda*` → `hip*` mappings (P2P, PCI bus) | P2P API under HIP |
| `engine/src/inkling2/CMakeLists.txt` | skips the `cuda/` subdirectory when `STRATA_HIP_GFX906=ON` | the CUDA subgraph does not compile for gfx906 |
| `terminal/tools/vision/own/cpu_caps.h` | `c.f16c = 1;` | FP16 conversions in the vision encoder |
| `terminal/tools/vision/own/vit_gpu.cu` | `#define HIPBLAS_V2 1` | hipBLASLt v2 API |
| `engine/src/kernels/cuda/native_mmvq.cu` | runtime dispatch of `STRATA_MMVQ_WAVE_R` (wave64 kernel: 1/2/4 rows per thread, tail-guarded) | wave64 unroll R=2 — the decode optimum of Замер №3; R=4 gives no extra gain |

**Inside the container** (`distrobox enter rocm6-ubuntu22`):

```bash
cd "$HOME/ai/Strata-qwen4"

cmake -G Ninja -S engine -B build-hip \
  -DCMAKE_BUILD_TYPE=Release \
  -DSTRATA_ENABLE_HIP=OFF \
  -DSTRATA_HIP_GFX906=ON \
  -DSTRATA_ENABLE_CUDA=ON \
  -DCMAKE_HIP_ARCHITECTURES=gfx906 \
  -DCMAKE_C_COMPILER=/opt/rocm-6.0.2/llvm/bin/clang \
  -DCMAKE_CXX_COMPILER=/opt/rocm-6.0.2/llvm/bin/clang++ \
  -DCMAKE_HIP_COMPILER=/opt/rocm-6.0.2/llvm/bin/clang++ \
  -DCMAKE_PREFIX_PATH=/opt/rocm-6.0.2

cmake --build build-hip --target strata strata-device -j"$(nproc)"

cp build-hip/strata build-hip/strata-device terminal/engine/
mv terminal/engine/strata terminal/engine/strata.bin
```

Differences from the old guide: `STRATA_ENABLE_CUDA=ON` (the CUDA backend is compiled via hipify for gfx906) and an explicit `--target`.

> [!WARNING]
> Do not run a full `cmake --build build-hip` without `--target`: on the verified machine it fails while linking the `native_moe_gated_test` test binary. The `strata` and `strata-device` targets are enough.

Exit the container (`exit`).

---

### Step 3. GPU vision encoder (`strata-vision-hip`)

**Inside the container** (the Step 2 patch is already applied):

```bash
cd "$HOME/ai/Strata-qwen4/terminal"

cmake -G Ninja -S tools/vision -B build-vision-hip -DCMAKE_BUILD_TYPE=Release \
  -DSTRATA_VISION_HIP=ON -DSTRATA_VISION_HIP_ARCHS=gfx906 \
  -DCMAKE_C_COMPILER=/opt/rocm-6.0.2/llvm/bin/clang \
  -DCMAKE_CXX_COMPILER=/opt/rocm-6.0.2/llvm/bin/clang++ \
  -DCMAKE_HIP_COMPILER=/opt/rocm-6.0.2/llvm/bin/clang++ \
  -DCMAKE_CXX_FLAGS="-DHIPBLAS_V2" \
  -DCMAKE_PREFIX_PATH=/opt/rocm-6.0.2

cmake --build build-vision-hip -j"$(nproc)"
cp build-vision-hip/bin/strata-vision-hip engine/
mv engine/strata-vision-hip engine/strata-vision-hip.bin
```

Exit the container (`exit`).

---

### Step 4. Download the model (~38 GB)

On the **host**:

```bash
HF_ENDPOINT="https://huggingface.co"
# Mirror in case of Hugging Face access problems:
# HF_ENDPOINT="https://hf-mirror.com"

D="$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL"
mkdir -p "$D"
B="$HF_ENDPOINT/unsloth/Qwen4-35B-A3B-GGUF/resolve/main"

curl -L --fail -C - -o "$D/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf" "$B/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
curl -L --fail -C - -o "$D/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf" "$B/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf"
curl -L --fail -C - -o "$D/mtp-Qwen4-35B-A3B-Q8_0.gguf"                  "$B/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf"
curl -L --fail -C - -o "$D/mmproj-F16.gguf"                              "$B/mmproj-F16.gguf"

# Verify checksums:
( cd "$D" && sha256sum -c <<'EOF'
c70ce391c1a6bb464837e52c5c5648292cb48b7ab38fb01b2238ed0676b97cb8  Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4  Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
397b01d27efe1fc0f3f53bafb33f9d4f065cb1c22d7e4b5d042823e03b571f89  mtp-Qwen4-35B-A3B-Q8_0.gguf
3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6  mmproj-F16.gguf
EOF
)
```

File roles:

| File | Size | Role |
| :--- | :--- | :--- |
| shard 1 | ~23.0 GiB | Source for the `trunk40` split; **archivable after verification** |
| shard 2 | ~10.7 GiB | `--ple-gguf` — **required on every launch** |
| MTP sidecar | ~1.9 GiB | Source for the MTP drafter pack |
| `mmproj-F16.gguf` | ~858 MiB | Vision encoder weights |

---

### Step 5. Build the packs

First, a virtualenv (the tools need `numpy`; the system `python3` does not have it):

```bash
rm -rf "$HOME/ai/Strata-qwen4/terminal/.venv"
python3 -m venv --system-site-packages "$HOME/ai/Strata-qwen4/terminal/.venv"
"$HOME/ai/Strata-qwen4/terminal/.venv/bin/pip" install numpy
```

Then, on the **host**. Shorthands:

```bash
V="$HOME/ai/Strata-qwen4/terminal/.venv/bin/python"
T="$HOME/ai/Strata-qwen4/terminal/tools"
D="$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL"
```

#### 5.1 Split `trunk40` (strip the MTP block)

Shard 1 contains 41 blocks: `blk.0..39` — the model itself, `blk.40` — the MTP drafter. `iq_pack.py` rejects a shard with an MTP block, so split first:

```bash
"$V" "$T/qwen4_split_gguf.py" \
  --gguf "$D/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf" \
  --out  "$D/Qwen4-35B-A3B-UD-Q4_K_XL-trunk40.gguf"
```

Result: ~22.5 GiB. The split is byte-sliced (quantized rows are self-contained), with no requantization; `blk.40.*` and the n-gram embeddings are dropped.

#### 5.2 Main pack (`.strata`)

```bash
"$V" "$T/iq_pack.py" \
  --gguf "$D/Qwen4-35B-A3B-UD-Q4_K_XL-trunk40.gguf" \
  --out  "$HOME/ai/Strata-data/packs/qwen4-35b-a3b-q4_k_xl" \
  --compat-bf16
```

> [!IMPORTANT]
> `--compat-bf16` is **mandatory**: in the Unsloth build, 302 service tensors (`hc_attn_down`, `ssm_beta`, `ssm_alpha`, …) are Q8_0, while the engine requires BF16. The flag rounds to nearest-even and writes `compat-bf16.json` into the pack.

`iq_pack.py` also exports the tokenizer into `packs/.../tokenizer/` (from the GGUF + chat template) — no separate download needed.

#### 5.3 MTP drafter pack (runtime)

```bash
"$V" "$T/qwen4_mtp_rt.py" \
  --gguf "$D/mtp-Qwen4-35B-A3B-Q8_0.gguf" \
  --out  "$HOME/ai/Strata-data/packs/qwen4-35b-a3b-mtp"
```

Experts default to IQ4_NL (small VRAM footprint). Result: `experts.bin` ~432 MiB + `dense.bin` ~65 MiB.

#### 5.4 Expert profile

```bash
python3 scripts/make-expert-profile.py \
  "$HOME/ai/Strata-data/packs/qwen4-35b-a3b-q4_k_xl/expert-profile-40x256.bin"
```

Format: `STRP` header (24 bytes: version, 40 layers, 256 experts, 10,240 pairs) + 10,240 `<HH` pairs (uint16 layer, uint16 expert) = **40,984 bytes**. The neutral profile covers all 40×256 expert pairs — this is what guarantees 100% residency.

> [!WARNING]
> Do not use the upstream `tools/qwen4_neutral_profile.py`: it takes the path **positionally** (the `--out` flag creates a junk file named `--out`), and its current version appends a ranking table (81,944 bytes) that differs byte-for-byte from the verified profile.

---

### Step 6. Engine wrappers

```bash
E="$HOME/ai/Strata-qwen4/terminal/engine"
cp scripts/strata-wrapper.sh            "$E/strata"
cp scripts/strata-vision-hip-wrapper.sh "$E/strata-vision-hip"
chmod +x "$E/strata" "$E/strata-vision-hip"
```

The wrappers are minimal: they enter Distrobox and run `strata.bin` / `strata-vision-hip.bin` with `LD_LIBRARY_PATH=/opt/rocm-6.0.2/lib`. **All flags live in the Strata Manager card `config.json`** (Step 7); the wrappers inject and filter nothing.

The engine wrapper additionally exports the gfx906 runtime tuning — the «Замер №3» working standard (see [`results/ARTICLE_BENCHMARKS.md`](results/ARTICLE_BENCHMARKS.md)); every variable is overridable via the environment without editing the file:

| Env var | Value | Role |
| :--- | :--- | :--- |
| `STRATA_MMVQ_WAVE_R` | `2` | Multilane GEMV verification for the wave64 kernel (the runtime dispatch is added by the patch). R=2 is optimal: R=4 gives no extra decode gain (attribution 3A/3B, draft-accept identical 69.2%) |
| `STRATA_PF_FUSED` | `1` | Fused prefill path |
| `STRATA_HIP_PROMPT_F16` | `1` | FP16 prompt processing |
| `STRATA_SH_STREAM` | `0` | Shared-memory stream off (optimal at R=2) |
| `STRATA_EXP_MODE` | not set | Native gfx906 layout (mode 7); the mode-8 override lowered MTP draft-accept |
| `STRATA_SPLIT_OWN` | not set | Anti-pattern #2461 at 100% HBM2 residency |

> [!WARNING]
> **Do not touch:** `STRATA_MMVQ_WAVE_R=4` (no decode gain), `STRATA_EXP_MODE=8` (draft-accept drops), `STRATA_SH_STREAM=1` (suboptimal at R=2), `STRATA_SPLIT_OWN=1` (anti-pattern #2461).

> [!WARNING]
> Do not reuse the wrapper from the old guide: it strips `--mtp` from the arguments (silently disabling native MTP) and injects DFlash2 flags. The old stack's CPU `strata-vision` encoder is not needed here — vision runs on the GPU.

---

### Step 7. Strata Manager and the model card

```bash
# 1. Fresh Strata Manager .deb (same as in the old guide):
mkdir -p "$HOME/ai/strata-manager-pkg" && cd "$HOME/ai/strata-manager-pkg"
DEB_URL=$(curl -s -H 'User-Agent: Mozilla/5.0' \
  https://api.github.com/repos/hongfaqiu/strata-manager/releases/latest | \
  python3 -c '
import json, sys
data = json.load(sys.stdin)
for a in data.get("assets", []):
    name = a.get("name", "")
    if name.endswith("_amd64.deb") and "Server" not in name:
        print(a["browser_download_url"]); break
')
curl -L -o strata-manager.deb "$DEB_URL"
sudo apt install -y ./strata-manager.deb
cd -

# 2. Register the installation in ~/.config/strata/settings.json (merge, never clobber):
python3 scripts/write-manager-settings.py

# 3. Materialize the card config (__HOME__ is substituted automatically):
python3 scripts/materialize-config.py --out "$HOME/ai/qwen4-card-config.json"
```

Then in Strata Manager: add the installation directory `~/ai/Strata-qwen4/terminal`, create a local card `qwen4-35b-a3b-ud-q4_k_xl`, and apply the materialized config (the Manager stores card configs in `~/.local/share/io.strata.manager/imports/<id>/config.json`).

Key card flags (generated by `materialize-config.py`):

| Flag | Value | Why |
| :--- | :--- | :--- |
| `--expert-cache auto` | — | automatic expert cache management |
| `--spec 4` | 4 draft tokens | native MTP (DFlash2 used `--spec 6`) |
| `--spec-min-p 0.5` | 0.5 | minimum draft-token acceptance probability |
| `--prefill auto` | — | automatic prefill chunking |
| `--max-context 131072` | 131,072 | **set explicitly** (see below) |
| `--kv q4_0` | — | KV cache quantization — what makes 131K fit in 32 GB |
| `--vision` | — | attaches the GPU vision encoder |
| `gpu` | `[0, 1]` (array) | **not the string `"0,1"`** (see below) |

Three config invariants that `materialize-config.py` asserts:

1. **`gpu` is an array** `[0, 1]`. With the string `"0,1"`, only GPU[0] gets activated.
2. **`args` and `args_written` match.** The server reads `args_written`.
3. **`--max-context` is set explicitly.** Without it, the engine caps the context at 32,768 on first launch.

> [!WARNING]
> **Never click "Repair" or "Update Engine" in Strata Manager.** The panel overwrites the `engine/strata` wrapper with the stock binary (no `gfx906` support). The compiled binary stays safe as `engine/strata.bin` — restore the wrapper from Step 6 if this happens.

---

### Step 8. Hermes Agent and Hermes Desktop

#### 8.1 Install Hermes Agent

```bash
wget -qO - https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh | bash
```

#### 8.2 Connect to the local Strata server

Create `~/.hermes/config.yaml` (if the file already exists — **do not overwrite it wholesale**, add or edit only the `model:` block):

```yaml
model:
  provider: custom
  default: qwen4-35b-a3b-ud-q4_k_xl
  base_url: http://127.0.0.1:8080/v1
  api_key: strata
```

#### 8.3 Install `pnpm` (and optional mirrors)

```bash
sudo npm install -g pnpm
```

*(Optional)* If npm/Electron packages download slowly, configure mirrors:

```bash
mkdir -p "$HOME/.config/pnpm" "$HOME/.hermes/hermes-agent"
printf 'registry=https://registry.npmmirror.com\nelectron_mirror=https://npmmirror.com/mirrors/electron/\nelectron_builder_binaries_mirror=https://npmmirror.com/mirrors/electron-builder-binaries/\n' | \
  tee "$HOME/.npmrc" "$HOME/.hermes/hermes-agent/.npmrc" "$HOME/.config/pnpm/rc" > /dev/null
```

#### 8.4 Build Hermes Desktop and the detached launcher

On Ubuntu 26.04, Electron requires `--no-sandbox`, and the interactive shell inside Desktop must be detached from the controlling terminal (`setsid -f`, otherwise the process gets `SIGTTIN`):

```bash
mkdir -p "$HOME/.hermes/logs"
hermes desktop --build-only

cp scripts/launch-desktop.sh "$HOME/.hermes/launch-desktop.sh"
chmod +x "$HOME/.hermes/launch-desktop.sh"

DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
test -d "$HOME/Рабочий стол" && DESKTOP_DIR="$HOME/Рабочий стол"
cp "$HOME/.local/share/applications/com.nousresearch.hermes.desktop" "$DESKTOP_DIR/Hermes-Desktop.desktop"

for f in "$HOME/.local/share/applications/com.nousresearch.hermes.desktop" "$DESKTOP_DIR/Hermes-Desktop.desktop"; do
  if [ -f "$f" ]; then
    sed -i "s|^Exec=.*|Exec=$HOME/.hermes/launch-desktop.sh %U|" "$f"
    chmod +x "$f"
  fi
done
```

---

### Step 9. Launch and verification

1. **Port 8080 is exclusive.** Old and new cards cannot run at the same time — before launching, `ss -ltnp | grep 8080` must print nothing.
2. Strata Manager → card `qwen4-35b-a3b-ud-q4_k_xl` → **"Start"**. Expected VRAM usage: ~13.9 GiB on card 0 and ~12.7 GiB on card 1.
3. Launch **Hermes Desktop** (or use the built-in chat in the Manager's "Conversation" tab).

Verification commands:

```bash
ss -ltnp | grep 8080                                     # serve.server must be listening
curl -s http://127.0.0.1:8080/v1/models                  # qwen4-35b-a3b-ud-q4_k_xl, max_model_len 131072
distrobox ls                                             # rocm6-ubuntu22 Up
distrobox enter rocm6-ubuntu22 -- rocminfo | grep gfx906 # both GPUs visible

# VRAM (rocm-smi --showmemuse does not work on gfx906):
cat /sys/class/drm/card*/device/mem_info_vram_used
cat /sys/class/drm/card*/device/mem_info_vram_total
```

### Running 256K context (UD-Q3_K_XL)

The standard card is Q4_K_XL @ 131K. The 256K regime runs on UD-Q3_K_XL (weights ~19.6 GB vs ~24.7 GB): the same pack pipeline (Steps 4–5) with the `UD-Q3_K_XL` folder; the card config changes only in the model paths and `--max-context 262144` (`--kv q4_0` and the MTP pack stay unchanged). Measured (run №4, quiet engine): prefill P50 1305.5 tok/s at 256K, decode 56.0 tok/s, **VRAM peak 28.02 GB**.

---

## Measured performance

Source: Strata Manager telemetry (`analytics_runs`), real agent sessions.

<!-- Benchmark screenshot placeholder — uncomment once the image is committed:
![Strata Manager telemetry — Qwen4-35B-A3B: decode percentiles and VRAM residency](assets/benchmark-qwen4.png)
-->

| Metric | Old stack (Qwen3.8, 5,137 generations) | New stack (Qwen4, 150 generations) |
| :--- | :--- | :--- |
| Decode P50 | 33.1 tok/s | **63.0 tok/s** |
| Decode P95 | 48.6 tok/s | **85.2 tok/s** |
| Decode max | 60.5 tok/s | **103.1 tok/s** |
| Decode mean | 34.7 tok/s | **65.1 tok/s** |
| Prefill P50 | 181.4 tok/s | **519.2 tok/s** |
| Prefill P95 | 426.3 tok/s | **1,145.6 tok/s** |
| Prefill max | 499.5 tok/s | **1,293.6 tok/s** |
| Expert residency | 88–94% (PCIe swap) | **100%** |
| HBM2 used | ~31.2 GB | **~26.6 GiB** |
| Context | 64K | **131,072** |

MTP: 70.5% of draft tokens accepted on a 183-token sample (code-generation session) — a small sample, treat it as an order of magnitude.

---

## Known limitations and troubleshooting

1. **Port 8080 is exclusive.** If the Manager reports a busy port, check for stale processes: `ss -ltnp | grep 8080`.
2. **Do not reuse the old wrapper** (`~/ai/Strata/terminal/engine/strata`): it filters `--mtp` and injects DFlash2 — native MTP would silently disable.
3. **Full build fails** on the `native_moe_gated_test` test binary (gfx906 linking) — build only `--target strata strata-device`.
4. **`iq_pack.py` without `--compat-bf16`** fails with a BF16 error on 302 service tensors.
5. **Without an explicit `--max-context`** the engine caps the context at 32,768 on first launch.
6. **Starting Strata Manager does not load the model into VRAM.** Launching the manager itself keeps the card lazy: `strata.bin` is brought up either by pressing **Start** on the card in the GUI, or by the first request to `/v1/chat/completions` (the server runs with `--lazy`). Wait for the engine to load before benchmarking or the first agent session.
7. **`gpu: "0,1"` as a string** activates only GPU[0]; an array `[0, 1]` is required.
8. **`args` ≠ `args_written`** — the server reads `args_written`; when editing the config by hand, update both.
9. **`tools/qwen4_neutral_profile.py`** takes a positional path (`--out` creates a junk file), and its output (81,944 B) differs from the verified profile; use `scripts/make-expert-profile.py`.
10. **The system `python3` has no numpy** — run everything in `terminal/tools/` via `terminal/.venv/bin/python`.
11. **Manager "Repair" / "Update Engine"** overwrites the wrapper — see Step 7.
12. **`rocm-smi --showmemuse` does not work on gfx906** (`Memory Activity: N/A`) — read `/sys/class/drm/card*/device/mem_info_vram_used` instead.
13. **Disk:** after verifying `trunk40`, shard 1 (~23 GiB) can be archived; shard 2 is required on every launch (`--ple-gguf`).

---

## Repository structure

```
├── README.md                        # English (this file)
├── README.ru.md                     # Русский
├── LICENSE                          # MIT
├── patches/
│   └── gfx906-qwen4-build.patch     # 6 Strata build patches for gfx906 (Step 2; incl. wave64 R=2)
├── results/
│   ├── ARTICLE_BENCHMARKS.md        # all measurements: Strata, Ruby 2.1.3, context ladder, 1M
│   └── ruby-*.md / ruby-*.json      # per-run artifacts (P50/P95, VRAM, power)
└── scripts/
    ├── strata-wrapper.sh            # engine wrapper (Step 6)
    ├── strata-vision-hip-wrapper.sh # vision encoder wrapper (Step 6)
    ├── bench-gfx906-matrix.py          # benchmark harness (writes results/ artifacts)
    ├── make-expert-profile.py       # expert profile 40×256, exactly 40,984 B (Step 5.4)
    ├── qwen4-card-config.json       # card config template (__HOME__ placeholder)
    ├── materialize-config.py        # config materialization + 3 invariants (Step 7)
    ├── write-manager-settings.py    # merge into ~/.config/strata/settings.json (Step 7)
    └── launch-desktop.sh            # Hermes Desktop launcher (Step 8)
```

---

## Alternative Engine Benchmark: Ruby 2.1.3 (ROCm 7.14 + MTP 1207)

The main stack of this guide is **Strata** (ROCm 6.0.2, wave64 R=2) — the production working standard: stability, server telemetry (`timings`, draft-accept), documented runtime config, context 131K–256K. **Ruby 2.1.3** (`g9-server`, ROCm 7.14 nightly gfx906, new MTP-1207 head `mtp-Qwen4-35B-A3B-1207-Q8_0.gguf`) is the reference for the next step in gfx906 performance: **2.1–2.2× decode** and **+22–72% prefill** on the same weights, context **16K–1M**. Full report, methodology and artifacts: [`results/ARTICLE_BENCHMARKS.md`](results/ARTICLE_BENCHMARKS.md).

All measurements (P50; same weights, corpus seed 20261219, harness, «quiet engine» protocol):

| Длина | Движок | Веса | KV | Prefill, tok/s | Decode, tok/s | VRAM пик, ГБ | Примечание |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| 16K | Strata 6.0.2 | Q4_K_XL | HBM2 q4_0 | 1215.7 | 64.9 | 28.49 | server telemetry |
| 16K | Ruby 2.1.3 | Q4_K_XL | HBM2 q8_0 | **2094.3** | **137.2** | 29.43 | +72.3% / +111.4% |
| 131K | Strata 6.0.2 | Q4_K_XL | HBM2 q4_0 | 1454.7 | 57.5 | 28.50 |  |
| 131K | Ruby 2.1.3 | Q4_K_XL | HBM2 q8_0 | **1770.4** | **124.6** | 31.50 | +21.7% / +116.7% |
| 256K | Strata 6.0.2 | Q3_K_XL | HBM2 q4_0 | 1305.5 | 56.0 | 28.02 | Strata's max context |
| 315K | Ruby 2.1.3 | Q4_K_XL | HBM2 q8_0 | 1362.5 | 96.9 | 31.85 | Q4 HBM2 ceiling: 325 632 |
| 500K | Ruby 2.1.3 | Q3_K_XL | HBM2 q8_0 | 1806.5 | 72.3 | 30.31 | Q3 HBM2 ceiling: 634 880 |
| 980K | Ruby 2.1.3 | Q3_K_XL | **DDR4** | 541.0 | 73.7 | 23.57 | KV→RAM 15.5 GB/slot; ceiling 1 048 576 |

For those who do not need the Strata Manager GUI — a single podman container, no Distrobox and no build (the image ships ROCm 7.14 nightly gfx906 kernels). Port 8080 is exclusive: stop the Strata card first (Step 9, rule 1).

```bash
# MTP-1207 head — place it next to the model shards (sha256 da9dd83a…265, ~873 MiB):
D="$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL"
curl -L --fail -C - -o "$D/mtp-Qwen4-35B-A3B-1207-Q8_0.gguf" \
  "https://huggingface.co/Goldd1/Qwen4-35B-A3B-MTP-GGUF/resolve/main/mtp-Qwen4-35B-A3B-1207-Q8_0.gguf"

# Launch (Q4_K_XL @ 131K):
podman run -d --name ruby-qwen4 \
  --device=/dev/kfd --device=/dev/dri \
  --group-add keep-groups --security-opt seccomp=unconfined \
  -p 127.0.0.1:8080:8080 \
  -v "$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL:/models:ro" \
  -e MODEL=Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  -e G9_SPLIT=1,0 \
  -e CTX=131072 \
  -e KV=q8_0 \
  -e ARGS="--mtp-file /models/mtp-Qwen4-35B-A3B-1207-Q8_0.gguf" \
  ghcr.io/g0ldd1/ruby-gfx906:2.1.3

curl -s http://127.0.0.1:8080/v1/models
```

> [!WARNING]
> **KV offload to system RAM (1M context) is enabled via `-e G9_KV_HOST=1`** — the CLI flag `--kv-host` is rejected by the `g9-server` 2.1.3 argument parser (`unknown arg --kv-host`). For a 1M run: mount `UD-Q3_K_XL` and add `-e CTX=1048576 -e G9_KV_HOST=1`; host-RAM cost ~15.5 GB per slot (q8_0), prefill drops to ~541 tok/s (the KV cache is read over PCIe).

## License

MIT — see [LICENSE](LICENSE).
---

## Aurora · Dev & R&D Ecosystem

Part of an integrated open-source stack for local LLM inference, hardware telemetry, and resilient self-hosted infrastructure by [@stopcrim007-dot](https://github.com/stopcrim007-dot):

- **[VegaPulse](https://github.com/stopcrim007-dot/VegaPulse)** — Custom C++20/HIP inference engine for dual AMD `gfx906` (`TP=2`, `PP=2`, DFlash-2 @ `45.19 tok/s`).
- **[strata-qwen4-gfx906-ubuntu26-guide](https://github.com/stopcrim007-dot/strata-qwen4-gfx906-ubuntu26-guide)** — Official Strata Manager runbook (PR #279) & benchmarks for `Qwen4-35B-A3B` on dual MI50 (`131K–1M` context).
- **[strata-gfx906-ubuntu26-guide](https://github.com/stopcrim007-dot/strata-gfx906-ubuntu26-guide)** — Baseline runbook for `Qwen3.8-Flash-Next` (`IQ3_XXS`, DFlash2) on `gfx906` + Ubuntu 26.04.
- **[pulsedash](https://github.com/stopcrim007-dot/pulsedash)** — Real-time operational telemetry dashboard (`TTFT`, HBM2 load, active agent logs) for local LLM nodes.
- **[aurora-gateway-oss](https://github.com/stopcrim007-dot/aurora-gateway-oss)** — Hardened async Python Telegram gateway with live GPU heartbeat showcase and failover egress.
- **[auto-vps-vpn](https://github.com/stopcrim007-dot/auto-vps-vpn)** — One-command dual-stack `VLESS+REALITY` + `Hysteria 2` deployment CLI with Cloudflare Tunnel failover.

**Live Station Telemetry & R&D Inquiries:** [@aurora_devbot](https://t.me/aurora_devbot) · `info@radarlot.ru`
