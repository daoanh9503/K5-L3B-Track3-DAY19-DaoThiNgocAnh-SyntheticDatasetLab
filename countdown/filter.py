"""Chấm lại mọi output thô bằng verifier v2, lọc, và đếm số liệu.

Hoàn toàn deterministic: chạy lại trên cùng file thô luôn ra cùng con số.

  python filter.py                                   # data/raw_runs.jsonl -> data/
  python filter.py --raw data/raw_baseline.jsonl --prefix baseline_

Đầu ra:
  data/<prefix>dataset.jsonl   mẫu được giữ (PASS, đã bỏ trùng trong cùng task)
  data/<prefix>rejected.jsonl  mẫu bị loại, kèm mã lý do
  data/<prefix>stats.json      toàn bộ số liệu in ra màn hình
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from verifier import verify


def canon(expr: str) -> str:
    return "".join(expr.split())


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw_runs.jsonl")
    ap.add_argument("--outdir", default="data")
    ap.add_argument("--prefix", default="")
    args = ap.parse_args()

    raw = [json.loads(l) for l in Path(args.raw).read_text(encoding="utf-8").splitlines() if l.strip()]

    # nếu chạy lại generate sau lỗi API, một (seed, sample_idx) có thể có bản lỗi + bản thành công:
    # chỉ giữ bản cuối cùng của mỗi lượt
    latest: dict[tuple[int, int], dict] = {}
    for rec in raw:
        latest[(rec["seed"], rec["sample_idx"])] = rec
    runs = [latest[k] for k in sorted(latest)]

    kept, rejected = [], []
    reasons = Counter()
    seen: set[tuple[int, str]] = set()
    per_task = defaultdict(lambda: {"pass": 0, "scored": 0, "level": None})
    per_level = defaultdict(lambda: {"pass": 0, "scored": 0})
    api_errors = 0

    for rec in runs:
        base = {k: rec[k] for k in ("run_id", "seed", "sample_idx", "level", "numbers", "target",
                                     "model", "prompt", "response")}
        if rec.get("error") is not None:
            api_errors += 1
            reasons["api_error"] += 1
            rejected.append({**base, "reason": "api_error", "detail": rec["error"][:200]})
            continue

        res = verify(rec["numbers"], rec["target"], rec["response"])
        if res.passed and rec.get("finish_reason") == "length":
            # output bị cắt giữa chừng: dòng ANSWER có thể chưa viết xong -> không tin
            res = type(res)(False, "truncated_answer_unreliable", expr=res.expr, value=res.value)
        t = per_task[rec["seed"]]
        t["level"] = rec["level"]
        t["scored"] += 1
        per_level[rec["level"]]["scored"] += 1
        if res.passed:
            t["pass"] += 1
            per_level[rec["level"]]["pass"] += 1
            key = (rec["seed"], canon(res.expr))
            if key in seen:
                reasons["duplicate"] += 1
                rejected.append({**base, "reason": "duplicate", "detail": "trùng biểu thức đã giữ cho cùng task",
                                 "answer": res.expr})
                continue
            seen.add(key)
            kept.append({**base, "answer": res.expr, "finish_reason": rec.get("finish_reason")})
        else:
            if rec.get("finish_reason") == "length" and res.reason == "no_answer_line":
                reason = "truncated_no_answer"
            else:
                reason = res.reason
            reasons[reason] += 1
            rejected.append({**base, "reason": reason, "detail": res.detail, "answer": res.expr})

    scored = len(runs) - api_errors
    n_pass = sum(t["pass"] for t in per_task.values())
    tasks = list(per_task.values())
    mixed = sum(1 for t in tasks if 0 < t["pass"] < t["scored"])
    all_pass = sum(1 for t in tasks if t["scored"] and t["pass"] == t["scored"])
    all_fail = sum(1 for t in tasks if t["scored"] and t["pass"] == 0)

    stats = {
        "raw_file": args.raw,
        "raw_lines": len(raw),
        "runs": len(runs),
        "api_errors": api_errors,
        "scored": scored,
        "pass": n_pass,
        "pass_rate": round(n_pass / scored, 4) if scored else None,
        "kept": len(kept),
        "rejected": len(rejected),
        "reject_reasons": dict(reasons.most_common()),
        "tasks": len(tasks),
        "tasks_all_pass": all_pass,
        "tasks_all_fail": all_fail,
        "tasks_mixed": mixed,
        "per_level": {
            str(lv): {**v, "pass_rate": round(v["pass"] / v["scored"], 4) if v["scored"] else None}
            for lv, v in sorted(per_level.items())
        },
    }

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    p = args.prefix
    with (outdir / f"{p}dataset.jsonl").open("w", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (outdir / f"{p}rejected.jsonl").open("w", encoding="utf-8") as f:
        for r in rejected:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (outdir / f"{p}stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(stats, ensure_ascii=False, indent=2))
    assert stats["kept"] + stats["rejected"] == stats["runs"], "số giữ + số loại phải bằng số lượt"


if __name__ == "__main__":
    main()
