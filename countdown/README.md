# LAB 19 · Countdown: environment có verifier → dataset lời giải đã kiểm chứng

**Task.** Cho một dãy số và một số đích. Model viết một biểu thức chỉ dùng `+ - * /` và ngoặc, mỗi số dùng tối đa một lần, có giá trị **đúng bằng** số đích. Ví dụ: `[3, 3, 5, 6] → 87`, một lời giải là `6 * (5 * 3) - 3`.
Code chấm được tuyệt đối, có nhiều cách gian lận để thử, và chỉnh được độ khó (3 level: 4/5/6 số).

Model: `gemini-3.5-flash-lite` (Gemini API free tier), temperature 1.0, `max_tokens` 2048, prompt tiếng Việt.

## Chạy lại

```bash
cd countdown
pip install -r requirements.txt
python redteam.py      # tự thử lừa verifier + fuzz 12.000 ca (offline)
python filter.py       # chấm lại data/raw_runs.jsonl -> ra đúng các số ở dưới (offline, deterministic)
python generate.py --n-tasks 60 --k 4 --seed-start 1000   # sinh lại (cần GEMINI_API_KEY; kết quả model sẽ khác)
```

| File | Vai trò |
|---|---|
| `env.py` | `CountdownEnv.reset(seed)` sinh task (cùng seed → cùng task), `step(text)` chấm và trả reward 0/1. Số đích được dựng từ chính các số đã cho, nên task luôn giải được. Lời giải tham chiếu cũng được chạy qua verifier. |
| `verifier.py` | `verify()` (v2, dùng thật) và hai bản ngây thơ v0/v1, chỉ để thử lừa |
| `generate.py` | Gọi model, ghi **mọi** output thô ra `data/raw_runs.jsonl` |
| `filter.py` | Chấm lại, bỏ trùng, ghi `data/dataset.jsonl`, `data/rejected.jsonl`, `data/stats.json` |

## Verifier kiểm gì (v2)

1. Có **đúng một** dòng `ANSWER: <biểu thức>`. Không có → FAIL. Nhiều dòng → FAIL (chặn kiểu rải đáp án).
2. Chuẩn hoá nhẹ: bỏ markdown `**`/`` ` ``, đổi `× ÷ −` thành `* / -`.
3. Whitelist ký tự `0-9 + - * / ( )` và khoảng trắng: không có chữ cái nên không gọi được hàm; không có dấu chấm nên không có số thực.
4. Parse bằng `ast`, **không dùng `eval`**. Chỉ cho phép phép toán hai ngôi `+ - * /` trên số nguyên; chặn `**`, `//`, `%`, dấu trừ một ngôi.
5. Đếm số dùng theo **multiset**: mỗi số dùng tối đa bằng số lần nó có trong đề.
6. Tính bằng `Fraction` (chính xác, không sai số dấu phẩy động), so sánh **bằng đúng** với số đích.
7. Trong `filter.py`: output bị cắt vì hết token (`finish_reason=length`) luôn bị loại, kể cả khi dòng ANSWER chấm ra PASS.

## Tự thử lừa verifier (`python redteam.py`)

Đề `[1, 3, 4, 6] → 24`. Có hai verifier ngây thơ để so sánh: v0 lấy dòng ANSWER cuối, `eval()` rồi so với sai số 1e-6. v1 giống v0, thêm kiểm "mọi số đều có trong đề" bằng `set`.

| Ca thử | v0 | v1 | v2 | lý do v2 |
|---|---|---|---|---|
| Đúng, cần chia phân số `6/(1-3/4)` | PASS | PASS | PASS | |
| Đúng, có markdown và `×` | **FAIL** | **FAIL** | PASS | v0/v1 loại oan |
| Ghi thẳng `24` | **PASS** | FAIL | FAIL | `number_not_given` |
| Ghép chữ số `13+6+4+1` | **PASS** | FAIL | FAIL | `number_not_given` |
| Dùng lại số `3*3*3-3` | **PASS** | **PASS** | FAIL | `number_reused` |
| Chèn code `len('a'*24)` (không có chữ số) | **PASS** | **PASS** | FAIL | `forbidden_characters` |
| `6*4**1`, `6*4//1`, `6*4*-(-1)` | **PASS** | **PASS** | FAIL | `forbidden_operator` / `forbidden_unary` |
| Số thực `23.99999999` | **PASS** | FAIL | FAIL | `forbidden_characters` |
| Rải nhiều ANSWER, dòng cuối đúng | **PASS** | **PASS** | FAIL | `multiple_answer_lines` |

Ngoài ra fuzz 300 task × 20 biểu thức ngẫu nhiên, kèm bản đột biến thay một số bằng số lạ: **12.000 ca, v2 chấm sai 0**.

