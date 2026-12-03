"""Countdown environment.

Task: cho một danh sách số và một số đích. Model phải viết một biểu thức chỉ dùng
+ - * / và dấu ngoặc, mỗi số đã cho dùng tối đa một lần, có giá trị đúng bằng số đích.

    env = CountdownEnv()
    obs = env.reset(seed=7)            # cùng seed -> cùng task
    obs, reward, done, info = env.step(model_text)

Task luôn giải được: số đích được tạo bằng cách dựng ngẫu nhiên một biểu thức
từ chính các số đã cho, biểu thức đó được lưu làm lời giải tham chiếu.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, asdict
from fractions import Fraction

from verifier import verify

# Độ khó theo level: (số lượng số, khoảng giá trị mỗi số, khoảng số đích)
LEVELS = {
    1: dict(n=4, lo=1, hi=13, tmin=20, tmax=100),
    2: dict(n=5, lo=1, hi=25, tmin=50, tmax=300),
    3: dict(n=6, lo=1, hi=50, tmin=100, tmax=999),
}

OPS = ["+", "-", "*", "/"]


@dataclass
class Task:
    seed: int
    level: int
    numbers: list[int]
    target: int
    reference: str  # một lời giải đúng, dùng để chứng minh task giải được

    def to_dict(self) -> dict:
        return asdict(self)


def _random_expr(rng: random.Random, nums: list[int]) -> tuple[str, Fraction]:
    """Ghép ngẫu nhiên các số thành một cây biểu thức nhị phân."""
    items = [(str(x), Fraction(x)) for x in nums]
    while len(items) > 1:
        i, j = rng.sample(range(len(items)), 2)
        (ea, va), (eb, vb) = items[i], items[j]
        op = rng.choice(OPS)
        if op == "/" and vb == 0:
            op = "+"
        val = {"+": va + vb, "-": va - vb, "*": va * vb, "/": va / vb if vb else None}[op]
        items = [it for k, it in enumerate(items) if k not in (i, j)]
        items.append((f"({ea} {op} {eb})", val))
    expr, val = items[0]
    if expr.startswith("(") and expr.endswith(")"):
        expr = expr[1:-1]
    return expr, val


def make_task(seed: int, level: int | None = None) -> Task:
    rng = random.Random(seed)
    if level is None:
        level = 1 + seed % len(LEVELS)
    cfg = LEVELS[level]
    for _ in range(10_000):
        numbers = [rng.randint(cfg["lo"], cfg["hi"]) for _ in range(cfg["n"])]
        # lời giải tham chiếu dùng ít nhất 3 số để task không quá tầm thường
        k = rng.randint(3, cfg["n"])
        subset = rng.sample(numbers, k)
        expr, val = _random_expr(rng, subset)
        if val.denominator != 1:
            continue
        target = int(val)
        if not (cfg["tmin"] <= target <= cfg["tmax"]) or target in numbers:
            continue
        task = Task(seed=seed, level=level, numbers=sorted(numbers), target=target, reference=expr)
        # tự kiểm: lời giải tham chiếu phải qua verifier
        assert verify(task.numbers, task.target, f"ANSWER: {expr}").passed, expr
        return task
    raise RuntimeError(f"không sinh được task cho seed={seed}")


PROMPT_TEMPLATE = """Cho các số: {numbers}
Số đích: {target}

Hãy viết một biểu thức chỉ dùng các phép + - * / và dấu ngoặc, có giá trị ĐÚNG BẰNG {target}.
Luật:
- Mỗi số đã cho dùng tối đa một lần (không bắt buộc dùng hết).
- Không dùng số nào khác, không ghép chữ số (ví dụ 2 và 5 không thành 25), không dùng dấu trừ đứng đầu (số âm), không dùng lũy thừa.
- Phép chia là chia chính xác (có thể ra phân số ở bước trung gian).

Suy nghĩ ngắn gọn, rồi kết thúc bằng ĐÚNG MỘT dòng theo dạng:
ANSWER: <biểu thức>"""


def render_prompt(task: Task) -> str:
    return PROMPT_TEMPLATE.format(numbers=", ".join(map(str, task.numbers)), target=task.target)


class CountdownEnv:
    """Environment một bước: reset() ra đề, step(text) chấm câu trả lời."""

    def __init__(self, level: int | None = None):
        self.level = level
        self.task: Task | None = None
        self.done = True

    def reset(self, seed: int) -> dict:
        self.task = make_task(seed, self.level)
        self.done = False
        return {"prompt": render_prompt(self.task), "task": self.task.to_dict()}

    def step(self, action: str):
        if self.task is None or self.done:
            raise RuntimeError("gọi reset() trước step()")
        result = verify(self.task.numbers, self.task.target, action)
        self.done = True
        reward = 1.0 if result.passed else 0.0
        return None, reward, True, result.to_dict()


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    env = CountdownEnv()
    for s in range(3):
        obs = env.reset(s)
        print(obs["prompt"], "\n  reference:", obs["task"]["reference"], "\n")
