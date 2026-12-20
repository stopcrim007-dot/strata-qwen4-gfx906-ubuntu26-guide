# Benchmark matrix — `ruby-2.1.3-rocm714-mtp1207-131k`

- **Дата:** 2026-12-20T12:54:20+03:00  
- **Хост:** ivan-MS-7E29 (7.0.0-48-generic)  
- **Движок:** pid 246408, `/usr/bin/pasta --config-net -t 127.0.0.1/8080-8080:8080-8080 --dns-forward 169.254.1.1 -u none -T none -U none --no-map-gw --quiet --netns /run/user/1000/netns/netns-39576f4e-df6f-11ba-786a-6b5fcaafd841 --map-guest-addr 169.254.1.2`  
- **strata_repo:** `f73230dbd` (gfx906-perf-test) `/home/ivan/ai/Strata-qwen4`  
- **guide_repo:** `605cfb9` (gfx906-perf-test) `/home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide`  
- **GPU:**
  - `00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-HX GT1 [UHD Graphics 770] [8086:4688] (rev 0c)`
  - `03:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Vega 20 [Radeon Pro VII/Radeon Instinct MI50 32GB] [1002:66a1] (rev 06)`
  - `09:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Vega 20 [Radeon Pro VII/Radeon Instinct MI50 32GB] [1002:66a1] (rev 06)`

## Параметры прогона

| Параметр | Значение |
|---|---|
| Длины контекста | 131072 |
| Замеров на длину | 5 (+1 прогрев) |
| max_tokens | 256 |
| temperature | 0.0 |
| Seed корпуса | 20261219 |
| Контекстный запас (margin) | 64 ток. |
| Лимит контекста движка (n_ctx) | — |
| Период опроса телеметрии | 1.0 с |
| Таймаут запроса | 900.0 с |
| Калибровка токенов | a=0.168000 ток/симв, b=22.0 ток |
| Модель | Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf |

## Сводка (P50 / P95)

| Длина | Prefill P50, tok/s | Prefill P95, tok/s | Decode P50, tok/s | Decode P95, tok/s | VRAM пик P50, ГБ | VRAM пик P95, ГБ | Вт·ч/1000 ток P50 | Вт·ч/1000 ток P95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 131072 | 1770.4 | 2014.1 | 124.6 | 127.2 | 31.50 | 31.50 | 330.804 | 367.054 |

## Детализация: длина 131072

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 130788 | None | 63.78 | — | — | 18 | stop | — | — | — |
| | run 1/5 | 130817 | None | 63.41 | 2063.2 | 124.3 | 18 | stop | 31.50 | 296.0 | 290.294 |
| | run 2/5 | 130735 | None | 71.92 | 1817.7 | 127.6 | 18 | stop | 31.50 | 286.0 | 318.042 |
| | run 3/5 | 130976 | None | 83.16 | 1574.9 | 124.6 | 18 | stop | 31.50 | 287.6 | 369.725 |
| | run 4/5 | 130713 | None | 77.11 | 1695.1 | 125.7 | 18 | stop | 31.50 | 298.9 | 356.373 |
| | run 5/5 | 130354 | None | 73.63 | 1770.4 | 121.0 | 18 | stop | 31.50 | 290.6 | 330.804 |

## Методика

- Каждый замер — уникальный детерминированный промпт (seed), чтобы исключить попадание в KV-prefix-кэш;
  контроль: `cached_tokens` в usage (должен быть ~0).
- Prefill (client) = prompt_tokens / TTFT; Decode (client) = (completion_tokens − 1) / (t_last − t_first).
- Server-timings (prompt_ms/predicted_ms) — наземный стандарт из ответа Strata; приводится как кросс-чек.
- VRAM: пик `/sys/class/drm/card*/device/mem_info_vram_used` в окне запроса; ГБ = 10^9 байт.
- Мощность: rocm-smi --showpower (podman exec), fallback sysfs power1_input;
  Вт·ч/1000 ток = (ср.Вт × длительность/3600) × 1000 / completion_tokens.
- Промпт = корпус + инструкция; целевая длина контекста = length − max_tokens − margin.
