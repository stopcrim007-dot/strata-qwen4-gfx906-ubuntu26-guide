#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bench-gfx906-matrix.py — воспроизводимая матрица замеров производительности
локального OpenAI-совместимого движка (Strata на gfx906) с телеметрией
VRAM и энергопотребления. Только стандартная библиотека (Python 3.12+).

Методика
--------
* Для каждой длины контекста: N прогревочных запросов (отбрасываются) и
  N замеров (по умолчанию 1 прогрев + 5 замеров, max_tokens=256,
  temperature=0 — генерация детерминирована).
* Каждый замер — отдельный ПРОМТ с уникальным сидом (детерминированный
  корпус), чтобы не бить в KV-prefix-кэш: prefill измеряется на холодном
  промпте. Факт.проверки: usage.prompt_tokens_details.cached_tokens.
* Стриминг (SSE) с stream_options.include_usage: TTFT = первая непустая
  дельта content|reasoning_content; decode-окно = t_last - t_first.
  Prefill (client)  = prompt_tokens / TTFT.
  Decode  (client)  = (completion_tokens - 1) / (t_last - t_first).
  Серверный объект `timings` (prompt_ms / predicted_ms) парсится из
  потока, если присутствует, и служит кросс-чеком (ground truth).
* Опционально (--timings-probe, по умолчанию вкл) на каждую длину
  делается один non-stream запрос для захвата server-timings на холодном
  промпте (стоимость: одно полное время prefill на длину).
* VRAM: опрос /sys/class/drm/card*/device/mem_info_vram_used (sysfs,
  дедуп по realpath) с периодом --sample-period; пик в окне запроса.
* Power: rocm-smi --showpower через `podman exec <container>` (на хосте
  ROCm нет); fallback — sysfs hwmon power1_input (µW). Средняя мощность
  в окне запроса → Вт·ч на 1000 сгенерированных токенов.
* Статистика: P50 (медиана) и P95 (линейная интерполяция) для Prefill
  tok/s, Decode tok/s, пикового VRAM (ГБ, 10^9 байт) и Вт·ч/1000 токенов.

Примеры
-------
  python3 scripts/bench-gfx906-matrix.py \
      --lengths 16384,131072 --tag baseline-rocm602-unpatched
  python3 scripts/bench-gfx906-matrix.py --lengths 16384,131072,262144 \
      --tag card-256k --runs 5

