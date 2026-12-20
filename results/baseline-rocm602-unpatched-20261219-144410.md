# Benchmark matrix — `baseline-rocm602-unpatched`

- **Дата:** 2026-12-19T14:44:10+03:00  
- **Хост:** ivan-MS-7E29 (7.0.0-48-generic)  
- **Движок:** pid 6777, `/home/ivan/ai/Strata-qwen4/terminal/.venv/bin/python -u -m serve.server --engine strata --config /home/ivan/.local/share/io.strata.manager/imports/local-7bb6d497d6ee7e9a/config.json --host 127.0.0.1 --port 8080 --lazy`  
- **ROCm:** 6.0.2-115 (rocm-smi-lib 6.0.0)  
- **strata_repo:** `f73230dbd` (gfx906-perf-test) `/home/ivan/ai/Strata-qwen4`  
- **guide_repo:** `4c73d39` (gfx906-perf-test) `/home/ivan/projects/strata-qwen4-gfx906-ubuntu26-guide`  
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
| Лимит контекста движка (n_ctx) | 131072 |
| Период опроса телеметрии | 1.0 с |
| Таймаут запроса | 900.0 с |
| Калибровка токенов | a=0.168000 ток/симв, b=22.0 ток |
| Модель | qwen4-35b-a3b-ud-q4_k_xl |

## Сводка (P50 / P95)

| Длина | Prefill P50, tok/s | Prefill P95, tok/s | Decode P50, tok/s | Decode P95, tok/s | VRAM пик P50, ГБ | VRAM пик P95, ГБ | Вт·ч/1000 ток P50 | Вт·ч/1000 ток P95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 16384 | 1011.2 | 1013.1 | 69.6 | 70.8 | 28.50 | 28.50 | 54.814 | 71.762 |
| 131072 | 1204.3 | 1208.3 | 56.0 | 60.7 | 28.50 | 28.50 | 608.820 | 625.791 |

## Детализация: длина 16384

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 16081 | 0 | 16.10 | — | — | 12 | stop | — | — | — |
| | run 1/5 | 16115 | 0 | 15.94 | 1011.1 | 71.0 | 19 | stop | 28.50 | 231.5 | 54.814 |
| | run 2/5 | 16064 | 0 | 15.89 | 1011.0 | 69.9 | 19 | stop | 28.50 | 222.7 | 52.581 |
| | run 3/5 | 16181 | 0 | 15.97 | 1013.1 | 67.2 | 19 | stop | 28.50 | 237.2 | 56.324 |
| | run 4/5 | 16197 | 0 | 15.99 | 1012.9 | 68.5 | 14 | stop | 28.50 | 235.5 | 75.621 |
| | run 5/5 | 16110 | 0 | 15.93 | 1011.2 | 69.6 | 19 | stop | 28.50 | 225.6 | 53.414 |

Кросс-чек server-timings (среднее по замерам): prefill 1014.3 tok/s, decode 67.3 tok/s; draft принято 81.2%.

## Детализация: длина 131072

| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |
|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| | timings-probe | 130270 | 0 | 108.73 | — | — | 14 | stop | — | — | — |
| | run 1/5 | 130462 | 0 | 108.33 | 1204.3 | 53.9 | 14 | stop | 28.50 | 290.9 | 626.570 |
| | run 2/5 | 130226 | 0 | 108.21 | 1203.4 | 56.0 | 14 | stop | 28.50 | 282.6 | 608.365 |
| | run 3/5 | 130250 | 0 | 108.16 | 1204.3 | 56.7 | 14 | stop | 28.50 | 289.4 | 622.675 |
| | run 4/5 | 129923 | 0 | 107.52 | 1208.3 | 61.7 | 20 | stop | 28.50 | 295.4 | 442.404 |
| | run 5/5 | 129891 | 0 | 107.50 | 1208.3 | 53.7 | 14 | stop | 28.50 | 284.8 | 608.820 |

Кросс-чек server-timings (среднее по замерам): prefill 1206.7 tok/s, decode 52.5 tok/s; draft принято 64.9%.

## Методика

- Каждый замер — уникальный детерминированный промпт (seed), чтобы исключить попадание в KV-prefix-кэш;
  контроль: `cached_tokens` в usage (должен быть ~0).
- Prefill (client) = prompt_tokens / TTFT; Decode (client) = (completion_tokens − 1) / (t_last − t_first).
- Server-timings (prompt_ms/predicted_ms) — наземный стандарт из ответа Strata; приводится как кросс-чек.
- VRAM: пик `/sys/class/drm/card*/device/mem_info_vram_used` в окне запроса; ГБ = 10^9 байт.
- Мощность: rocm-smi --showpower (podman exec), fallback sysfs power1_input;
  Вт·ч/1000 ток = (ср.Вт × длительность/3600) × 1000 / completion_tokens.
- Промпт = корпус + инструкция; целевая длина контекста = length − max_tokens − margin.
