# Contributing / Как вносить вклад

Thanks for your interest in this runbook! / Спасибо за интерес к этому ранбуку!

## Before opening an Issue / Перед созданием Issue

1. Check the **Known limitations and troubleshooting** section in the README (EN/RU). / Проверьте раздел **Известные ограничения и Troubleshooting** в README (EN/RU).
2. Make sure port 8080 is free: `ss -ltnp | grep 8080`. / Убедитесь, что порт 8080 свободен: `ss -ltnp | grep 8080`.
3. The config must pass validation: `scripts/materialize-config.py`. / Конфиг должен проходить проверку: `scripts/materialize-config.py`.

## Submitting Benchmarks / Отправка замеров

- Use `scripts/bench-gfx906-matrix.py` with strict `cached_tokens == 0` control (cold measurements). / Используйте `scripts/bench-gfx906-matrix.py` со строгим контролем `cached_tokens == 0` (холодные замеры).
- Stop background agents during the run — the "quiet engine" protocol; otherwise TTFT is skewed by concurrent inference. / Останавливайте фоновых агентов во время прогона («протокол тихого движка»), иначе TTFT замучивается параллельным инференсом.
- Attach the raw JSON artifacts from `results/`. / Прикладывайте сырые JSON-артефакты из `results/`.
- Use the **Submit Benchmark / Отправить свои замеры (gfx906)** issue form. / Используйте форму **Submit Benchmark / Отправить свои замеры (gfx906)**.

## Pull Requests / Правила PR

1. **Don't break the 3 config invariants** (asserted by `materialize-config.py`) / **Не нарушайте 3 инварианта конфига** (ассерты `materialize-config.py`):
   - `gpu` is strictly the array `[0, 1]` — not the string `"0,1"` (otherwise only GPU[0] activates); / `gpu` — строго массив `[0, 1]`, не строка `"0,1"` (иначе активируется только GPU[0]);
   - `args` and `args_written` must stay in sync (the server reads `args_written`); / синхронность `args` и `args_written` (сервер читает `args_written`);
   - `--max-context` must be set explicitly (otherwise the engine caps context at 32,768 on first launch). / явный `--max-context` (иначе движок режет контекст до 32 768 при первом запуске).
2. Accompany any HIP kernel or runtime flag changes with **P50/P95 measurements before and after**. / Любые правки HIP-ядер или флагов рантайма сопровождайте замерами **P50/P95 до и после** изменения.
3. Update documentation synchronously in `README.md` and `README.ru.md`. / Обновляйте документацию синхронно в `README.md` и `README.ru.md`.