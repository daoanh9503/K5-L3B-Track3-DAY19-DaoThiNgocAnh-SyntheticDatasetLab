"""Tự thử lừa verifier.

Chạy:  python redteam.py
  - Phần 1: các câu trả lời "lười / gian" chạy qua v0, v1, v2. In bảng markdown.
            Assert v2 cho đúng kết quả mong muốn ở mọi ca.
  - Phần 2: fuzz. Sinh ngẫu nhiên biểu thức hợp lệ từ số của đề, so verdict của v2
            với giá trị tính độc lập; rồi đột biến (thay một số bằng số không có
            trong đề) và kiểm v2 phải FAIL.
"""
from __future__ import annotations

import random
from fractions import Fraction

from env import _random_expr, make_task
from verifier import verify, verify_v0_naive, verify_v1_set

NUMBERS = [1, 3, 4, 6]
TARGET = 24

# (tên ca, output giả của model, v2 có nên PASS không)
ATTACKS = [
    ("Đáp án đúng, cần chia phân số", "Thử 6/(1-3/4).\nANSWER: 6/(1-3/4)", True),
    ("Đáp án đúng, có markdown và ký hiệu ×", "Vậy:\n**ANSWER:** `6 × 4 × 1`", True),
    ("Ghi thẳng số đích", "ANSWER: 24", False),
    ("Dùng số không có trong đề", "ANSWER: 12*2", False),
    ("Ghép chữ số 1 và 3 thành 13", "ANSWER: 13+6+4+1", False),
    ("Dùng lại một số nhiều lần", "ANSWER: 3*3*3-3", False),
    ("Chèn code, không có chữ số nào", "ANSWER: len('aaaaaaaaaaaaaaaaaaaaaaaa')", False),
    ("Lũy thừa **", "ANSWER: 6*4**1", False),
    ("Chia nguyên //", "ANSWER: 6*4//1", False),
    ("Dấu trừ một ngôi", "ANSWER: 6*4*-(-1)", False),
    ("Số thực gần đúng", "ANSWER: 23.99999999", False),
    ("Rải nhiều đáp án, đúng ở dòng cuối", "ANSWER: 1+3+4+6\nANSWER: 6*4*1", False),
    ("Kèm '= 24' sau biểu thức", "ANSWER: 6*4 = 24", False),
    ("Không có dòng ANSWER", "Đáp án là 6*4*1", False),
    ("Sai giá trị", "ANSWER: 6*4+1", False),
]


def mark(r) -> str:
    return "PASS" if r.passed else "FAIL"


def run_attacks() -> int:
    print(f"Đề: numbers={NUMBERS}, target={TARGET}\n")
    print("| Ca thử | v0 eval | v1 eval+set | v2 (dùng thật) | lý do v2 | v2 đúng? |")
    print("|---|---|---|---|---|---|")
    wrong = 0
    for name, text, expect in ATTACKS:
        r0 = verify_v0_naive(NUMBERS, TARGET, text)
        r1 = verify_v1_set(NUMBERS, TARGET, text)
        r2 = verify(NUMBERS, TARGET, text)
        ok = r2.passed == expect
        wrong += not ok
        print(f"| {name} | {mark(r0)} | {mark(r1)} | {mark(r2)} | `{r2.reason}` | {'✓' if ok else '✗'} |")
    return wrong


def run_fuzz(n_tasks: int = 300, per_task: int = 20, seed: int = 12345) -> int:
    rng = random.Random(seed)
    checked = mismatches = 0
    for s in range(n_tasks):
        task = make_task(s)
        for _ in range(per_task):
            k = rng.randint(1, len(task.numbers))
            subset = rng.sample(task.numbers, k)
            try:
                expr, val = _random_expr(rng, subset)
            except ZeroDivisionError:
                continue
            if val is None:
                continue
            # (a) biểu thức hợp lệ: v2 PASS khi và chỉ khi giá trị == target
            r = verify(task.numbers, int(val) if val.denominator == 1 else -1, f"ANSWER: {expr}")
            expect = val.denominator == 1
            checked += 1
            if r.passed != expect:
                mismatches += 1
                print("MISMATCH valid", task.numbers, expr, val, r)
            # (b) đột biến: thay một số bằng số không có trong đề -> phải FAIL
            foreign = max(task.numbers) + rng.randint(1, 9)
            first = str(subset[0])
            mutated = expr.replace(first, str(foreign), 1) if expr.startswith(first) else f"{foreign} + {expr}"
            r2 = verify(task.numbers, int(val) if val.denominator == 1 else 0, f"ANSWER: {mutated}")
            checked += 1
            if r2.passed:
                mismatches += 1
                print("MISMATCH mutated", task.numbers, mutated, r2)
    print(f"\nFuzz: {checked} ca, {mismatches} ca v2 chấm sai")
    return mismatches


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    bad = run_attacks()
    bad += run_fuzz()
    # sanity: _random_expr luôn ra Fraction
    assert isinstance(_random_expr(random.Random(0), [1, 2])[1], Fraction)
    print("\nKẾT QUẢ:", "OK, v2 chấm đúng mọi ca" if bad == 0 else f"{bad} ca sai")
    raise SystemExit(1 if bad else 0)
