# TESTING.md — Hướng dẫn & Phạm vi Kiểm thử

Tài liệu này tổng hợp toàn bộ chiến lược test, cách chạy và phạm vi bao phủ của dự án **Shorts Automation Studio** (theo bước 3 của quy trình `ai-code-review-workflow`).

## 1. Cài đặt & chạy nhanh toàn bộ bộ test

Từ thư mục gốc dự án (`youtube_ai_mvp`):

```powershell
# Cài phụ thuộc (nếu chưa có trong .venv)
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt

# Chạy toàn bộ test suite
.\.venv\Scripts\python.exe -m pytest -v
```

Chạy từng nhóm riêng lẻ:
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_core_pipeline.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_uploaders.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_studio_api.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_cli_e2e.py -v
```

## 2. Phạm vi bao phủ từng nhóm test

| File test | Loại test | Phạm vi & mục đích kiểm thử |
| :--- | :--- | :--- |
| `tests/test_core_pipeline.py` | Unit / Data Integrity | Kiểm tra thuật toán chia timestamp từng từ (`_weighted_word_timings`), định dạng thời gian `.srt` (giá trị âm, 0, >1 giờ), chia chunk phụ đề không mất từ, và kiểm tra tính hợp lệ schema của **toàn bộ** file JSON trong `episodes/` & `episodes_kids/`. |
| `tests/test_uploaders.py` | Unit / Edge Cases | Kiểm tra PKCE SHA-256 dạng hex 64 ký tự cho TikTok, quy tắc chia chunk `floor` + chunk cuối gộp phần dư (1.5MB, 64MB, 75MB, biên lỗi 0B và >4GB), parser callback URL & lỗi OAuth, tách hashtag/chuẩn hóa `#Shorts` và chế độ `--dry-run` của cả TikTok & YouTube. |
| `tests/test_studio_api.py` | API Integration & Security | Dùng `FastAPI TestClient` kiểm thử `/`, `/api/status` (đảm bảo **không rò rỉ** secret/token), `/api/episodes` CRUD + validation (422), chặn path traversal `../.env` (400/404), `/api/queues`, `/api/outputs`, `/api/jobs`. |
| `tests/test_cli_e2e.py` | CLI E2E | Chạy thực tế từng script CLI qua `subprocess` (`build_video.py`, `build_cartoon_video.py`, `tiktok_uploader.py doctor`, `youtube_uploader.py doctor`, `run_week_schedule.py --status`) kiểm tra exit code `0` và output chuẩn UTF-8. |

## 3. Kiểm thử giao diện trực quan (Visual QA — Bước 5)

Khởi chạy ứng dụng cục bộ tại `http://127.0.0.1:8080` (`.\.venv\Scripts\python.exe studio_app.py`) và kiểm tra hiển thị trên 3 kích thước màn hình:
- **Desktop (`1440×900`)**: Bố cục lưới 4 thẻ thống kê, split-pane kịch bản + editor, bảng 2 hàng đợi song song.
- **Tablet (`768×1024`)**: Chuyển mượt sang 1 cột cho editor & hàng đợi, không tràn ngang.
- **Mobile (`390×844`)**: Thanh tab cuộn ngang mượt, nút thao tác xếp gọn, không chồng chéo chữ.
