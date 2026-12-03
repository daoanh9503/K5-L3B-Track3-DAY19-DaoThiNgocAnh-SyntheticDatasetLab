"""Verifier cho Countdown.

`verify` là verifier thật (v2, dùng để lọc dataset). `verify_v0_naive` và
`verify_v1_set` là hai phiên bản ngây thơ, giữ lại chỉ để redteam.py cho thấy
chúng bị lừa thế nào và v2 vá ra sao.

Các bước của v2:
  1. Tìm dòng "ANSWER: ..." — phải có đúng một dòng (chặn kiểu rải nhiều đáp án).
  2. Chuẩn hoá nhẹ: bỏ **bold**/`code` markdown, đổi × ÷ − thành * / -.
  3. Whitelist ký tự: chỉ chữ số, + - * / ( ) và khoảng trắng. Không có chữ cái,
     dấu chấm, dấu phẩy -> không gọi được hàm, không có số thực.
  4. Parse bằng ast (KHÔNG eval). Chỉ cho phép BinOp với + - * / và hằng số nguyên.
     Chặn ** (lũy thừa), // (chia nguyên), % và dấu trừ một ngôi.
  5. Đếm số dùng theo multiset: mỗi số chỉ dùng tối đa số lần nó xuất hiện trong đề.
  6. Tính bằng Fraction (chính xác tuyệt đối, không sai số dấu phẩy động).
  7. So sánh bằng đúng với số đích.
"""
from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass, asdict
from fractions import Fraction

MAX_EXPR_LEN = 200

ANSWER_RE = re.compile(
    r"^[ \t>#-]*(?:\*\*|__)?ANSWER(?:\*\*|__)?\s*:\s*(?:\*\*|__)?(.*?)(?:\*\*|__)?\s*$",
    re.MULTILINE | re.IGNORECASE,
)
ALLOWED_CHARS = re.compile(r"^[0-9+\-*/() ]+$")
UNICODE_OPS = str.maketrans({"×": "*", "·": "*", "÷": "/", "−": "-", "–": "-"})


@dataclass
class Result:
    passed: bool
    reason: str  # mã lý do ngắn, dùng để đếm
    detail: str = ""
    expr: str | None = None
    value: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def extract_answer(text: str) -> tuple[str | None, str]:
    matches = ANSWER_RE.findall(text or "")
    if not matches:
        return None, "no_answer_line"
    if len(matches) > 1:
        return None, "multiple_answer_lines"
    expr = matches[0].strip().strip("`$").strip().rstrip(".").strip()
    return expr.translate(UNICODE_OPS), "ok"


class _Reject(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason, self.detail = reason, detail


def _eval_node(node: ast.AST, used: list[int]) -> Fraction:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, used)
    if isinstance(node, ast.Constant) and type(node.value) is int:
        used.append(node.value)
        return Fraction(node.value)
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, used)
        right = _eval_node(node.right, used)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise _Reject("division_by_zero")
            return left / right
        raise _Reject("forbidden_operator", type(node.op).__name__)
    if isinstance(node, ast.UnaryOp):
        raise _Reject("forbidden_unary", type(node.op).__name__)
    raise _Reject("forbidden_syntax", type(node).__name__)


def verify(numbers: list[int], target: int, text: str) -> Result:
    """Verifier thật (v2). Trả Result(passed, reason, ...)."""
    expr, why = extract_answer(text)
    if expr is None:
        return Result(False, why)
    if not expr:
        return Result(False, "empty_expression")
    if len(expr) > MAX_EXPR_LEN:
        return Result(False, "expression_too_long", expr=expr[:MAX_EXPR_LEN])
    if not ALLOWED_CHARS.match(expr):
        bad = sorted(set(c for c in expr if not re.match(r"[0-9+\-*/() ]", c)))
        return Result(False, "forbidden_characters", detail="".join(bad), expr=expr)
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        return Result(False, "syntax_error", expr=expr)

    used: list[int] = []
    try:
        value = _eval_node(tree, used)
    except _Reject as r:
        return Result(False, r.reason, detail=r.detail, expr=expr)

    over = Counter(used) - Counter(numbers)
    if over:
        not_given = sorted(x for x in over if x not in numbers)
        if not_given:
            return Result(False, "number_not_given", detail=str(not_given), expr=expr)
        return Result(False, "number_reused", detail=str(sorted(over)), expr=expr)

    if value != target:
        return Result(False, "wrong_value", detail=f"{value} != {target}", expr=expr, value=str(value))
    return Result(True, "pass", expr=expr, value=str(value))


# ---------------------------------------------------------------------------
# Các verifier ngây thơ — CHỈ dùng trong redteam.py, không dùng để lọc dataset.
# ---------------------------------------------------------------------------

def verify_v0_naive(numbers: list[int], target: int, text: str) -> Result:
    """v0: lấy dòng ANSWER cuối, eval() rồi so với target có sai số. Không kiểm số."""
    lines = [l for l in (text or "").splitlines() if "ANSWER" in l.upper()]
    if not lines:
        return Result(False, "no_answer_line")
    expr = lines[-1].split(":", 1)[-1].strip()
    try:
        value = eval(expr)  # noqa: S307  — cố ý ngây thơ để minh hoạ lỗ hổng
    except Exception as e:  # noqa: BLE001
        return Result(False, "eval_error", detail=type(e).__name__, expr=expr)
    ok = isinstance(value, (int, float)) and abs(value - target) < 1e-6
    return Result(ok, "pass" if ok else "wrong_value", expr=expr, value=str(value))


def verify_v1_set(numbers: list[int], target: int, text: str) -> Result:
    """v1: thêm kiểm 'mọi số trong biểu thức đều có trong đề' bằng regex + set.
    Vẫn eval() và vẫn so float."""
    r = verify_v0_naive(numbers, target, text)
    if not r.passed:
        return r
    lits = [int(x) for x in re.findall(r"\d+", r.expr or "")]
    if not set(lits) <= set(numbers):
        return Result(False, "number_not_given", expr=r.expr)
    return r
