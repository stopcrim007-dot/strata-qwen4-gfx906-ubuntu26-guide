# Benchmark matrix — `patched-rocm602-env-tune-r1`

- **Дата:** 2026-12-19T17:08:49+03:00  
- **Хост:** ivan-MS-7E29 (7.0.0-48-generic)  
- **Движок:** pid 6777, `/home/ivan/ai/Strata-qwen4/terminal/.venv/bin/python -u -m serve.server --engine strata --config /home/ivan/.local/share/io.strata.manager/imports/local-7bb6d497d6ee7e9a/config.json --host 127.0.0.1 --port 8080 --lazy`  
- **ROCm:** 6.0.2-115 (rocm-smi-lib 6.0.0)  
- **strata_repo:** `f73230dbd` (gfx906-perf-test) `/home/ivan/ai/Strata-qwen4`  
- **guide_repo:** `239c392` (gfx906-perf-test) `/home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide`  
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
| Модель | qwen4-35b-a3b-ud-q4_k_xl |

## Сводка (P50 / P95)

| Длина | Prefill P50, tok/s | Prefill P95, tok/s | Decode P50, tok/s | Decode P95, tok/s | VRAM пик P50, ГБ | VRAM пик P95, ГБ | Вт·ч/1000 ток P50 | Вт·ч/1000 ток P95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 16384 | 1208.5 | 1212.9 | 56.9 | 64.0 | 28.49 | 28.49 | 71.161 | 104.911 |
| 131072 | 1437.8 | 1444.2 | 52.9 | 58.3 | 28.50 | 28.50 | 498.240 | 504.199 |

## Детализация: длина 16384

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 16081 | 0 | 117.79 | — | — | 12 | stop | — | — | — |
| | run 1/5 | 16115 | 0 | 37.58 | 428.8 | 62.3 | 19 | stop | 28.49 | 201.6 | 111.605 |
| | run 2/5 | 16064 | 0 | 13.27 | 1210.6 | 56.9 | 13 | stop | 28.49 | 230.2 | 66.324 |
| | run 3/5 | 16181 | 0 | 13.33 | 1213.4 | 53.9 | 12 | stop | 28.49 | 227.0 | 71.161 |
| | run 4/5 | 16197 | 0 | 13.40 | 1208.5 | 54.8 | 12 | stop | 28.49 | 248.1 | 78.138 |
| | run 5/5 | 16110 | 0 | 13.44 | 1199.0 | 64.4 | 19 | stop | 28.49 | 228.6 | 45.860 |

Кросс-чек server-timings (среднее по замерам): prefill 1212.8 tok/s, decode 57.2 tok/s; draft принято 67.2%.

## Детализация: длина 131072

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 130735 | 0 | 91.77 | — | — | 20 | stop | — | — | — |
| | run 1/5 | 130743 | 0 | 91.17 | 1434.0 | 59.6 | 19 | stop | 28.49 | 301.3 | 402.896 |
| | run 2/5 | 130492 | 0 | 90.67 | 1439.1 | 53.0 | 14 | stop | 28.50 | 277.8 | 501.399 |
| | run 3/5 | 130521 | 0 | 90.78 | 1437.8 | 52.9 | 14 | stop | 28.50 | 279.4 | 504.899 |
| | run 4/5 | 130189 | 0 | 90.07 | 1445.4 | 50.8 | 14 | stop | 28.50 | 273.9 | 490.901 |
| | run 5/5 | 130163 | 0 | 90.54 | 1437.6 | 48.7 | 14 | stop | 28.50 | 276.5 | 498.240 |

Кросс-чек server-timings (среднее по замерам): prefill 1440.2 tok/s, decode 49.7 tok/s; draft принято 63.8%.

## Методика

- Каждый замер — уникальный детерминированный промпт (seed), чтобы исключить попадание в KV-prefix-кэш;
  контроль: `cached_tokens` в usage (должен быть ~0).
- Prefill (client) = prompt_tokens / TTFT; Decode (client) = (completion_tokens − 1) / (t_last − t_first).
- Server-timings (prompt_ms/predicted_ms) — наземный стандарт из ответа Strata; приводится как кросс-чек.
- VRAM: пик `/sys/class/drm/card*/device/mem_info_vram_used` в окне запроса; ГБ = 10^9 байт.
- Мощность: rocm-smi --showpower (podman exec), fallback sysfs power1_input;
  Вт·ч/1000 ток = (ср.Вт × длительность/3600) × 1000 / completion_tokens.
- Промпт = корпус + инструкция; целевая длина контекста = length − max_tokens − margin.
