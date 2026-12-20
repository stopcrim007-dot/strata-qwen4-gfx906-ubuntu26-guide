# Benchmark matrix — `patched-rocm602-wave-r2-optimal`

- **Дата:** 2026-12-19T19:58:09+03:00  
- **Хост:** ivan-MS-7E29 (7.0.0-48-generic)  
- **Движок:** pid 6777, `/home/ivan/ai/Strata-qwen4/terminal/.venv/bin/python -u -m serve.server --engine strata --config /home/ivan/.local/share/io.strata.manager/imports/local-7bb6d497d6ee7e9a/config.json --host 127.0.0.1 --port 8080 --lazy`  
- **ROCm:** 6.0.2-115 (rocm-smi-lib 6.0.0)  
- **strata_repo:** `f73230dbd` (gfx906-perf-test) `/home/ivan/ai/Strata-qwen4`  
- **guide_repo:** `5e2e1b3` (gfx906-perf-test) `/home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide`  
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
| 16384 | 1215.7 | 1216.8 | 64.9 | 71.2 | 28.49 | 28.49 | 66.629 | 72.127 |
| 131072 | 1454.7 | 1456.8 | 57.5 | 64.2 | 28.50 | 28.50 | 514.545 | 536.948 |

## Детализация: длина 16384

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 16081 | 0 | 57.36 | — | — | 12 | stop | — | — | — |
| | run 1/5 | 16115 | 0 | 19.72 | 817.0 | 69.9 | 19 | stop | 28.49 | 210.4 | 61.482 |
| | run 2/5 | 16064 | 0 | 13.21 | 1216.3 | 64.9 | 13 | stop | 28.49 | 245.7 | 70.311 |
| | run 3/5 | 16181 | 0 | 13.30 | 1216.9 | 59.8 | 12 | stop | 28.49 | 213.5 | 66.629 |
| | run 4/5 | 16197 | 0 | 13.32 | 1215.7 | 61.0 | 12 | stop | 28.49 | 232.2 | 72.581 |
| | run 5/5 | 16110 | 0 | 13.30 | 1211.5 | 71.6 | 19 | stop | 28.49 | 234.2 | 46.404 |

Кросс-чек server-timings (среднее по замерам): prefill 1219.7 tok/s, decode 63.8 tok/s; draft принято 67.2%.

## Детализация: длина 131072

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 130735 | 0 | 90.95 | — | — | 20 | stop | — | — | — |
| | run 1/5 | 130743 | 0 | 90.46 | 1445.3 | 65.9 | 19 | stop | 28.49 | 290.3 | 385.162 |
| | run 2/5 | 130492 | 0 | 89.89 | 1451.7 | 57.6 | 14 | stop | 28.50 | 287.7 | 514.545 |
| | run 3/5 | 130521 | 0 | 89.73 | 1454.7 | 57.5 | 14 | stop | 28.50 | 303.2 | 541.329 |
| | run 4/5 | 130189 | 0 | 89.37 | 1456.7 | 55.9 | 14 | stop | 28.50 | 292.2 | 519.423 |
| | run 5/5 | 130163 | 0 | 89.35 | 1456.8 | 54.3 | 14 | stop | 28.50 | 276.7 | 491.856 |

Кросс-чек server-timings (среднее по замерам): prefill 1454.5 tok/s, decode 54.4 tok/s; draft принято 63.8%.

## Методика

- Каждый замер — уникальный детерминированный промпт (seed), чтобы исключить попадание в KV-prefix-кэш;
  контроль: `cached_tokens` в usage (должен быть ~0).
- Prefill (client) = prompt_tokens / TTFT; Decode (client) = (completion_tokens − 1) / (t_last − t_first).
- Server-timings (prompt_ms/predicted_ms) — наземный стандарт из ответа Strata; приводится как кросс-чек.
- VRAM: пик `/sys/class/drm/card*/device/mem_info_vram_used` в окне запроса; ГБ = 10^9 байт.
- Мощность: rocm-smi --showpower (podman exec), fallback sysfs power1_input;
  Вт·ч/1000 ток = (ср.Вт × длительность/3600) × 1000 / completion_tokens.
- Промпт = корпус + инструкция; целевая длина контекста = length − max_tokens − margin.