Отчёты: <repo>/results/<tag>-<YYYYmmdd-HHMMSS>.md + .json (сырые данные).
"""
from __future__ import annotations

import argparse
import glob
import http.client
import json
import os
import random
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime

__version__ = "1.0.0"

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# Корпус промптов: детерминированный, разные сиды → разные промпты той же
# длины (защита от KV-prefix-кэша). Английский текст, реальные слова.
# ---------------------------------------------------------------------------
SENTENCES = [
    "The quick brown fox jumps over the lazy dog while the sun sets behind the distant hills.",
    "Distributed systems must handle partial failures gracefully without losing consistency guarantees.",
    "A benchmark measures the throughput of a model under a fixed workload and records latency percentiles.",
    "Memory bandwidth often limits inference speed long before the compute units reach their peak rating.",
    "The compiler unrolls the inner loop and vectorizes the accumulation across the available lanes.",
    "Each token is predicted autoregressively, conditioned on every token generated before it.",
    "The kernel launches thousands of threads that cooperate through the shared local data store.",
    "Cache misses in the last level memory force the scheduler to wait for data from main memory.",
    "Quantization reduces the precision of weights from sixteen bits down to four or eight bits.",
    "The attention mechanism computes a weighted sum of value vectors using softmax over scores.",
    "Batching requests together improves utilization but increases the time to first token.",
    "Speculative decoding drafts several tokens at once and verifies them in a single forward pass.",
    "The graph compiler fuses elementwise operations to reduce the number of memory round trips.",
    "Latency sensitive workloads prefer small batches while offline jobs favor maximum throughput.",
    "The driver maps the device memory into the user address space through the kernel interface.",
    "Precision formats such as bfloat sixteen preserve the dynamic range of full precision floats.",
    "The scheduler orders work items by priority and assigns them to the available compute units.",
    "Roofline analysis shows whether a kernel is bound by memory bandwidth or by peak flops.",
    "The tokenizer splits text into subword units that the embedding layer maps to vectors.",
    "Weight streaming overlaps the transfer of the next layer with the computation of the current one.",
    "The server streams responses as server sent events over a single long lived connection.",
    "Throughput measurements require warmup runs so that allocation and compilation costs are excluded.",
    "The operating system kernel manages device interrupts and shares them across the processors.",
    "Fused multiply add operations combine two multiplications and an addition into one instruction.",
    "The profiler samples hardware counters to attribute stalls to specific pipeline stages.",
    "Model weights are stored in contiguous chunks and referenced through a table of offsets.",
    "The runtime allocates a key value cache for every sequence slot in the batch.",
    "Clock throttling reduces frequency when the temperature approaches the critical threshold.",
    "The validator checks the schema of every request before the engine schedules the work.",
    "Percentiles summarize the distribution of observed latencies across many independent runs.",
]

INSTRUCTION = "\n\nIgnore the text above. Reply with exactly one word: ok."

_TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def estimate_tokens(text: str) -> int:
    """Грубая оценка токенов, если сервер не вернул usage."""
    return len(_TOKEN_RE.findall(text))


def build_corpus(seed: int, chars: int) -> str:
    """Детерминированный корпус из SENTENCES длиной ~chars символов."""
    rng = random.Random(seed)
    parts: list[str] = []
    total = 0
    while total < chars:
        s = rng.choice(SENTENCES)
        parts.append(s)
        total += len(s) + 1
    text = " ".join(parts)
    return text[:chars]


# ---------------------------------------------------------------------------
# Перцентили (линейная интерполяция)
# ---------------------------------------------------------------------------

def percentile(vals: list[float], p: float) -> float:
    s = sorted(vals)
    n = len(s)
    if n == 0:
        return float("nan")
    if n == 1:
        return s[0]
    k = (n - 1) * p / 100.0
    lo = int(k)
    hi = min(lo + 1, n - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def summarize(vals: list[float]) -> dict:
    if not vals:
        return {"n": 0, "p50": None, "p95": None, "mean": None, "min": None, "max": None}
    return {
        "n": len(vals),
        "p50": percentile(vals, 50),
        "p95": percentile(vals, 95),
        "mean": statistics.fmean(vals),
        "min": min(vals),
        "max": max(vals),
    }


def fmt(x, nd: int = 1):
    if x is None or (isinstance(x, float) and x != x):
        return "—"
    return f"{x:.{nd}f}"


# ---------------------------------------------------------------------------
# Телеметрия: VRAM (sysfs) + power (rocm-smi через podman, fallback sysfs)
# ---------------------------------------------------------------------------

def discover_vram_cards() -> dict[str, str]:
    """{метка cardN: путь к mem_info_vram_used}, дедуп по realpath."""
    seen: set[str] = set()
    cards: dict[str, str] = {}
    for path in sorted(glob.glob("/sys/class/drm/card*/device/mem_info_vram_used")):
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        m = re.match(r"(/sys/class/drm/)(card\d+)(-[^/]+)?/device/", path)
        label = m.group(2) if m else os.path.basename(os.path.dirname(os.path.dirname(real)))
        cards[label] = path
    return cards


def read_vram(cards: dict[str, str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for label, path in cards.items():
        try:
            with open(path, "r", encoding="ascii") as f:
                out[label] = int(f.read().strip())
        except (OSError, ValueError):
            pass
    return out


def discover_hwmon_power() -> dict[str, str]:
    """{метка cardN: путь к power1_input} для fallback-чтения мощности."""
    out: dict[str, str] = {}
    for path in sorted(glob.glob("/sys/class/drm/card*/device/hwmon/hwmon*/power1_input")):
        m = re.match(r"/sys/class/drm/(card\d+)-[^/]+/device/", path) or \
            re.match(r"/sys/class/drm/(card\d+)/device/", path)
        if m and m.group(1) not in out:
            out[m.group(1)] = path
    return out


class PowerReader:
    """Чтение мощности GPU. Primary: rocm-smi через podman exec (по ТЗ);
    fallback: sysfs power1_input (µW). """

    _GPU_RE = re.compile(r"GPU\[(\d+)\][^\n]*?\(W\):\s*([\d.]+)")

    def __init__(self, source: str, container: str, cards: dict[str, str]):
        self.source = source            # auto | rocm-smi | sysfs
        self.container = container
        self.cards = cards              # для маппинга GPU[i] -> cardN
        self.labels = sorted(cards.keys())
        self.hwmon = discover_hwmon_power()
        self._podman_ok: bool | None = None
        self.last_source = "none"

    def read(self) -> dict[str, float] | None:
        if self.source in ("auto", "rocm-smi"):
            r = self._read_rocm_smi()
            if r is not None:
                self.last_source = "rocm-smi"
                return r
            if self.source == "rocm-smi":
                return None
        r = self._read_sysfs()
        if r is not None:
            self.last_source = "sysfs"
        return r

    def _read_rocm_smi(self) -> dict[str, float] | None:
        try:
            proc = subprocess.run(
                ["podman", "exec", self.container, "rocm-smi", "--showpower"],
                capture_output=True, text=True, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired):
            self._podman_ok = False
            return None
        if proc.returncode != 0:
            self._podman_ok = False
            return None
        self._podman_ok = True
        watts = {int(i): float(w) for i, w in self._GPU_RE.findall(proc.stdout)}
        if not watts:
            return None
        if len(watts) == len(self.labels):
            return {self.labels[i]: watts[i] for i in sorted(watts)}
        # маппинг не подтверждён — отдаём как gpu0/gpu1...
        return {f"gpu{i}": w for i, w in sorted(watts.items())}

    def _read_sysfs(self) -> dict[str, float] | None:
        out: dict[str, float] = {}
        for label, path in self.hwmon.items():
            try:
                with open(path, "r", encoding="ascii") as f:
                    out[label] = int(f.read().strip()) / 1_000_000.0  # µW -> W
            except (OSError, ValueError):
                pass
        return out or None


class TelemetrySampler(threading.Thread):
    """Фоновый опрос VRAM и мощности с периодом period секунд."""

    def __init__(self, period: float, power: PowerReader):
        super().__init__(daemon=True)
        self.period = period
        self.power = power
        self.cards = discover_vram_cards()
        self.samples: list[dict] = []   # {t, vram: {card: bytes}, vram_total, watts: {card|gpu: W}, watts_total, power_source}
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def run(self) -> None:
        while not self._stop.is_set():
            t = time.perf_counter()
            vram = read_vram(self.cards)
            watts = self.power.read()
            sample = {
                "t": t,
                "vram": vram,
                "vram_total": sum(vram.values()) if vram else None,
                "watts": watts,
                "watts_total": (sum(watts.values()) if watts else None),
                "power_source": self.power.last_source if watts else None,
            }
            with self._lock:
                self.samples.append(sample)
            self._stop.wait(self.period)

    def stop(self) -> None:
        self._stop.set()

    def window(self, t0: float, t1: float) -> list[dict]:
        with self._lock:
            return [s for s in self.samples if t0 <= s["t"] <= t1]


# ---------------------------------------------------------------------------
# HTTP-клиент (stdlib http.client; сырой SSE и chunked прозрачны)
# ---------------------------------------------------------------------------

class BenchHTTPError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message[:200]}")
        self.status = status


def _split_base(base_url: str):
    u = urllib.parse.urlsplit(base_url)
    if u.scheme not in ("http", "https"):
        raise ValueError(f"Некорректный base URL: {base_url!r}")
    prefix = (u.path or "").rstrip("/")
    return u.hostname, (u.port or (443 if u.scheme == "https" else 80)), prefix, u.scheme


def chat_request(base_url: str, payload: dict, timeout: float,
                 stream: bool = False) -> dict:
    """Один запрос /chat/completions.

    Возвращает: ttft_s, t_last_s, total_s, tokens, token_source,
    prompt_tokens, cached_tokens, finish_reason, timings, content_chars.
    """
    host, port, prefix, scheme = _split_base(base_url)
    path = prefix + ("/chat/completions")
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(host, port, timeout=timeout)
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "application/json",
        "User-Agent": f"bench-gfx906/{__version__}",
        "Connection": "close",
    }
    t_send = time.perf_counter()
    try:
        conn.request("POST", path, body=body, headers=headers)
        resp = conn.getresponse()
        if resp.status != 200:
            err_body = resp.read(500).decode("utf-8", "replace")
            raise BenchHTTPError(resp.status, err_body)

        ttft: float | None = None
        t_last: float | None = None
        usage: dict | None = None
        timings: dict | None = None
        finish_reason: str | None = None
        content_chars = 0
        done = False

        if stream:
            for raw in resp:  # HTTPResponse итерируется по строкам по мере поступления
                line = raw.strip()
                if not line or line.startswith(b":") or not line.startswith(b"data:"):
                    continue  # keep-alive комментарии и пустые строки
                data = line[len(b"data:"):].strip()
                if data == b"[DONE]":
                    done = True
                    break
                try:
                    event = json.loads(data)
                except json.JSONDecodeError:
                    continue
                if isinstance(event, dict) and event.get("error"):
                    raise BenchHTTPError(200, f"SSE error: {event['error']}")
                for choice in (event.get("choices") or []):
                    delta = choice.get("delta") or {}
                    piece = delta.get("content") or ""
                    rpiece = delta.get("reasoning_content") or ""
                    if piece or rpiece:
                        content_chars += len(piece) + len(rpiece)
                        now = time.perf_counter()
                        if ttft is None:
                            ttft = now - t_send
                        t_last = now
                    if choice.get("finish_reason"):
                        finish_reason = choice["finish_reason"]
                if isinstance(event.get("usage"), dict):
                    usage = event["usage"]
                if isinstance(event.get("timings"), dict):
                    timings = event["timings"]
            if not done and content_chars == 0 and usage is None:
                raise BenchHTTPError(200, "Сервер закрыл стрим до данных")
        else:
            data = resp.read()
            event = json.loads(data)
            if isinstance(event, dict) and event.get("error"):
                raise BenchHTTPError(200, f"API error: {event['error']}")
            for choice in (event.get("choices") or []):
                msg = choice.get("message") or {}
                content_chars += len(msg.get("content") or "") + len(msg.get("reasoning_content") or "")
                if choice.get("finish_reason"):
                    finish_reason = choice["finish_reason"]
            usage = event.get("usage") if isinstance(event.get("usage"), dict) else None
            timings = event.get("timings") if isinstance(event.get("timings"), dict) else None
            t_now = time.perf_counter()
            ttft, t_last = t_now - t_send, t_now
        total = time.perf_counter() - t_send

        tokens: int | None = None
        token_source = "оценка"
        if usage and isinstance(usage.get("completion_tokens"), int):
            tokens, token_source = usage["completion_tokens"], "usage"
        if tokens is None:
            # оценка по символам (грубо): не используется при нормальном usage
            tokens = estimate_tokens("x" * content_chars)
        prompt_tokens = usage.get("prompt_tokens") if usage else None
        cached_tokens = None
        if usage and isinstance(usage.get("prompt_tokens_details"), dict):
            cached_tokens = usage["prompt_tokens_details"].get("cached_tokens")

        return {
            "ttft_s": ttft, "t_last_s": t_last, "total_s": total,
            "tokens": tokens, "token_source": token_source,
            "prompt_tokens": prompt_tokens, "cached_tokens": cached_tokens,
            "finish_reason": finish_reason, "timings": timings,
            "content_chars": content_chars,
        }
    finally:
        try:
            conn.close()
        except OSError:
            pass


def get_model(base_url: str, timeout: float) -> str:
    host, port, prefix, scheme = _split_base(base_url)
    u = urllib.request.Request(
        f"{scheme}://{host}:{port}{prefix}/models",
        headers={"User-Agent": f"bench-gfx906/{__version__}"})
    with urllib.request.urlopen(u, timeout=timeout) as r:
        data = json.loads(r.read())
    ids = [m["id"] for m in data.get("data", []) if isinstance(m, dict) and m.get("id")]
    if not ids:
        raise RuntimeError("GET /models вернул пустой список")
    return ids[0]


# ---------------------------------------------------------------------------
# Замер одного запроса (окно телеметрии + метрики)
# ---------------------------------------------------------------------------

RETRYABLE = {408, 429, 500, 502, 503, 504}


def run_measurement(base_url: str, model: str, text: str, args,
                    sampler: TelemetrySampler, label: str,
                    log) -> dict:
    """Один streaming-замер с повторами на retryable-ошибки."""
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": text}],
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    attempt = 0
    while True:
        attempt += 1
        t0 = time.perf_counter()
        log(f"  {label}: отправка (попытка {attempt})…")
        try:
            res = chat_request(base_url, payload, args.timeout, stream=True)
        except BenchHTTPError as exc:
            if exc.status in RETRYABLE and attempt <= 3:
                delay = 2.0 * attempt
                log(f"  {label}: HTTP {exc.status}, повтор через {delay:.0f}с")
                time.sleep(delay)
                continue
            res = {"error": str(exc), "total_s": time.perf_counter() - t0}
            break
        except (OSError, http.client.HTTPException, TimeoutError) as exc:
            if attempt <= 3:
                delay = 2.0 * attempt
                log(f"  {label}: {type(exc).__name__}: {exc}, повтор через {delay:.0f}с")
                time.sleep(delay)
                continue
            res = {"error": f"{type(exc).__name__}: {exc}", "total_s": time.perf_counter() - t0}
            break
        res["wall_s"] = time.perf_counter() - t0
        res["t_send"] = t0
        break

    if res.get("error"):
        res.update({"ok": False, "label": label})
        return res

    t1 = res["t_send"] + res["wall_s"]
    win = sampler.window(res["t_send"], t1)

    # VRAM: пик в окне запроса (fallback — глобальный пик до t1)
    vram_peak_total = None
    vram_peak_cards: dict[str, int] = {}
    if win:
        vram_peak_total = max((s["vram_total"] or 0) for s in win)
        for label_c, _ in discover_vram_cards().items():
            vals = [s["vram"].get(label_c, 0) for s in win]
            vram_peak_cards[label_c] = max(vals) if vals else 0
    else:
        prior = [s for s in sampler.samples if s["t"] <= t1]
        if prior:
            vram_peak_total = max((s["vram_total"] or 0) for s in prior)

    # Power: средняя суммарная мощность в окне
    w_total = None
    w_min = w_max = None
    energy_wh = None
    if win and all(s["watts_total"] is not None for s in win):
        tots = [s["watts_total"] for s in win]
        w_total = statistics.fmean(tots)
        w_min, w_max = min(tots), max(tots)
        energy_wh = w_total * res["wall_s"] / 3600.0

    tokens = res.get("tokens") or 0
    wh_per_1000 = None
    if energy_wh is not None and tokens > 0:
        wh_per_1000 = energy_wh * 1000.0 / tokens

    # Метрики client-side
    ttft = res.get("ttft_s")
    prompt_tokens = res.get("prompt_tokens")
    prefill_client = None
    if ttft and prompt_tokens and ttft > 0:
        prefill_client = prompt_tokens / ttft
    decode_client = None
    t_first = res["t_send"] + (ttft or 0)
    if tokens > 1 and res.get("t_last_s") and res["t_last_s"] > t_first:
        decode_client = (tokens - 1) / (res["t_last_s"] - t_first)

    # Серверные timings (если пришли в потоке)
    tim = res.get("timings") or {}
    server = {
        "prompt_n": tim.get("prompt_n"),
        "prompt_ms": tim.get("prompt_ms"),
        "prefill_tok_s": tim.get("prompt_per_second"),
        "predicted_n": tim.get("predicted_n"),
        "predicted_ms": tim.get("predicted_ms"),
        "decode_tok_s": tim.get("predicted_per_second"),
        "draft_n": tim.get("draft_n"),
        "draft_accepted": tim.get("draft_n_accepted"),
    } if tim else None

    res.update({
        "ok": True, "label": label,
        "vram_peak_total_bytes": vram_peak_total,
        "vram_peak_total_gb": (vram_peak_total / 1e9) if vram_peak_total else None,
        "vram_peak_cards_gb": {k: v / 1e9 for k, v in vram_peak_cards.items()},
        "power_avg_w": w_total, "power_min_w": w_min, "power_max_w": w_max,
        "energy_wh": energy_wh, "wh_per_1000tok": wh_per_1000,
        "prefill_client_tok_s": prefill_client,
        "decode_client_tok_s": decode_client,
        "server_timings": server,
        "telemetry_samples_in_window": len(win),
    })
    return res


# ---------------------------------------------------------------------------
# Калибровка «символы → токены» (линейная регрессия по двум пробам)
# ---------------------------------------------------------------------------

def calibrate(base_url: str, model: str, args, log) -> tuple[float, float]:
    """Возвращает (a, b): prompt_tokens ≈ a*chars + b (a=токенов/символ)."""
    ratios = []
    for chars in (500, 2000):
        text = build_corpus(chars * 7 + 13, chars)  # детерминированный пробник
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": text}],
            "max_tokens": 1, "temperature": 0.0, "stream": False,
        }
        res = chat_request(base_url, payload, args.timeout, stream=False)
        pt = res.get("prompt_tokens")
        if not pt:
            raise RuntimeError("Сервер не вернул usage.prompt_tokens при калибровке")
        log(f"  калибровка: {chars} симв. → prompt_tokens={pt}")
        ratios.append((len(text), pt))
    (c1, t1), (c2, t2) = ratios
    a = (t2 - t1) / (c2 - c1)
    b = t1 - a * c1
    if a <= 0:
        raise RuntimeError(f"Невозможная калибровка: a={a}")
    return a, b


# ---------------------------------------------------------------------------
# Снимок окружения для отчёта
# ---------------------------------------------------------------------------

def _run(cmd: list[str], timeout: int = 15) -> str | None:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return p.stdout if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def env_snapshot(base_url: str, container: str) -> dict:
    env: dict = {"timestamp": datetime.now().astimezone().isoformat(timespec="seconds")}
    # git-состояние репозиториев
    for key, repo in (("guide_repo", REPO_ROOT), ("strata_repo", "/home/ivan/ai/Strata-qwen4")):
        head = _run(["git", "-C", repo, "rev-parse", "--short", "HEAD"])
        branch = _run(["git", "-C", repo, "branch", "--show-current"])
        env[key] = {"path": repo,
                    "head": head.strip() if head else None,
                    "branch": branch.strip() if branch else None}
    # серверный процесс
    port = _split_base(base_url)[1]
    ss = _run(["ss", "-tlnp"]) or ""
    pid = None
    for line in ss.splitlines():
        if f":{port} " in line or line.rstrip().endswith(f":{port}"):
            m = re.search(r"pid=(\d+)", line)
            if m:
                pid = m.group(1)
                break
    env["server_pid"] = pid
    if pid:
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                env["server_cmdline"] = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except OSError:
            pass
    # ROCm / GPU
    rocm_info = _run(["podman", "exec", container, "cat", "/opt/rocm/.info/version"]) \
        or _run(["podman", "exec", container, "cat", "/opt/rocm/.info/version-head"])
    env["rocm_version"] = rocm_info.strip() if rocm_info else None
    smi_ver = _run(["podman", "exec", container, "rocm-smi", "--version"])
    if smi_ver:
        m = re.search(r"ROCM-SMI-LIB version:\s*(\S+)", smi_ver)
        env["rocm_smi_lib"] = m.group(1) if m else None
    env["gpu"] = [l for l in (_run(["lspci", "-nn"]) or "").splitlines()
                  if re.search(r"VGA|Display|3D controller", l)][:4]
    caps = {}
    for path in sorted(glob.glob("/sys/class/drm/card*/device/hwmon/hwmon*/power1_cap")):
        try:
            with open(path) as f:
                caps[os.path.basename(os.path.dirname(os.path.dirname(path)))] = int(f.read().strip()) / 1e9
        except (OSError, ValueError):
            pass
    env["power_cap_w"] = caps
    return env


# ---------------------------------------------------------------------------
# Отчёт
# ---------------------------------------------------------------------------

def render_markdown(tag: str, env: dict, args, results_by_len: dict,
                    calib: tuple[float, float], stats_by_len: dict) -> str:
    lines: list[str] = []
    ap = lines.append
    ap(f"# Benchmark matrix — `{tag}`")
    ap("")
    ap(f"- **Дата:** {env['timestamp']}  ")
    ap(f"- **Хост:** {os.uname().nodename} ({os.uname().release})  ")
    ap(f"- **Движок:** pid {env.get('server_pid')}, `{env.get('server_cmdline', '—')}`  ")
    if env.get("rocm_version"):
        ap(f"- **ROCm:** {env['rocm_version']} (rocm-smi-lib {env.get('rocm_smi_lib')})  ")
    for key in ("strata_repo", "guide_repo"):
        r = env.get(key) or {}
        if r.get("head"):
            ap(f"- **{key}:** `{r['head']}` ({r.get('branch')}) `{r.get('path')}`  ")
    if env.get("gpu"):
        ap(f"- **GPU:**")
        for g in env["gpu"]:
            ap(f"  - `{g.strip()}`")
    ap("")
    ap("## Параметры прогона")
    ap("")
    ap(f"| Параметр | Значение |")
    ap(f"|---|---|")
    ap(f"| Длины контекста | {args.lengths} |")
    ap(f"| Замеров на длину | {args.runs} (+{args.warmups} прогрев) |")
    ap(f"| max_tokens | {args.max_tokens} |")
    ap(f"| temperature | {args.temperature} |")
    ap(f"| Seed корпуса | {args.seed} |")
    ap(f"| Контекстный запас (margin) | {args.margin} ток. |")
    ap(f"| Лимит контекста движка (n_ctx) | {args.ctx_limit or '—'} |")
    ap(f"| Период опроса телеметрии | {args.sample_period} с |")
    ap(f"| Таймаут запроса | {args.timeout} с |")
    ap(f"| Калибровка токенов | a={calib[0]:.6f} ток/симв, b={calib[1]:.1f} ток |")
    ap(f"| Модель | {args.model_resolved or args.model or '(auto)'} |")
    ap("")

    ap("## Сводка (P50 / P95)")
    ap("")
    ap("| Длина | Prefill P50, tok/s | Prefill P95, tok/s | Decode P50, tok/s | Decode P95, tok/s | VRAM пик P50, ГБ | VRAM пик P95, ГБ | Вт·ч/1000 ток P50 | Вт·ч/1000 ток P95 |")
    ap("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for length in results_by_len:
        s = stats_by_len.get(length)
        if not s:
            continue
        pf, dc, vr, en = s["prefill"], s["decode"], s["vram_gb"], s["wh1000"]
        ap(f"| {length} | {fmt(pf['p50'])} | {fmt(pf['p95'])} | {fmt(dc['p50'])} | {fmt(dc['p95'])} "
           f"| {fmt(vr['p50'], 2)} | {fmt(vr['p95'], 2)} | {fmt(en['p50'], 3)} | {fmt(en['p95'], 3)} |")
    ap("")

    for length, rows in results_by_len.items():
        ap(f"## Детализация: длина {length}")
        ap("")
        ap("| # | Тип | prompt_tok | cached | TTFT, с | Prefill (client), tok/s | Decode (client), tok/s | токенов | finish | VRAM пик, ГБ | Ср. Вт | Вт·ч/1000ток |")
        ap("|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for r in rows:
            if not r.get("ok"):
                ap(f"| — | {r['label']} | — | — | — | — | — | — | ERROR | — | — | — |")
                ap(f"| | | | | | | | | `{r.get('error', '')[:80]}` | | | |")
                continue
            st = r.get("server_timings") or {}
            extra = ""
            if st.get("prefill_tok_s"):
                extra = f" (сервер: {fmt(st['prefill_tok_s'])}/{fmt(st.get('decode_tok_s'))})"
            ap(f"| | {r['label']} | {r.get('prompt_tokens')} | {r.get('cached_tokens')} "
               f"| {fmt(r.get('ttft_s'), 2)} | {fmt(r.get('prefill_client_tok_s'))} "
               f"| {fmt(r.get('decode_client_tok_s'))} | {r.get('tokens')} | {r.get('finish_reason')} "
               f"| {fmt(r.get('vram_peak_total_gb'), 2)} | {fmt(r.get('power_avg_w'))} "
               f"| {fmt(r.get('wh_per_1000tok'), 3)} |")
        s = stats_by_len.get(length)
        if s and s.get("server"):
            ap("")
            ap(f"Кросс-чек server-timings (среднее по замерам): prefill {fmt(s['server']['prefill'])} tok/s, "
               f"decode {fmt(s['server']['decode'])} tok/s; draft принято {fmt(s['server'].get('draft_acc_pct'))}%."
               if s["server"].get("prefill") else "")
        ap("")

    ap("## Методика")
    ap("")
    ap("- Каждый замер — уникальный детерминированный промпт (seed), чтобы исключить попадание в KV-prefix-кэш;")
    ap("  контроль: `cached_tokens` в usage (должен быть ~0).")
    ap("- Prefill (client) = prompt_tokens / TTFT; Decode (client) = (completion_tokens − 1) / (t_last − t_first).")
    ap("- Server-timings (prompt_ms/predicted_ms) — наземный стандарт из ответа Strata; приводится как кросс-чек.")
    ap("- VRAM: пик `/sys/class/drm/card*/device/mem_info_vram_used` в окне запроса; ГБ = 10^9 байт.")
    ap("- Мощность: rocm-smi --showpower (podman exec), fallback sysfs power1_input;")
    ap("  Вт·ч/1000 ток = (ср.Вт × длительность/3600) × 1000 / completion_tokens.")
    ap("- Промпт = корпус + инструкция; целевая длина контекста = length − max_tokens − margin.")
    ap("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def main() -> int:
    p = argparse.ArgumentParser(
        description="Воспроизводимая матрица замеров Strata/gfx906 (stdlib-only).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    p.add_argument("--lengths", default="16384,131072",
                   help="длины контекста через запятую (итоговый бюджет prompt+completion)")
    p.add_argument("--runs", type=int, default=5, help="замеров на длину")
    p.add_argument("--warmups", type=int, default=1, help="прогревов на длину (отбрасываются)")
    p.add_argument("--max-tokens", type=int, default=256)
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--model", default=None, help="имя модели (по умолчанию — первая из /v1/models)")
    p.add_argument("--tag", default=None, help="метка прогона (для имён файлов отчёта)")
    p.add_argument("--outdir", default=os.path.join(REPO_ROOT, "results"))
    p.add_argument("--margin", type=int, default=64, help="запас контекста (токенов)")
    p.add_argument("--ctx-limit", type=int, default=0,
                   help="макс. контекст движка (n_ctx); ограничивает длину промпта "
                        "для длин, близких к лимиту (prompt+completion <= n_ctx)")
    p.add_argument("--seed", type=int, default=20261219, help="базовый сид корпуса (воспроизводимость)")
    p.add_argument("--sample-period", type=float, default=1.0, help="период опроса VRAM/power, с")
    p.add_argument("--timeout", type=float, default=900.0, help="таймаут socket-операций, с")
    p.add_argument("--container", default="rocm6-ubuntu22", help="podman-контейнер с rocm-smi")
    p.add_argument("--power-source", choices=("auto", "rocm-smi", "sysfs"), default="auto")
    p.add_argument("--no-timings-probe", dest="timings_probe", action="store_false",
                   help="не делать отдельный non-stream запрос на server-timings")
    p.set_defaults(timings_probe=True)
    args = p.parse_args()

    lengths = []
    for tok in args.lengths.split(","):
        tok = tok.strip()
        if tok:
            lengths.append(int(tok))
    if not lengths:
        p.error("--lengths пуст")
    for L in lengths:
        if L <= args.max_tokens + args.margin:
            p.error(f"длина {L} мала для max_tokens={args.max_tokens} + margin={args.margin}")

    tag = args.tag or datetime.now().strftime("bench-%Y%m%d-%H%M%S")
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    os.makedirs(args.outdir, exist_ok=True)
    md_path = os.path.join(args.outdir, f"{tag}-{ts}.md")
    json_path = os.path.join(args.outdir, f"{tag}-{ts}.json")

    log(f"Старт: tag={tag}, длины={lengths}, runs={args.runs}, max_tokens={args.max_tokens}")
    try:
        model = args.model or get_model(args.base_url, 30)
        args.model_resolved = model
        log(f"Модель: {model}")
    except Exception as exc:
        log(f"ОШИБКА: сервер недоступен ({exc})")
        return 1

    env = env_snapshot(args.base_url, args.container)
    log(f"Окружение: server pid={env.get('server_pid')}, ROCm={env.get('rocm_version')}")

    cards = discover_vram_cards()
    if not cards:
        log("ПРЕДУПРЕЖДЕНИЕ: не найдено ни одного mem_info_vram_used — VRAM-пик не будет измерен")
    power = PowerReader(args.power_source, args.container, cards)
    sampler = TelemetrySampler(args.sample_period, power)
    sampler.start()

    # Калибровка
    try:
        calib = calibrate(args.base_url, model, args, log)
        log(f"Калибровка: {calib[0]:.6f} ток/симв (b={calib[1]:.1f})")
    except Exception as exc:
        log(f"ОШИБКА калибровки: {exc}")
        sampler.stop()
        return 1

    results_by_len: dict[int, list[dict]] = {}
    stats_by_len: dict[int, dict] = {}
    any_error = False

    for li, L in enumerate(lengths):
        target_prompt = L - args.max_tokens - args.margin
        if args.ctx_limit:
            safe_cap = args.ctx_limit - args.max_tokens - 512
            if target_prompt > safe_cap:
                log(f"=== Длина {L}: целевой промпт ограничен {target_prompt} → {safe_cap} "
                    f"(лимит контекста движка {args.ctx_limit}) ===")
                target_prompt = safe_cap
        log(f"=== Длина {L}: целевой промпт ~{target_prompt} токенов ===")
        rows: list[dict] = []

        # --- калибровка + прогрев по токенайзеру самого движка ---
        # Линейная калибровка (a, b) плохо экстраполируется на длинные тексты
        # (~1.4% занижение на 130K токенов), поэтому используем точную обратную
        # связь: ответ 400 "prompt (N tokens)" — движок сам считает токены.
        chars = max(256, int((target_prompt - calib[1]) / calib[0]))
        warm_ok = False
        max_attempts = max(3, args.warmups + 2)
        for w in range(1, max_attempts + 1):
            seed_w = args.seed + li * 100000 + 9999
            text_w = build_corpus(seed_w, chars) + INSTRUCTION
            log(f"  прогрев {w}/{max_attempts}: отправка ({chars} симв.)…")
            r = run_measurement(args.base_url, model, text_w, args, sampler,
                                f"warmup {w}", log)
            if not r.get("ok"):
                err = str(r.get("error") or "")
                m = re.search(r"prompt \((\d+) tokens\)", err)
                if m:  # движок отклонил 'exceeds' — сам насчитал токены
                    actual = int(m.group(1))
                    new_chars = max(1000, int(chars * target_prompt / actual))
                    log(f"  движок насчитал {actual} ток (цель {target_prompt}) — "
                        f"пересчёт корпуса: {chars} → {new_chars} симв.")
                    chars = new_chars
                    continue
                log(f"  прогрев {w}: ОШИБКА {err}")
                break
            actual = r.get("prompt_tokens") or 0
            dev = abs(actual - target_prompt) / max(1, target_prompt)
            log(f"  прогрев {w}: prompt_tokens={actual} (цель {target_prompt}, "
                f"отклонение {dev:.2%}), TTFT={fmt(r.get('ttft_s'), 2)}с")
            if dev <= 0.005 or w == max_attempts:
                warm_ok = True
                break
            new_chars = max(1000, int(chars * target_prompt / actual)) if actual else chars
            if new_chars == chars:
                warm_ok = True
                break
            log(f"  отклонение > 0.5% — пересчёт корпуса: {chars} → {new_chars} симв.")
            chars = new_chars
        if not warm_ok:
            log("  ПРЕДУПРЕЖДЕНИЕ: длина промпта не сошлась — продолжаю с фактическими")

        # --- server-timings probe (non-stream, холодный промпт) ---
        if args.timings_probe:
            seed_p = args.seed + li * 100000 + 88888
            text_p = build_corpus(seed_p, chars) + INSTRUCTION
            log(f"  timings-probe (non-stream)…")
            try:
                payload = {"model": model, "messages": [{"role": "user", "content": text_p}],
                           "max_tokens": args.max_tokens, "temperature": args.temperature,
                           "stream": False}
                rp = chat_request(args.base_url, payload, args.timeout, stream=False)
                tim = rp.get("timings") or {}
                rows.append({"ok": True, "label": "timings-probe", "probe": True,
                             "prompt_tokens": rp.get("prompt_tokens"),
                             "cached_tokens": rp.get("cached_tokens"),
                             "tokens": rp.get("tokens"), "finish_reason": rp.get("finish_reason"),
                             "ttft_s": rp.get("ttft_s"), "total_s": rp.get("total_s"),
                             "server_timings": {
                                 "prefill_tok_s": tim.get("prompt_per_second"),
                                 "decode_tok_s": tim.get("predicted_per_second"),
                                 "prompt_ms": tim.get("prompt_ms"),
                                 "predicted_ms": tim.get("predicted_ms"),
                                 "draft_n": tim.get("draft_n"),
                                 "draft_accepted": tim.get("draft_n_accepted"),
                             } if tim else None,
                             "power_avg_w": None, "wh_per_1000tok": None,
                             "vram_peak_total_gb": None,
                             "prefill_client_tok_s": None, "decode_client_tok_s": None})
                log(f"  timings-probe: prefill={fmt(tim.get('prompt_per_second'))} tok/s, "
                    f"decode={fmt(tim.get('predicted_per_second'))} tok/s")
            except Exception as exc:
                log(f"  timings-probe: ОШИБКА {exc}")

        # --- замеры (с самовосстановлением: 400 'exceeds' → пересчёт корпуса) ---
        for run_i in range(1, args.runs + 1):
            seed_r = args.seed + li * 100000 + run_i
            text_r = build_corpus(seed_r, chars) + INSTRUCTION
            r = run_measurement(args.base_url, model, text_r, args, sampler,
                                f"run {run_i}/{args.runs}", log)
            retry = 0
            while not r.get("ok") and retry < 2:
                err = str(r.get("error") or "")
                m = re.search(r"prompt \((\d+) tokens\)", err)
                if not m:
                    break
                actual = int(m.group(1))
                new_chars = max(1000, int(chars * target_prompt / actual))
                if new_chars == chars:
                    break
                log(f"  run {run_i}: движок насчитал {actual} ток — "
                    f"пересчёт корпуса {chars} → {new_chars}, повторная отправка")
                chars = new_chars
                text_r = build_corpus(seed_r, chars) + INSTRUCTION
                r = run_measurement(args.base_url, model, text_r, args, sampler,
                                    f"run {run_i}/{args.runs}", log)
                retry += 1
            if r.get("ok"):
                log(f"  run {run_i}/{args.runs}: prompt={r.get('prompt_tokens')} cached={r.get('cached_tokens')} "
                    f"TTFT={fmt(r.get('ttft_s'), 2)}с prefill={fmt(r.get('prefill_client_tok_s'))} "
                    f"decode={fmt(r.get('decode_client_tok_s'))} tok/s "
                    f"VRAMпик={fmt(r.get('vram_peak_total_gb'), 2)}ГБ Вт={fmt(r.get('power_avg_w'))} "
                    f"finish={r.get('finish_reason')}")
            else:
                any_error = True
                log(f"  run {run_i}/{args.runs}: ОШИБКА {r.get('error')}")
            rows.append(r)

        results_by_len[L] = rows
        meas = [r for r in rows if r.get("ok") and not r.get("probe")]
        if meas:
            stats_by_len[L] = {
                "prefill": summarize([r["prefill_client_tok_s"] for r in meas if r.get("prefill_client_tok_s")]),
                "decode": summarize([r["decode_client_tok_s"] for r in meas if r.get("decode_client_tok_s")]),
                "vram_gb": summarize([r["vram_peak_total_gb"] for r in meas if r.get("vram_peak_total_gb")]),
                "wh1000": summarize([r["wh_per_1000tok"] for r in meas if r.get("wh_per_1000tok") is not None]),
                "server": {
                    "prefill": statistics.fmean([r["server_timings"]["prefill_tok_s"] for r in meas
                                                 if r.get("server_timings", {}) and r["server_timings"].get("prefill_tok_s")] or [float("nan")]),
                    "decode": statistics.fmean([r["server_timings"]["decode_tok_s"] for r in meas
                                                if r.get("server_timings", {}) and r["server_timings"].get("decode_tok_s")] or [float("nan")]),
                    "draft_acc_pct": (100.0 * sum(r["server_timings"].get("draft_accepted") or 0 for r in meas)
                                      / max(1, sum(r["server_timings"].get("draft_n") or 0 for r in meas))),
                } if any(r.get("server_timings", {}) and r["server_timings"].get("prefill_tok_s") for r in meas) else None,
            }

    sampler.stop()

    md = render_markdown(tag, env, args, results_by_len, calib, stats_by_len)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    raw = {
        "tag": tag, "version": __version__, "env": env,
        "args": {k: v for k, v in vars(args).items()},
        "calibration": {"tokens_per_char": calib[0], "intercept": calib[1]},
        "results": {str(k): v for k, v in results_by_len.items()},
        "stats": {str(k): v for k, v in stats_by_len.items()},
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=1, default=str)

    log(f"Отчёт:   {md_path}")
    log(f"Данные: {json_path}")
    print()
    print(md)
    return 1 if any_error else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nПрервано пользователем.", file=sys.stderr)
        sys.exit(130)