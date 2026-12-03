# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `DaoThiNgocAnh`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): thư mục [`countdown/`](countdown/) trong repo này, bắt đầu từ [`countdown/README.md`](countdown/README.md)
- Task nhóm chọn: **Countdown** — cho một dãy số và một số đích, viết biểu thức `+ - * /` (mỗi số dùng tối đa một lần) có giá trị đúng bằng số đích

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Đào Thị Ngọc Anh | 2A202603790 | Environment, verifier, dataset và README |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## DaoThiNgocAnh-2A202603790

### Phần việc phụ trách

Làm một mình nên phụ trách cả hai phần. Phần 1: [`countdown/env.py`](countdown/env.py), [`countdown/verifier.py`](countdown/verifier.py), [`countdown/redteam.py`](countdown/redteam.py). Phần 2: [`countdown/generate.py`](countdown/generate.py), [`countdown/filter.py`](countdown/filter.py), [`countdown/README.md`](countdown/README.md).

### Đóng góp cụ thể

- **Task:** Countdown. Cho 4/5/6 số và một số đích, viết biểu thức `+ - * /` (mỗi số dùng tối đa một lần) có giá trị đúng bằng số đích. `reset(seed)` sinh task giải được, `step(text)` trả reward 0/1.
- **Verifier:** có đúng một dòng ANSWER; whitelist ký tự; parse bằng `ast` (không dùng `eval`), chỉ cho `+ - * /` hai ngôi trên số nguyên; đếm số theo multiset; tính bằng `Fraction` và so sánh bằng đúng.
- **Ca đã thử lừa:** 15 ca (ghi thẳng số đích, ghép chữ số, dùng lại số, chèn code `len('a'*24)`, `**`, `//`, trừ một ngôi, số thực, rải nhiều ANSWER…). v0 (`eval`) bị lừa 10 ca, v1 (`eval` + `set`) vẫn bị lừa 6 ca. v2 chấm đúng 15/15 ca và 12.000 ca fuzz. Trong dữ liệu thật, model đã rải 8 dòng ANSWER trong một output (`1006|0`): v2 loại, v0 sẽ cho qua. Đã vá thêm: output bị cắt vì hết token luôn bị loại.
- **Dataset:** `gemini-3.5-flash-lite` free tier, 60 task × 4 lượt = **240 lượt sinh, 203 PASS, 134 giữ**. Loại 106: 69 trùng biểu thức, 24 hết token trước khi trả lời, 6 dùng lại số, 5 sai giá trị, 2 nhiều dòng ANSWER.
- Dùng AI coding assistant (Claude Code) để viết code và README. Đã ghi trong README.

### Bằng chứng

- Số liệu tính lại offline: `cd countdown && python filter.py` sẽ in lại đúng 240 / 203 / 134 / 106 từ [`countdown/data/raw_runs.jsonl`](countdown/data/raw_runs.jsonl), ghi vào [`countdown/data/stats.json`](countdown/data/stats.json).
- Thử lừa verifier: `cd countdown && python redteam.py`.
- Chưa làm: kiểm từng bước tính trong phần lập luận, so sánh với model khác (ghi trong mục "Giới hạn" của README).
