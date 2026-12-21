# TESTING.md — Hướng dẫn & Phạm vi Kiểm thử (v1 + v2 Cold Testing)

Tài liệu này tổng hợp chiến lược test 5 tầng (theo `ai-software-architect` Pha 3 — **Cold Testing**) và quy trình kiểm thử (`ai-code-review-workflow` Bước 3 & 5) cho **Shorts Automation Studio**.

## 1. Cài đặt & chạy nhanh toàn bộ bộ test

Từ thư mục gốc dự án (`youtube_ai_mvp`):

```powershell
# Chạy toàn bộ bộ test (v1 + v2)
.\.venv\Scripts\python.exe -m pytest -v
```

Chạy riêng bộ test **v2 Cold Testing (5 tầng)**:
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_v2_database.py tests/test_v2_media_and_publishers.py tests/test_v2_api_cold.py -v
```

Build & type-check giao diện React v2:
```powershell
Set-Location frontend
npm run build
```

## 2. Phạm vi bao phủ từng nhóm test

### Bộ test v2 (5-Tier Cold Testing)
| File test | Tầng test | Phạm vi & mục đích kiểm thử |
| :--- | :--- | :--- |
| `tests/test_v2_database.py` | Tier 1 & 2 (DB Integrity + N+1 Guard) | Kiểm tra `PRAGMA foreign_keys=ON` & `WAL mode`; xác minh `ON DELETE CASCADE` xóa sạch `scenes`/`jobs`/`publications` không để bản ghi mồ côi; ràng buộc `UNIQUE(slug)`; tính idempotent của `seed_database()`; truy vấn `GROUP BY` và bộ đếm SQL `<= 4` truy vấn khi list 12 tập (chống N+1). |
| `tests/test_v2_media_and_publishers.py` | Tier 1 (Media & Publisher Security) | Kiểm tra chia timestamp phụ đề & xuất `.srt`, giới hạn biên `tempo` (`[0.5, 2.0]`), chặn path traversal trong `_resolve_safe_asset`, chuẩn hóa metadata YouTube (`#Shorts`, cắt 100 ký tự, `made_for_kids`), và đảm bảo `auth_status` không rò rỉ token/secret. |
| `tests/test_v2_api_cold.py` | Tier 3, 4 & 5 (API, Fault Injection, Concurrency) | Tỷ lệ **1 Happy Path : >=3 Negative Cases** cho CRUD Episode (`201/409/422/404`), chặn xóa tập đang có job chạy (`409`), chặn path traversal `/media` & `/api/v2/outputs`, **Fault Injection** giả lập worker trả `RuntimeError` (`409`), và **Concurrency** 5 request tạo trùng `slug` đồng thời (đúng 1 lần `201`, 4 lần `409`, 0 lỗi `500`). |

### Bộ test v1 (Tương thích ngược CLI)
| File test | Loại test | Phạm vi & mục đích kiểm thử |
| :--- | :--- | :--- |
| `tests/test_core_pipeline.py` | Unit / Data Integrity | Kiểm tra bộ tạo phụ đề v1 và schema của toàn bộ file JSON trong `episodes/` & `episodes_kids/`. |
| `tests/test_uploaders.py` | Unit / Edge Cases | Kiểm tra PKCE SHA-256 hex, chia chunk TikTok, parser callback OAuth, và `--dry-run`. |
| `tests/test_studio_api.py` | API v1 Regression | Kiểm tra tương thích ngược các endpoint v1. |
| `tests/test_cli_e2e.py` | CLI E2E | Chạy thực tế từng script CLI qua `subprocess` kiểm tra exit code `0`. |

## 3. Kiểm thử giao diện trực quan (Visual QA — Bước 5)

Khởi chạy Studio v2 tại `http://127.0.0.1:8080` (`start_studio.bat` hoặc `PYTHONPATH=src;. .\.venv\Scripts\python.exe -m shorts_studio.api.main`) và kiểm tra ở cả **Dark Mode** & **Light Mode** trên 3 kích thước màn hình:
- **Desktop (`1440×900`)**: Bố cục 2 cột cân bằng (68% Main / 32% Companion Sidebar), Storyboard Scene Editor, Thư viện 9:16, không lỗi console.
- **Tablet (`768×1024`)**: Xếp gọn không tràn ngang (`scrollWidth <= innerWidth`).
- **Mobile (`390×844`)**: Nút thao tác & thẻ cảnh gọn gàng, không chồng chéo chữ, không tràn ngang.
