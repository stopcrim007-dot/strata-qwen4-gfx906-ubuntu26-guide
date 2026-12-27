[English](README.md) | **Русский**

![STRATA & RUBY · QWEN4-35B-A3B](docs/assets/banner.svg)

# Локальная ИИ-станция на 2× AMD Radeon Instinct MI50 16 ГБ (`gfx906`, перешитый BIOS) + Ubuntu 26.04: Qwen4-35B-A3B, нативный MTP, GPU-зрение

[![Featured in Strata Manager Docs](https://img.shields.io/badge/Featured_in-Strata_Manager_Docs-1f6feb.svg)](https://strata-manager.cosfoc.com/docs/community-gfx906.en)
[![Upstream PR #279](https://img.shields.io/badge/Upstream_PR-%23279-1f6feb.svg)](https://github.com/hongfaqiu/strata-manager/pull/279)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Telegram: @aurora_devbot](https://img.shields.io/badge/Telegram-@aurora__devbot-2CA5E0)](https://t.me/aurora_devbot)
![ROCm 6.0.2](https://img.shields.io/badge/ROCm-6.0.2-990000.svg)
![GPU 2x MI50 gfx906](https://img.shields.io/badge/GPU-2x_MI50_gfx906-760902.svg)
![Ubuntu 26.04](https://img.shields.io/badge/Ubuntu-26.04-E95420.svg?logo=ubuntu&logoColor=white)

> **Подробный разбор архитектуры и замеров на Хабре:** [Часть 1 — 32 ГБ HBM2 за 32 тыс. ₽: Strata и Qwen4-35B-A3B на 131K](https://habr.com/ru/articles/1118624/) · [Часть 2 — Тюнинг wave64, 256K в HBM2 и переход на Ruby 2.1.3 (137–148 ток/с, контекст 1M)](https://habr.com/ru/articles/1122692/)

Практическое руководство по запуску стека **Strata** (собственная сборка под `gfx906`) с моделью **Qwen4-35B-A3B (UD-Q4_K_XL)**, **нативным MTP-драфтером**, **GPU-энкодером зрения**, **Strata Manager**, **Hermes Agent** и **Hermes Desktop** на связке из двух AMD Radeon Instinct MI50 16 ГБ (`gfx906` / Vega 20, перешитый BIOS, лимит 190 Вт) под управлением Ubuntu 26.04.

**Покрыты два инференс-стека для этой связки 2× MI50:** ① **Strata** (ROCm 6.0.2, `gfx906`-патч с wave64 `R=2`) — продакшн-стандарт с серверной телеметрией; ② **Ruby 2.1.3** (ROCm 7.14 + MTP-1207) — **137–148 tok/s** decode, до **1M контекста** (KV-оффлоад в RAM). Полное сравнение движков: [results/ARTICLE_BENCHMARKS.md](results/ARTICLE_BENCHMARKS.md).

> [!IMPORTANT]
> **Признание в апстриме:** Это руководство включено в официальную документацию **Strata Manager** ([English](https://strata-manager.cosfoc.com/docs/community-gfx906.en) | [简体中文](https://strata-manager.cosfoc.com/docs/community-gfx906)) в рамках [PR #279](https://github.com/hongfaqiu/strata-manager/pull/279). Замеры телеметрии (150 циклов генерации) и описанные ограничения рантайма легли в основу последующих улучшений поддержки Qwen4 в кодовой базе проекта: [PR #282](https://github.com/hongfaqiu/strata-manager/pull/282) (распознавание Qwen4 в настройках drafting) и [PR #283](https://github.com/hongfaqiu/strata-manager/pull/283) (добавление квантований IQ2/IQ3 в каталог).

> [!NOTE]
> **Проверено на реальном железе:** 5 декабря 2026 г. 150 генераций в телеметрии Strata Manager: decode P50 **63,0** / P95 **85,2** tok/s, контекст **131 072**, 100% экспертов резидентно в VRAM (нулевой своп по PCIe).

Репозиторий — преемник гайда [strata-gfx906-ubuntu26-guide](https://github.com/stopcrim007-dot/strata-gfx906-ubuntu26-guide) (Qwen3.8-Flash-Next IQ3_XXS + DFlash2 + CPU-зрение). Хост-часть (Ubuntu 26.04, контейнер Distrobox с ROCm 6.0.2) идентична; модель, драфтер, энкодер зрения и флаги запуска — новые.

---

## Что нового по сравнению со старым гайдом

| Параметр | Старый гайд (Qwen3.8-Flash-Next) | Этот гайд (Qwen4-35B-A3B) |
| :--- | :--- | :--- |
| Модель / квантование | Qwen3.8-Flash-Next IQ3_XXS (~71 ГБ) | Qwen4-35B-A3B UD-Q4_K_XL (~36 ГБ) |
| Эксперты в VRAM | 15 251 / 24 576 (88–94%, своп по PCIe) | **10 240 / 10 240 (100%, 0 MiB/s)** |
| Драфтер | DFlash2 (внешний пак, `--spec 6`) | **Нативный MTP** (IQ4_NL-пак, `--spec 4 --spec-min-p 0.5`) |
| Энкодер зрения | CPU AVX2 (`strata-vision`) | **GPU HIP** (`strata-vision-hip`) |
| Decode P50 / P95 | 33,1 / 48,6 tok/s (5 137 генераций) | **63,0 / 85,2** tok/s (150 генераций) |
| Prefill P50 | 181,4 tok/s | **519,2** tok/s |
| Контекст | 64K | **131 072** |
| Занято HBM2 | ~31,2 ГБ | **~26,6 ГиБ** (13,9 + 12,7 ГиБ) |
| Обёртка движка | Инъектирует флаги, фильтрует `--mtp` | Не трогает модельные флаги (все в `config.json` Manager); задаёт gfx906 runtime-тюнинг (Замер №3) |
| Клон Strata | `~/ai/Strata` | Отдельный `~/ai/Strata-qwen4` (v0.2.27+) |

---

## Архитектура и железо

* **Хост-ОС:** Ubuntu 26.04 LTS
* **Железо:** 2× AMD Radeon Instinct MI50 16 ГБ (`gfx906` / Vega 20, перешитый BIOS, лимит 190 Вт — 32 ГБ HBM2 суммарно), CPU Intel Core i7-13700HX (инженерный образец), 64 ГБ DDR4-2400, материнская плата MSI PRO B760-P DDR4 II
* **Вычислительный стек:** ROCm 6.0.2, изолированный внутри контейнера Distrobox с Ubuntu 22.04
* **Стек инференса:** Strata (сборка из исходников под `gfx906`) + Strata Manager + Hermes Agent & Hermes Desktop

### Почему выбрана такая схема?
ROCm 6.0.2 официально требует Ubuntu 22.04, а готовые релизы Strata не содержат ядер под `gfx906` — отсюда контейнер и ручная сборка. В отличие от старого стека, Qwen4-35B-A3B UD-Q4_K_XL **целиком помещается** в 32 ГБ HBM2 вместе с KV-кэшем на 131K контекста (квантование `--kv q4_0`): все 10 240 экспертов резидентны, свопа по PCIe нет. Нативный MTP-драфтер заменяет внешний DFlash2, а энкодер зрения переехал с CPU на GPU.

---

## Системные требования

* **Место на диске:** ~10 ГБ под контейнер Ubuntu 22.04 + ROCm и **~64 ГБ** под новый стек (38 ГБ загрузок + ~24 ГБ `trunk40` + ~1,5 ГБ паков). При миграции со старого гайда можно освободить ~72 ГБ, удалив `~/ai/Strata-data/models/IQ3_XXS`.
* **Процессор:** x86_64 с поддержкой AVX2.
* **Видеокарты:** 2× AMD Radeon Instinct MI50 16 ГБ (`gfx906`); подойдёт любая карта Vega 20 (`gfx906`): Radeon Pro VII, Radeon VII, Instinct MI50/MI60.

> [!NOTE]
> Все команды ниже выполняются **из корня этого репозитория** (скрипты лежат в `scripts/`, патч — в `patches/`), если не указано иное.

---

## Пошаговая установка

### Этап 0. Подготовка хоста (Ubuntu 26.04)

> [!WARNING]
> **ROCm на хост не ставится** — он живёт исключительно внутри контейнера.

Если пакеты ROCm ранее были установлены на хост, удалите их:

```bash
sudo apt purge -y 'rocm*' 'hip*' 'hsa*' 'amdgpu*'
sudo rm -f /etc/apt/sources.list.d/rocm.list /etc/apt/sources.list.d/amdgpu.list
```

Установите базовые пакеты и инструменты контейнеризации на хосте:

```bash
sudo apt update
sudo apt install -y git curl wget cmake ninja-build g++ python3-venv python3-pip \
  python3-regex python3-jinja2 podman distrobox nodejs npm nvtop
```

---

### Этап 1. Контейнер Ubuntu 22.04 с ROCm 6.0.2

> [!NOTE]
> `distrobox` поверх `podman` по умолчанию пробрасывает устройства `/dev/kfd` и `/dev/dri` внутрь контейнера (`label=disable`, `apparmor=unconfined`, `unmask=all`). Дополнительные флаги не требуются.

На **хосте** создайте контейнер и войдите в него:

```bash
distrobox create --name rocm6-ubuntu22 --image docker.io/library/ubuntu:22.04
distrobox enter rocm6-ubuntu22
```

**Внутри контейнера** установите ROCm 6.0.2 и HIP SDK:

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

# Проверка: контейнер видит обе видеокарты как gfx906
rocminfo | grep -E "gfx906"
```

> [!TIP]
> Если контейнер `rocm6-ubuntu22` уже построен по старому гайду — пропустите этапы 0–1 и продолжите с этапа 2 (но клонируйте Strata **отдельно**, в `~/ai/Strata-qwen4`).

---

### Этап 2. Клон Strata и сборка под `gfx906`

На **хосте**:

```bash
mkdir -p "$HOME/ai"
git clone https://github.com/Niko1221/Strata.git "$HOME/ai/Strata-qwen4"
```

Примените патч из этого репозитория (6 файлов — обязательно для `gfx906`):

```bash
git -C "$HOME/ai/Strata-qwen4" apply "$PWD/patches/gfx906-qwen4-build.patch"
```

| Файл | Что делает | Зачем |
| :--- | :--- | :--- |
| `engine/include/strata/kernels/kv_fp8.hpp` | `+ #include <hip/hip_runtime.h>` | компиляция под HIP |
| `engine/include/strata/platform/hip_compat/strata_hip.h` | +4 соответствия `cuda*` → `hip*` (P2P, PCI bus) | API P2P под HIP |
| `engine/src/inkling2/CMakeLists.txt` | пропуск подкаталога `cuda/` при `STRATA_HIP_GFX906=ON` | CUDA-подграф не компилируется для gfx906 |
| `terminal/tools/vision/own/cpu_caps.h` | `c.f16c = 1;` | FP16-конверсии в энкодере зрения |
| `terminal/tools/vision/own/vit_gpu.cu` | `#define HIPBLAS_V2 1` | hipBLASLt v2 API |
| `engine/src/kernels/cuda/native_mmvq.cu` | runtime-диспетчер `STRATA_MMVQ_WAVE_R` (wave64-ядро: 1/2/4 строки на поток, tail-guarded) | развёртка wave64 R=2 — оптимум Decode Замера №3; R=4 не даёт прибавки |

**Внутри контейнера** (`distrobox enter rocm6-ubuntu22`):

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

Отличия от старого гайда: `STRATA_ENABLE_CUDA=ON` (CUDA-бэкенд компилируется через hipify под gfx906) и явный `--target`.

> [!WARNING]
> Не запускайте полную сборку `cmake --build build-hip` без `--target`: на проверенной машине она падает на линковке тест-бинарника `native_moe_gated_test`. Целевых бинарников `strata` и `strata-device` достаточно.

Выйдите из контейнера (`exit`).

---

### Этап 3. GPU-энкодер зрения (`strata-vision-hip`)

**Внутри контейнера** (патч этапа 2 уже применён):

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

Выйдите из контейнера (`exit`).

---

### Этап 4. Скачивание модели (~38 ГБ)

На **хосте**:

```bash
HF_ENDPOINT="https://huggingface.co"
# Зеркало при проблемах с доступом к Hugging Face:
# HF_ENDPOINT="https://hf-mirror.com"

D="$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL"
mkdir -p "$D"
B="$HF_ENDPOINT/unsloth/Qwen4-35B-A3B-GGUF/resolve/main"

curl -L --fail -C - -o "$D/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf" "$B/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
curl -L --fail -C - -o "$D/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf" "$B/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf"
curl -L --fail -C - -o "$D/mtp-Qwen4-35B-A3B-Q8_0.gguf"                  "$B/MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf"
curl -L --fail -C - -o "$D/mmproj-F16.gguf"                              "$B/mmproj-F16.gguf"

# Проверка контрольных сумм:
( cd "$D" && sha256sum -c <<'EOF'
c70ce391c1a6bb464837e52c5c5648292cb48b7ab38fb01b2238ed0676b97cb8  Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf
419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4  Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf
397b01d27efe1fc0f3f53bafb33f9d4f065cb1c22d7e4b5d042823e03b571f89  mtp-Qwen4-35B-A3B-Q8_0.gguf
3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6  mmproj-F16.gguf
EOF
)
```

Назначение файлов:

| Файл | Размер | Роль |
| :--- | :--- | :--- |
| шард 1 | ~23,0 ГиБ | Исходник для сплита `trunk40`; **архивируем после проверки** |
| шард 2 | ~10,7 ГиБ | `--ple-gguf` — **нужен при каждом запуске** |
| MTP-сайдкар | ~1,9 ГиБ | Исходник пака MTP-драфтера |
| `mmproj-F16.gguf` | ~858 МиБ | Веса vision-энкодера |

---

### Этап 5. Подготовка паков

Сначала виртуальное окружение (утилиты требуют `numpy`; в системном `python3` его нет):

```bash
rm -rf "$HOME/ai/Strata-qwen4/terminal/.venv"
python3 -m venv --system-site-packages "$HOME/ai/Strata-qwen4/terminal/.venv"
"$HOME/ai/Strata-qwen4/terminal/.venv/bin/pip" install numpy
```

Далее — на **хосте**. Переменные для краткости:

```bash
V="$HOME/ai/Strata-qwen4/terminal/.venv/bin/python"
T="$HOME/ai/Strata-qwen4/terminal/tools"
D="$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL"
```

#### 5.1 Сплит `trunk40` (отсечение MTP-блока)

Шард 1 содержит 41 блок: `blk.0..39` — сама модель, `blk.40` — MTP-драфтер. `iq_pack.py` шард с MTP-блоком отвергает, поэтому сначала сплитим:

```bash
"$V" "$T/qwen4_split_gguf.py" \
  --gguf "$D/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf" \
  --out  "$D/Qwen4-35B-A3B-UD-Q4_K_XL-trunk40.gguf"
```

Результат — ~22,5 ГиБ. Сплит побайтовый (квантованные ряды самодостаточны), без переквантования; `blk.40.*` и n-gram-эмбеддинги отбрасываются.

#### 5.2 Основной пак (`.strata`)

```bash
"$V" "$T/iq_pack.py" \
  --gguf "$D/Qwen4-35B-A3B-UD-Q4_K_XL-trunk40.gguf" \
  --out  "$HOME/ai/Strata-data/packs/qwen4-35b-a3b-q4_k_xl" \
  --compat-bf16
```

> [!IMPORTANT]
> `--compat-bf16` **обязателен**: у Unsloth-сборки 302 служебных тензора (`hc_attn_down`, `ssm_beta`, `ssm_alpha`, …) в Q8_0, а движку нужен BF16. Флаг округляет до nearest-even и пишет `compat-bf16.json` в пак.

`iq_pack.py` также экспортирует токенизатор в `packs/.../tokenizer/` (из GGUF + чат-шаблон) — отдельно скачивать не нужно.

#### 5.3 Пак MTP-драфтера (runtime)

```bash
"$V" "$T/qwen4_mtp_rt.py" \
  --gguf "$D/mtp-Qwen4-35B-A3B-Q8_0.gguf" \
  --out  "$HOME/ai/Strata-data/packs/qwen4-35b-a3b-mtp"
```

Эксперты по умолчанию кладутся в IQ4_NL (малый footprint в VRAM). Результат: `experts.bin` ~432 МиБ + `dense.bin` ~65 МиБ.

#### 5.4 Expert-profile

```bash
python3 scripts/make-expert-profile.py \
  "$HOME/ai/Strata-data/packs/qwen4-35b-a3b-q4_k_xl/expert-profile-40x256.bin"
```

Формат: заголовок `STRP` (24 байта: версия, 40 слоёв, 256 экспертов, 10 240 пар) + 10 240 пар `<HH` (uint16 слой, uint16 эксперт) = **40 984 байта**. Нейтральный профиль покрывает все пары 40×256 — именно он обеспечивает 100% резидентность экспертов.

> [!WARNING]
> Не используйте upstream-утилиту `tools/qwen4_neutral_profile.py`: она принимает путь **позиционно** (флаг `--out` создаст мусорный файл с именем `--out`), а её текущая версия дописывает таблицу ранжирования (81 944 байта), которая побайтово отличается от проверенного профиля.

---

### Этап 6. Обёртки движка

```bash
E="$HOME/ai/Strata-qwen4/terminal/engine"
cp scripts/strata-wrapper.sh            "$E/strata"
cp scripts/strata-vision-hip-wrapper.sh "$E/strata-vision-hip"
chmod +x "$E/strata" "$E/strata-vision-hip"
```

Обёртки минималистичны: заходят в Distrobox и запускают `strata.bin` / `strata-vision-hip.bin` с `LD_LIBRARY_PATH=/opt/rocm-6.0.2/lib`. **Все модельные флаги — в `config.json` карточки Strata Manager** (этап 7); обёртка их не инъектирует и не фильтрует. Движковая обёртка дополнительно экспортирует gfx906 runtime-тюнинг — «рабочий стандарт» Замера №3 (см. [`results/ARTICLE_BENCHMARKS.md`](results/ARTICLE_BENCHMARKS.md)); каждая переменная переопределяется экспортом в environ без правки файла:

| Переменная | Значение | Роль |
| :--- | :--- | :--- |
| `STRATA_MMVQ_WAVE_R` | `2` | Мультилейновая GEMV-верификация wave64-ядра (runtime-диспетчер добавлен патчем). R=2 — оптимум: R=4 не даёт прибавки Decode (атрибуция 3A/3B, draft-accept идентичен 69,2%) |
| `STRATA_PF_FUSED` | `1` | Слитный путь prefill |
| `STRATA_HIP_PROMPT_F16` | `1` | FP16-обработка промпта |
| `STRATA_SH_STREAM` | `0` | Shared-memory stream выключен (оптимум при R=2) |
| `STRATA_EXP_MODE` | не задана | Нативный layout gfx906 (режим 7); override в режим 8 понижал draft-accept MTP |
| `STRATA_SPLIT_OWN` | не задана | Анти-паттерн #2461 при 100% резидентности в HBM2 |

> [!WARNING]
> **Не трогайте:** `STRATA_MMVQ_WAVE_R=4` (нет выигрыша в Decode), `STRATA_EXP_MODE=8` (падает draft-accept), `STRATA_SH_STREAM=1` (субоптимально при R=2), `STRATA_SPLIT_OWN=1` (анти-паттерн #2461).

> [!WARNING]
> Не переиспользуйте обёртку из старого гайда: она вырезает `--mtp` из аргументов (нативный MTP молча отключается) и инъектирует флаги DFlash2. CPU-энкодер `strata-vision` из старого стека здесь не нужен — зрение работает на GPU.

---

### Этап 7. Strata Manager и карточка модели

```bash
# 1. Свежий .deb Strata Manager (как в старом гайде):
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

# 2. Регистрация установки в ~/.config/strata/settings.json (merge, без перезаписи):
python3 scripts/write-manager-settings.py

# 3. Материализация конфига карточки (__HOME__ подставляется автоматически):
python3 scripts/materialize-config.py --out "$HOME/ai/qwen4-card-config.json"
```

Затем в Strata Manager: добавьте директорию установки `~/ai/Strata-qwen4/terminal`, создайте локальную карточку `qwen4-35b-a3b-ud-q4_k_xl` и примените материализованный конфиг (Manager хранит конфиги карточек в `~/.local/share/io.strata.manager/imports/<id>/config.json`).

Ключевые флаги карточки (их генерирует `materialize-config.py`):

| Флаг | Значение | Зачем |
| :--- | :--- | :--- |
| `--expert-cache auto` | — | авто-управление кэшем экспертов |
| `--spec 4` | 4 draft-токена | нативный MTP (у DFlash2 было `--spec 6`) |
| `--spec-min-p 0.5` | 0,5 | минимальная вероятность принятия draft-токена |
| `--prefill auto` | — | авторазбиение prefill |
| `--max-context 131072` | 131 072 | **задаётся явно** (см. ниже) |
| `--kv q4_0` | — | квантование KV-кэша — что позволяет 131K уместиться в 32 ГБ |
| `--vision` | — | подключение GPU-энкодера зрения |
| `gpu` | `[0, 1]` (массив) | **не строка `"0,1"`** (см. ниже) |

Три инварианта конфига, которые `materialize-config.py` проверяет ассертами:

1. **`gpu` — массив** `[0, 1]`. Со строкой `"0,1"` активируется только GPU[0].
2. **`args` и `args_written` совпадают.** Сервер читает `args_written`.
3. **`--max-context` задан явно.** Без него движок на первом запуске режет контекст до 32 768.

> [!WARNING]
> **Никогда не нажимайте «Repair» или «Обновить движок» в Strata Manager.** Панель перезапишет обёртку `engine/strata` стандартным бинарником без поддержки `gfx906`. Скомпилированный бинарник безопасно лежит как `engine/strata.bin` — восстановите обёртку из этапа 6, если это произошло.

---

### Этап 8. Hermes Agent и Hermes Desktop

#### 8.1 Установка Hermes Agent

```bash
wget -qO - https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh | bash
```

#### 8.2 Подключение к локальному серверу Strata

Создайте `~/.hermes/config.yaml` (если файл уже существует — **не перезаписывайте его целиком**, добавьте или отредактируйте только блок `model:`):

```yaml
model:
  provider: custom
  default: qwen4-35b-a3b-ud-q4_k_xl
  base_url: http://127.0.0.1:8080/v1
  api_key: strata
```

#### 8.3 Установка `pnpm` (и опциональные зеркала)

```bash
sudo npm install -g pnpm
```

*(Опционально)* При медленной загрузке пакетов npm/Electron можно настроить зеркала:

```bash
mkdir -p "$HOME/.config/pnpm" "$HOME/.hermes/hermes-agent"
printf 'registry=https://registry.npmmirror.com\nelectron_mirror=https://npmmirror.com/mirrors/electron/\nelectron_builder_binaries_mirror=https://npmmirror.com/mirrors/electron-builder-binaries/\n' | \
  tee "$HOME/.npmrc" "$HOME/.hermes/hermes-agent/.npmrc" "$HOME/.config/pnpm/rc" > /dev/null
```

#### 8.4 Сборка Hermes Desktop и отвязанный ярлык

В Ubuntu 26.04 Electron требует флаг `--no-sandbox`, а интерактивная оболочка внутри Desktop требует отвязки от управляющего терминала (`setsid -f`, иначе процесс получит `SIGTTIN`):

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

### Этап 9. Запуск и проверки

1. **Порт 8080 эксклюзивен.** Старая и новая карточки не могут работать одновременно — перед запуском `ss -ltnp | grep 8080` должен ничего не выводить.
2. Strata Manager → карточка `qwen4-35b-a3b-ud-q4_k_xl` → **«Запустить»**. Ожидаемое потребление VRAM: ~13,9 ГиБ на карте 0 и ~12,7 ГиБ на карте 1.
3. Запустите **Hermes Desktop** (или встроенный чат во вкладке «Беседа» в Manager).

Команды проверки:

```bash
ss -ltnp | grep 8080                                     # должен слушать serve.server
curl -s http://127.0.0.1:8080/v1/models                  # qwen4-35b-a3b-ud-q4_k_xl, max_model_len 131072
distrobox ls                                             # rocm6-ubuntu22 в статусе Up
distrobox enter rocm6-ubuntu22 -- rocminfo | grep gfx906 # обе видеокарты видны

# VRAM (rocm-smi --showmemuse на gfx906 не работает):
cat /sys/class/drm/card*/device/mem_info_vram_used
cat /sys/class/drm/card*/device/mem_info_vram_total
```

### Запуск с контекстом 256K (UD-Q3_K_XL)

Стандартная карточка — Q4_K_XL @ 131K. Режим 256K поднимается на UD-Q3_K_XL (веса ~19,6 ГБ против ~24,7 ГБ): тот же пайплайн паков (этапы 4–5), но в папке квантования `UD-Q3_K_XL`; в конфиге карточки меняются только пути к модели и `--max-context 262144` (`--kv q4_0` и MTP-пак — без изменений). Замерено (Замер №4, «тихий движок»): prefill P50 1305,5 tok/s на 256K, decode 56,0 tok/s, **VRAM пик 28,02 ГБ**.

---

## Измеренная производительность

Источник: телеметрия Strata Manager (`analytics_runs`), реальные агентские сессии.

<!-- Placeholder скриншота бенчмарка — раскомментировать, когда картинка будет добавлена:
![Телеметрия Strata Manager — Qwen4-35B-A3B: перцентили decode и резидентность VRAM](assets/benchmark-qwen4.png)
-->

| Метрика | Старый стек (Qwen3.8, 5 137 генераций) | Новый стек (Qwen4, 150 генераций) |
| :--- | :--- | :--- |
| Decode P50 | 33,1 tok/s | **63,0 tok/s** |
| Decode P95 | 48,6 tok/s | **85,2 tok/s** |
| Decode max | 60,5 tok/s | **103,1 tok/s** |
| Decode mean | 34,7 tok/s | **65,1 tok/s** |
| Prefill P50 | 181,4 tok/s | **519,2 tok/s** |
| Prefill P95 | 426,3 tok/s | **1 145,6 tok/s** |
| Prefill max | 499,5 tok/s | **1 293,6 tok/s** |
| Резидентность экспертов | 88–94% (своп по PCIe) | **100%** |
| Занято HBM2 | ~31,2 ГБ | **~26,6 ГиБ** |
| Контекст | 64K | **131 072** |

MTP: 70,5% принятых draft-токенов на выборке из 183 токенов (сессия кодогенерации) — малая выборка, оценивайте как порядок величины.

---

## Известные ограничения и Troubleshooting

1. **Порт 8080 эксклюзивен.** Если Manager сообщает о занятом порте, проверьте зависшие процессы: `ss -ltnp | grep 8080`.
2. **Не переиспользуйте старую обёртку** (`~/ai/Strata/terminal/engine/strata`): она фильтрует `--mtp` и инъектирует DFlash2 — нативный MTP молча отключится.
3. **Полная сборка падает** на тест-бинарнике `native_moe_gated_test` (линковка под gfx906) — собирайте только `--target strata strata-device`.
4. **`iq_pack.py` без `--compat-bf16`** падает с ошибкой про BF16 на 302 служебных тензорах.
5. **Без явного `--max-context`** движок на первом запуске режет контекст до 32 768.
6. **Запуск Strata Manager не загружает модель в VRAM автоматически.** Запуск самого менеджера оставляет карточку в lazy-состоянии: `strata.bin` поднимается либо кнопкой **Start** («Запустить») на карточке в GUI, либо первым запросом на `/v1/chat/completions` (сервер стартует с `--lazy`). Дождитесь загрузки движка перед замерами и первой агентской сессией.
7. **`gpu: "0,1"` строкой** — активируется только GPU[0]; нужен массив `[0, 1]`.
8. **`args` ≠ `args_written`** — сервер читает `args_written`; при ручном редактировании конфига правьте оба.
9. **`tools/qwen4_neutral_profile.py`** — путь позиционный (`--out` создаст мусорный файл), а выход (81 944 B) отличается от проверенного профиля; используйте `scripts/make-expert-profile.py`.
10. **В системном `python3` нет numpy** — все утилиты из `terminal/tools/` запускайте через `terminal/.venv/bin/python`.
11. **«Repair» / «Обновить движок» в Manager** перезаписывает обёртку — см. этап 7.
12. **`rocm-smi --showmemuse` на gfx906 не работает** (`Memory Activity: N/A`) — читайте `/sys/class/drm/card*/device/mem_info_vram_used`.
13. **Диск:** после проверки `trunk40` шард 1 (~23 ГиБ) можно заархивировать; шард 2 нужен при каждом запуске (`--ple-gguf`).

---

## Структура репозитория

```
├── README.md                        # English
├── README.ru.md                     # Русский (этот файл)
├── LICENSE                          # MIT
├── patches/
│   └── gfx906-qwen4-build.patch     # 6 патчей сборки Strata под gfx906 (этап 2; включая wave64 R=2)
├── results/
│   ├── ARTICLE_BENCHMARKS.md         # все замеры: Strata, Ruby 2.1.3, лестница контекста, 1M
│   └── ruby-*.md / ruby-*.json       # артефакты замеров (P50/P95, VRAM, мощность)
└── scripts/
    ├── strata-wrapper.sh            # обёртка движка (этап 6)
    ├── strata-vision-hip-wrapper.sh # обёртка vision-энкодера (этап 6)
    ├── bench-gfx906-matrix.py          # harness замеров (артефакты results/)
    ├── make-expert-profile.py       # expert-profile 40×256, ровно 40 984 B (этап 5.4)
    ├── qwen4-card-config.json       # шаблон конфига карточки (плейсхолдер __HOME__)
    ├── materialize-config.py        # материализация конфига + 3 инварианта (этап 7)
    ├── write-manager-settings.py    # merge в ~/.config/strata/settings.json (этап 7)
    └── launch-desktop.sh            # запуск Hermes Desktop (этап 8)
```

---

## Сравнение с Ruby 2.1.3 (ROCm 7.14 + MTP 1207)

Основной стек гайда — **Strata** (ROCm 6.0.2, wave64 R=2): рабочий стандарт продакшна — стабильность, серверная телеметрия (`timings`, draft-accept), задокументированный runtime-конфиг, контекст 131K–256K. **Ruby 2.1.3** (`g9-server`, ROCm 7.14 nightly gfx906, новая голова MTP-1207 `mtp-Qwen4-35B-A3B-1207-Q8_0.gguf`) — референс следующего шага gfx906-производительности: **2,1–2,2× decode** и **+22–72% prefill** на тех же весах, контекст **16K–1M**. Полный отчёт, методика и артефакты: [`results/ARTICLE_BENCHMARKS.md`](results/ARTICLE_BENCHMARKS.md).

Все замеры (P50; одинаковые веса, корпус seed 20261219, harness, протокол «тихий движок»):

| Длина | Движок | Веса | KV | Prefill, tok/s | Decode, tok/s | VRAM пик, ГБ | Примечание |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| 16K | Strata 6.0.2 | Q4_K_XL | HBM2 q4_0 | 1215,7 | 64,9 | 28,49 | серверная телеметрия |
| 16K | Ruby 2.1.3 | Q4_K_XL | HBM2 q8_0 | **2094,3** | **137,2** | 29,43 | +72,3% / +111,4% |
| 131K | Strata 6.0.2 | Q4_K_XL | HBM2 q4_0 | 1454,7 | 57,5 | 28,50 |  |
| 131K | Ruby 2.1.3 | Q4_K_XL | HBM2 q8_0 | **1770,4** | **124,6** | 31,50 | +21,7% / +116,7% |
| 256K | Strata 6.0.2 | Q3_K_XL | HBM2 q4_0 | 1305,5 | 56,0 | 28,02 | макс. контекст Strata |
| 315K | Ruby 2.1.3 | Q4_K_XL | HBM2 q8_0 | 1362,5 | 96,9 | 31,85 | потолок Q4 в HBM2: 325 632 |
| 500K | Ruby 2.1.3 | Q3_K_XL | HBM2 q8_0 | 1806,5 | 72,3 | 30,31 | потолок Q3 в HBM2: 634 880 |
| 980K | Ruby 2.1.3 | Q3_K_XL | **DDR4** | 541,0 | 73,7 | 23,57 | KV→RAM 15,5 ГБ/слот; потолок 1 048 576 |

Для тех, кому не нужен GUI Strata Manager — один podman-контейнер, без Distrobox и сборки (образ содержит ядра gfx906 под ROCm 7.14 nightly). Порт 8080 эксклюзивен: сначала остановите карточку Strata (этап 9, правило 1).

```bash
# MTP-1207 head — положите рядом с шардами модели (sha256 da9dd83a…265, ~873 МиБ):
D="$HOME/ai/Strata-data/models/Qwen4-35B-A3B-UD-Q4_K_XL"
curl -L --fail -C - -o "$D/mtp-Qwen4-35B-A3B-1207-Q8_0.gguf" \
  "https://huggingface.co/Goldd1/Qwen4-35B-A3B-MTP-GGUF/resolve/main/mtp-Qwen4-35B-A3B-1207-Q8_0.gguf"

# Запуск (Q4_K_XL @ 131K):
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
> **Вынос KV-кэша в системную RAM (контекст 1M) включается через `-e G9_KV_HOST=1`** — CLI-флаг `--kv-host` отклоняется парсером аргументов `g9-server` 2.1.3 (`unknown arg --kv-host`). Для 1M: смонтируйте `UD-Q3_K_XL` и добавьте `-e CTX=1048576 -e G9_KV_HOST=1`; расход host-RAM ~15,5 ГБ на слот (q8_0), prefill падает до ~541 tok/s (KV читается по PCIe).

## Лицензия

MIT — см. [LICENSE](LICENSE).
---

## Экосистема Aurora · Dev & R&D

Проект входит в единый стек инструментов для локального инференса LLM, телеметрии оборудования и отказоустойчивой инфраструктуры от [@stopcrim007-dot](https://github.com/stopcrim007-dot):

- **[VegaPulse](https://github.com/stopcrim007-dot/VegaPulse)** — кастомный C++20/HIP движок инференса для двух AMD `gfx906` (`TP=2`, `PP=2`, DFlash-2 на `45.19 tok/s`).
- **[strata-qwen4-gfx906-ubuntu26-guide](https://github.com/stopcrim007-dot/strata-qwen4-gfx906-ubuntu26-guide)** — официальный гайд в документации Strata Manager (PR #279) и бенчмарки `Qwen4-35B-A3B` на двух MI50 (контекст `131K–1M`).
- **[strata-gfx906-ubuntu26-guide](https://github.com/stopcrim007-dot/strata-gfx906-ubuntu26-guide)** — базовое руководство по запуску `Qwen3.8-Flash-Next` (`IQ3_XXS`, DFlash2) на `gfx906` и Ubuntu 26.04.
- **[pulsedash](https://github.com/stopcrim007-dot/pulsedash)** — операционный дашборд телеметрии (`TTFT`, загрузка HBM2, логи агентов) для локальных LLM-узлов.
- **[aurora-gateway-oss](https://github.com/stopcrim007-dot/aurora-gateway-oss)** — отказоустойчивый асинхронный Telegram-шлюз на Python с витриной GPU-телеметрии и админ-панелью.
- **[auto-vps-vpn](https://github.com/stopcrim007-dot/auto-vps-vpn)** — CLI-утилита развёртывания dual-stack шлюза (`VLESS+REALITY` + `Hysteria 2`) с резервированием через Cloudflare Tunnel.

**Живая телеметрия станции и запросы на R&D:** [@aurora_devbot](https://t.me/aurora_devbot) · `info@radarlot.ru`
