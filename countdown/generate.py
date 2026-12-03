"""Cho model chạy trong environment nhiều lượt, ghi MỌI output thô ra JSONL.

Không lọc ở đây. Việc chấm và lọc nằm ở filter.py để người khác tính lại số liệu
từ file thô mà không cần gọi API.

Ví dụ:
  # Gemini free tier qua endpoint tương thích OpenAI (cần biến môi trường GEMINI_API_KEY)
  python generate.py --n-tasks 60 --k 4 --model gemini-3.5-flash-lite

  # Model local qua Ollama (miễn phí, không cần key)
  python generate.py --base-url http://localhost:11434/v1 --api-key-env NONE --model qwen2.5:1.5b

  # Baseline offline: "model" đoán biểu thức ngẫu nhiên — để thử pipeline
  python generate.py --policy random --out data/raw_baseline.jsonl

Chạy lại cùng lệnh sẽ tiếp tục từ chỗ dừng (bỏ qua các lượt đã có output).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

try:  # dùng kho chứng chỉ của hệ điều hành (cần khi có proxy/VPN như Cloudflare WARP)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from env import CountdownEnv, _random_expr

GEMINI_OPENAI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"


def call_chat(base_url: str, api_key: str | None, model: str, prompt: str,
              temperature: float, max_tokens: int, retries: int = 6) -> dict:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    delay = 10.0
    last_err = ""
    for _ in range(retries):
        try:
            r = requests.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers,
                              json=body, timeout=120)
        except requests.RequestException as e:
            last_err = f"{type(e).__name__}: {e}"
        else:
            if r.status_code == 200:
                data = r.json()
                choice = data["choices"][0]
                return {
                    "response": choice["message"].get("content") or "",
                    "finish_reason": choice.get("finish_reason"),
                    "usage": data.get("usage"),
                    "error": None,
                }
            last_err = f"HTTP {r.status_code}: {r.text[:300]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        print(f"  retry sau {delay:.0f}s ({last_err[:80]})", file=sys.stderr)
        time.sleep(delay)
        delay = min(delay * 2, 120)
    return {"response": None, "finish_reason": None, "usage": None, "error": last_err}


def random_policy(task: dict, rng: random.Random) -> dict:
    """Baseline không dùng model: ghép ngẫu nhiên vài số đã cho."""
    nums = task["numbers"]
    subset = rng.sample(nums, rng.randint(2, len(nums)))
    expr, _ = _random_expr(rng, subset)
    return {"response": f"Đoán ngẫu nhiên.\nANSWER: {expr}", "finish_reason": "stop",
            "usage": None, "error": None}


def load_done(path: Path) -> set[tuple[int, int]]:
    done = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if rec.get("error") is None:
                    done.add((rec["seed"], rec["sample_idx"]))
    return done


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", choices=["model", "random"], default="model")
    ap.add_argument("--model", default="gemini-3.5-flash-lite")
    ap.add_argument("--base-url", default=GEMINI_OPENAI_BASE)
    ap.add_argument("--api-key-env", default="GEMINI_API_KEY",
                    help="tên biến môi trường chứa key; NONE nếu không cần key")
    ap.add_argument("--n-tasks", type=int, default=60)
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--seed-start", type=int, default=1000)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--rpm", type=float, default=12, help="giới hạn request/phút (free tier)")
    ap.add_argument("--out", default="data/raw_runs.jsonl")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(out)

    api_key = None
    if args.policy == "model" and args.api_key_env != "NONE":
        api_key = os.environ.get(args.api_key_env)
        if not api_key:
            sys.exit(f"Thiếu biến môi trường {args.api_key_env}")

    env = CountdownEnv()
    rng = random.Random(0)
    model_name = args.model if args.policy == "model" else "random-baseline"
    min_gap = 60.0 / args.rpm if args.policy == "model" else 0.0
    last_call = 0.0
    n_new = n_err = 0

    with out.open("a", encoding="utf-8") as f:
        for seed in range(args.seed_start, args.seed_start + args.n_tasks):
            obs = env.reset(seed)
            task = obs["task"]
            for i in range(args.k):
                if (seed, i) in done:
                    continue
                if args.policy == "random":
                    res = random_policy(task, rng)
                else:
                    wait = min_gap - (time.time() - last_call)
                    if wait > 0:
                        time.sleep(wait)
                    last_call = time.time()
                    res = call_chat(args.base_url, api_key, args.model, obs["prompt"],
                                    args.temperature, args.max_tokens)
                rec = {
                    "run_id": f"{model_name}|{seed}|{i}",
                    "seed": seed,
                    "sample_idx": i,
                    "level": task["level"],
                    "numbers": task["numbers"],
                    "target": task["target"],
                    "reference": task["reference"],
                    "prompt": obs["prompt"],
                    "model": model_name,
                    "temperature": args.temperature,
                    **res,
                    "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                n_new += 1
                n_err += res["error"] is not None
                status = "ERR" if res["error"] else "ok"
                print(f"seed={seed} L{task['level']} #{i}: {status}")
    print(f"\nXong: {n_new} lượt mới ghi vào {out} ({n_err} lỗi API).")


if __name__ == "__main__":
    main()