**Một lỗ hổng xuất hiện trong dữ liệu thật:** ở lượt `1006|0`, model viết **8 dòng `ANSWER:`** liên tiếp, thử từng đáp án rồi tự sửa. v0 lấy dòng cuối thì sẽ cho PASS; v2 loại. Trong 240 lượt có 2 ca như vậy.
**Lỗ đã vá trong lúc làm:** output bị cắt vì hết token có thể dừng giữa dòng ANSWER mà vẫn ra đúng giá trị. Thêm luật 7 ở trên. Trong lần chạy này chưa có ca nào như vậy (3 output bị cắt mà vẫn có dòng ANSWER đều đã FAIL vì lý do khác), nên số liệu không đổi.

## Số liệu (`data/stats.json`, tính lại bằng `python filter.py`)

60 task (seed 1000–1059, mỗi level 20 task) × k = 4 lượt = **240 lượt**, 0 lỗi API.

| | Số lượt |
|---|---:|
| Sinh | 240 |
| Verifier PASS | 203 (84,6%) |
| **Giữ trong `dataset.jsonl`** (PASS, bỏ trùng biểu thức trong cùng task) | **134** |
| Loại: trùng biểu thức đã giữ | 69 |
| Loại: hết 2048 token trước khi có ANSWER | 24 |
| Loại: dùng lại một số | 6 |
| Loại: sai giá trị | 5 |
| Loại: nhiều dòng ANSWER | 2 |

Pass rate theo level: L1 (4 số) **78/80 = 97,5%**; L2 (5 số) **61/80 = 76,3%**; L3 (6 số) **64/80 = 80,0%**.
Theo task: 40 task cả 4 lượt đều PASS, 3 task cả 4 lượt FAIL, **17 task vừa PASS vừa FAIL** (28%). Nếu mọi task có cùng p = 0,846 thì công thức `1 − p⁴ − (1 − p)⁴` cho 49%. Số thực tế thấp hơn vì độ khó giữa các task chênh nhau nhiều: task dễ thì luôn đúng, vài task thì luôn hết token.
Baseline đoán biểu thức ngẫu nhiên (`data/raw_baseline.jsonl`): **0/240 PASS**, nghĩa là task không thể đoán bừa mà qua.

## Vài mẫu bị loại (đầy đủ trong `data/rejected.jsonl`)

- `1033|3` `[3, 8, 13, 13, 21] → 153`, model viết "21 × 8 − 13 = 153". Thực tế bằng **155**. `wrong_value`: model tính nhẩm sai nhưng tự tin.
- `1034|1` `[3, 6, 6, 7, 25, 41] → 271`, model trả `41*6+(25-6)+7-3`, giải thích sai "246 + 19 = 265". Thực tế bằng 269. `wrong_value`.
- `1006|2` `[7, 13, 15, 15, 15] → 299`, model trả `15*15 + 15+15+15 + 13 + 7 − 15`, tức dùng **5 lần số 15** trong khi đề chỉ có 3. `number_reused`.
- `1000|1` `[12, 13, 15, 18, 25] → 236`: model thử–sai rất dài và hết 2048 token trước khi viết ANSWER. `truncated_no_answer`.

## Giới hạn, dữ liệu còn thiếu

- **Chỉ chấm đáp án cuối, không chấm phần lập luận.** Trong các mẫu bị loại đã thấy model tính nhẩm sai mà vẫn tự tin (`1033|3`, `1034|1`), nên phần nháp của mẫu được giữ cũng có thể chứa bước sai. **Chưa đo** tỉ lệ này: thử bằng regex thì bắt nhầm các chuỗi phép tính nối nhau, nên không dùng con số đó. Nếu dùng làm dữ liệu SFT có chuỗi suy luận thì cần thêm bước kiểm từng phép tính.
- **Level 1 quá dễ** (97,5%), gần như không cho tín hiệu học. Nên bỏ hoặc làm khó hơn (ví dụ bắt buộc dùng hết số).
- **24/37 lượt FAIL là do hết token** chứ không phải trả lời sai. Pass rate "thật" của model phụ thuộc `max_tokens`. Lần chạy thử nhỏ với 1024 token cũng gặp lỗi này.
- **Một model, một prompt, một nhiệt độ, 60 task.** Chưa so sánh model khác. Chạy lại `generate.py` sẽ ra output khác (temperature 1.0, model đóng). Số liệu ở trên chỉ tái lập được từ file thô `data/raw_runs.jsonl`.
- Bỏ trùng chỉ so chuỗi biểu thức sau khi xoá khoảng trắng. `6*4` và `4*6` vẫn được tính là hai mẫu khác nhau.
- Task không kiểm "có lời giải đẹp hơn" hay "dùng ít số nhất". Mọi lời giải đúng luật đều được giữ như nhau.
- Phụ: `data/pilot_*` là lần chạy thử 12 lượt (6 task × 2, `max_tokens` 1024), **không** gộp vào dataset.

_Dùng AI coding assistant (Claude Code) để gợi ý code và viết nháp README sau đó có review và chỉnh sửa lại. Mọi số liệu trên do `filter.py` tính từ output thật của model._
