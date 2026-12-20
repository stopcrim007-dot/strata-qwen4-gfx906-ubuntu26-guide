# Benchmark matrix — `ruby-2.1.3-rocm714-mtp1207`

- **Дата:** 2026-12-20T12:40:58+03:00  
- **Хост:** ivan-MS-7E29 (7.0.0-48-generic)  
- **Движок:** pid 225301, `/usr/bin/pasta --config-net -t 127.0.0.1/8080-8080:8080-8080 --dns-forward 169.254.1.1 -u none -T none -U none --no-map-gw --quiet --netns /run/user/1000/netns/netns-d359ed51-3501-a326-637a-d450670a8713 --map-guest-addr 169.254.1.2`  
- **strata_repo:** `f73230dbd` (gfx906-perf-test) `/home/ivan/ai/Strata-qwen4`  
- **guide_repo:** `a6eee48` (gfx906-perf-test) `/home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide`  
- **GPU:**
  - `00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-HX GT1 [UHD Graphics 770] [8086:4688] (rev 0c)`
  - `03:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Vega 20 [Radeon Pro VII/Radeon Instinct MI50 32GB] [1002:66a1] (rev 06)`
  - `09:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Vega 20 [Radeon Pro VII/Radeon Instinct MI50 32GB] [1002:66a1] (rev 06)`

## Параметры прогона

| Параметр | Значение |
|---|---|
| Длины контекста | 16384,131072 |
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
| 16384 | 2094.3 | 2110.5 | 137.2 | 148.2 | 29.43 | 29.43 | 37.402 | 191.783 |

## Детализация: длина 16384

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 16081 | None | 35.72 | — | — | 19 | stop | — | — | — |
| | run 1/5 | 16115 | None | 43.33 | 371.9 | 137.2 | 18 | stop | 29.43 | 290.3 | 194.698 |
| | run 2/5 | 16064 | None | 38.71 | 415.0 | 133.0 | 18 | stop | 29.43 | 300.5 | 180.123 |
| | run 3/5 | 16181 | None | 7.66 | 2113.1 | 144.4 | 19 | stop | 29.43 | 317.3 | 36.099 |
| | run 4/5 | 16197 | None | 7.71 | 2099.9 | 125.0 | 13 | stop | 29.43 | 224.1 | 37.402 |
| | run 5/5 | 16110 | None | 7.69 | 2094.3 | 149.1 | 19 | stop | 29.43 | 270.4 | 30.890 |

## Детализация: длина 131072

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| — | run 1/5 | — | — | — | — | — | — | ERROR | — | — | — |
| | | | | | | | | `HTTP 400: {"error":{"message":"This model's maximum context length is 131072 tok` | | | |
| — | run 2/5 | — | — | — | — | — | — | ERROR | — | — | — |
| | | | | | | | | `HTTP 400: {"error":{"message":"This model's maximum context length is 131072 tok` | | | |
| — | run 3/5 | — | — | — | — | — | — | ERROR | — | — | — |
| | | | | | | | | `HTTP 400: {"error":{"message":"This model's maximum context length is 131072 tok` | | | |
| — | run 4/5 | — | — | — | — | — | — | ERROR | — | — | — |
| | | | | | | | | `HTTP 400: {"error":{"message":"This model's maximum context length is 131072 tok` | | | |
| — | run 5/5 | — | — | — | — | — | — | ERROR | — | — | — |
| | | | | | | | | `HTTP 400: {"error":{"message":"This model's maximum context length is 131072 tok` | | | |

## Методика

- Каждый замер — уникальный детерминированный промпт (seed), чтобы исключить попадание в KV-prefix-кэш;
  контроль: `cached_tokens` в usage (должен быть ~0).
- Prefill (client) = prompt_tokens / TTFT; Decode (client) = (completion_tokens − 1) / (t_last − t_first).
- Server-timings (prompt_ms/predicted_ms) — наземный стандарт из ответа Strata; приводится как кросс-чек.
- VRAM: пик `/sys/class/drm/card*/device/mem_info_vram_used` в окне запроса; ГБ = 10^9 байт.
- Мощность: rocm-smi --showpower (podman exec), fallback sysfs power1_input;
  Вт·ч/1000 ток = (ср.Вт × длительность/3600) × 1000 / completion_tokens.
- Промпт = корпус + инструкция; целевая длина контекста = length − max_tokens − margin.
