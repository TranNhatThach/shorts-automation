# YouTube Shorts Automation MVP (Nấc 1)

Pipeline Python tự động biến **1 file kịch bản JSON** thành **video YouTube Shorts dọc `1080x1920@30fps`** gồm:
- Slide nền lưới xanh phong cách công nghệ + hiệu ứng chuyển động mượt.
- **Giọng đọc tiếng Việt offline bằng `VieNeu-TTS v3 Turbo` (48 kHz, 25 giọng có sẵn, hỗ trợ clone giọng 3–8s)** chạy thẳng qua ONNX Runtime (không cần PyTorch nặng hay `eSpeak NG`).
- Toàn bộ cache model huggingface lưu gọn trên ổ `D:` tại `.cache/hf` (không làm đầy ổ `C:`).
- Phụ đề nhảy chữ màu vàng đồng bộ theo lời thoại + xuất sẵn file `.srt`.
- Chuẩn hóa âm lượng (`loudnorm`) và ghép bằng `FFmpeg` (`imageio-ffmpeg`).

## Cấu trúc thư mục
- `config.py`: Cấu hình độ phân giải, FPS, font chữ, bảng màu, engine TTS & giọng mặc định (`Hải Đăng`).
- `tts_engine.py`: Bộ tạo giọng đa engine (`vieneu`, `auto`, `edge`, `gtts`).
- `renderer.py`: Vẽ từng frame bằng `Pillow` và stream thẳng sang `FFmpeg`.
- `build_video.py`: Script chạy chính qua CLI.
- `episodes/ep01_demo.json`: Kịch bản mẫu đầu tiên.
- `output/`: Thư mục chứa video `.mp4`, phụ đề `.srt` và ảnh preview `.png`.

## Ứng dụng quản lý tương tác — Shorts Automation Studio v2
Kiến trúc v2 sử dụng **FastAPI + SQLAlchemy 2.0 (SQLite WAL + Foreign Keys ON)** kết hợp giao diện **React 19 + TypeScript + Vite + Tailwind CSS v4** (hỗ trợ Dark/Light mode, Storyboard Scene Editor kéo-sắp-xếp, Thư viện 9:16 và Hàng đợi render/đăng bài nền).

```powershell
# 1. Build giao diện React (chỉ cần chạy lần đầu hoặc sau khi sửa frontend/)
Set-Location frontend
npm install
npm run build
Set-Location ..

# 2. Mở Studio v2 bằng 1 lệnh (hoặc click đúp start_studio.bat)
$env:PYTHONPATH = "src;."
.\.venv\Scripts\python.exe -m shorts_studio.api.main
# Truy cập: http://127.0.0.1:8080  (Swagger API docs: http://127.0.0.1:8080/docs)
```

*(Vẫn tương thích ngược với bộ CLI cũ `build_video.py`, `youtube_uploader.py`, `tiktok_uploader.py`.)*

## Cách chạy tạo video mới
Mở PowerShell tại `d:\btl_orcale apex\youtube_ai_mvp`:

```powershell
# Xem danh sách 25 giọng VieNeu có sẵn
.\.venv\Scripts\python.exe build_video.py --list-voices

# Render mặc định bằng VieNeu-TTS (giọng "Hải Đăng", tốc độ 1.05x)
.\.venv\Scripts\python.exe build_video.py episodes\ep01_demo.json

# Đổi giọng khác & tăng nhịp nói
.\.venv\Scripts\python.exe build_video.py episodes\ep01_demo.json --voice "Adam bựa" --tempo 1.08
.\.venv\Scripts\python.exe build_video.py episodes\ep01_demo.json --voice "Trúc Ly" --tempo 1.06

# Clone giọng từ file audio mẫu 3-8 giây
.\.venv\Scripts\python.exe build_video.py episodes\ep01_demo.json --ref-audio my_voice.wav

# Dự phòng bằng gTTS hoặc edge-tts nếu cần
.\.venv\Scripts\python.exe build_video.py episodes\ep01_demo.json --engine gtts
```

## Cách tạo tập mới
1. Copy `episodes/ep01_demo.json` thành `episodes/ep02_xxx.json`.
2. Đổi `id`, `title`, `channel_tag` và nội dung từng `scene` (`intro`, `item`, `outro`).
3. Chạy lại lệnh `build_video.py episodes\ep02_xxx.json` → video mới xuất ra ở `output\`.

## Kết nối tự động đăng YouTube Shorts (công khai + trả thẳng link)
Đã tích hợp sẵn `youtube_uploader.py` (YouTube Data API v3, OAuth 2.0 Desktop, resumable upload, mặc định `public`, không cần `ngrok`).

1. Vào Google Cloud Console → bật **YouTube Data API v3** → **OAuth consent screen** (External → thêm Gmail của bạn vào Test users) → **Credentials → Create OAuth client ID (Desktop app)**.
2. Tải file JSON về, đổi tên thành `client_secret.json` đặt ngay trong thư mục `youtube_ai_mvp\` (đã `.gitignore`).
3. Xác thực 1 lần và đăng Shorts:
   ```powershell
   .\.venv\Scripts\python.exe youtube_uploader.py doctor
   .\.venv\Scripts\python.exe youtube_uploader.py auth

   # Đăng thử hoặc đăng thật video đã render (trả thẳng link https://youtube.com/shorts/...)
   .\.venv\Scripts\python.exe youtube_uploader.py upload output\w1d1_github_media_ai.mp4 --title "3 repo GitHub AI cực hot" --dry-run
   .\.venv\Scripts\python.exe run_week_schedule.py --next --target youtube --privacy public
   ```
   *(Lưu ý: khi OAuth consent screen còn ở chế độ `Testing`, token tự hết hạn sau 7 ngày — chạy lại `auth` 1 lần/tuần hoặc chuyển app sang `In production`.)*

## Kết nối đẩy video sang TikTok (chế độ Bản nháp / Inbox)
Đã tích hợp sẵn `tiktok_uploader.py` (TikTok Content Posting API v2, OAuth 2.0 + PKCE SHA-256 hex, tự xoay vòng `refresh_token`, tự chia chunk đúng chuẩn TikTok).

1. Copy `.env.example` thành `.env`, điền `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REDIRECT_URI` (lấy tại `https://developers.tiktok.com/` — thêm **Login Kit** + **Content Posting API**, bật scope `video.upload`).
2. Xác thực 1 lần (dùng `ngrok http 8000` nếu dùng callback local):
   ```powershell
   .\.venv\Scripts\python.exe tiktok_uploader.py doctor
   .\.venv\Scripts\python.exe tiktok_uploader.py auth --mode inbox --listen-port 8000
   ```
3. Đẩy video lên Hộp thư/Bản nháp TikTok (chế độ mặc định an toàn, không cần chờ audit công khai):
   ```powershell
   # Chạy thử không gọi API
   .\.venv\Scripts\python.exe tiktok_uploader.py upload output\ep01_demo_ai_shorts.mp4 --dry-run

   # Upload thật vào bản nháp TikTok
   .\.venv\Scripts\python.exe tiktok_uploader.py upload output\ep01_demo_ai_shorts.mp4 --mode inbox

   # Hoặc render xong tự đẩy sang TikTok trong 1 lệnh
   .\.venv\Scripts\python.exe build_video.py episodes\ep01_demo.json --upload-tiktok
   ```
