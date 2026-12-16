# Dựng thử cảnh Studio

Dùng cảnh tặng táo để kiểm tra bàn giao đạo cụ, ánh mắt, hai lượt thoại và nhịp máy. Cảnh thứ hai dùng để kiểm tra vật rơi và tiếp xúc. Các tùy chọn mới được khai báo trong JSON. Core chạy cục bộ trên CPU, OpenGL dựng hình qua GPU khi trình điều khiển hỗ trợ. Giọng thử dùng eSpeak NG. Không cần dịch vụ AI.

## Tái tạo trong thư mục tạm

Chạy từ gốc kho mã với môi trường .venv đã cài KAE, FFmpeg, eSpeak NG và OpenGL. Mỗi lần thử dùng một workspace mới.

```bash
set -e
K="$PWD/.venv/bin/kae"
work=$(mktemp -d)
cp examples/{workshop,cast,studio,studio-impact}.json "$work/"
cd "$work"
"$K" workspace init --json
"$K" library add kit --json <workshop.json
"$K" character create --asset workshop --json <cast.json
"$K" library add kit --json <outputs/kits/grove.json
"$K" character skin pipkin --asset grove --json
"$K" story plan --asset grove --json <studio.json
f=outputs/plans/studio-gift/story.json
"$K" story preview --clip main --width 1920 --json <"$f"
"$K" story review --clip main --width 1920 --json <"$f"
"$K" story preview --clip contact --width 1920 --json <studio-impact.json
"$K" story review --clip contact --width 1920 --json <studio-impact.json
```

## Phạm vi và cách duyệt

- Cast tạo kit mới từ mẫu có sẵn. Thay đổi tai, mắt, bề rộng đầu, màu lông và trang phục để phân biệt vai ở cả toàn cảnh. Tóc và lông là các cụm hình học. Chuyển động trễ của chỏm tóc chỉ mô phỏng độ mềm. Vật liệu dùng tham số độ nhám và kim loại. Xem [kết xuất OpenGL](opengl.md) để biết giới hạn bóng tiếp xúc và chiếu sáng GGX.
- Plan bật `studio` để làm dịu chuyển động, phối hợp thân, tay và chân, bổ sung chớp mắt và phản ứng. Chọn `walk_to.gait` là `walk` hoặc `run`. IK dùng chuỗi hai đoạn và các neo chân. Khi mục tiêu ngoài tầm với, cần chỉnh vị trí diễn viên. Chưa có bộ giải tối ưu đồng thời mọi khớp.
- Dùng `camera` bằng `director` để đặt máy theo hành động. Duyệt hướng nhìn, bàn tay và vật chuyển giao trước, trong và sau điểm cắt. Kiểm tra cả khuôn mặt người nghe khi máy tiến gần.
- Trong `say`, chọn `mood` thuộc `neutral`, `joy`, `gentle`, `concern`, `curious`. Chỉnh cao độ `pitch` từ 0 đến 100 và khoảng nghỉ cuối câu `pause` từ 0 đến 72 khung. Nghe riêng từng vai, sau đó nghe cả đoạn đối đáp. Đánh giá phát âm và diễn xuất bằng tai trước khi chốt WAV.
- `score` phối nhạc chuông, bước chân theo nhịp đi và nền môi trường. Các mức `music`, `steps`, `ambience` từ 0 đến 1. Giữ cùng `seed` để so sánh hai bản phối. Kiểm tra phần nền khi vào và ra câu thoại.
- Với Story, xem [vật lý hình cầu](dynamics.md) và [kiểm tra bố cục](composition.md). Đọc cả `data.passed` và `data.issues`. Cần xem lại che khuất, nét mặt, tiếp xúc bàn tay, phụ đề và âm thanh ngay cả khi kiểm tra tự động đạt.

## Đo hiệu năng

Từ gốc kho mã chạy `.venv/bin/python scripts/checks/studio_benchmark.py --width 640 --repeat 2`. So sánh cùng máy, phiên bản trình điều khiển, độ rộng và số lượt. Báo cáo gồm thời gian dựng, FPS, SHA-256 của video, kiểm tra cảnh và mức RSS cao nhất của tiến trình con. RSS không đo VRAM. Hash chỉ đối chiếu các lần chạy trong cùng điều kiện. Ba cảnh ngắn chưa đại diện cho tập phim dài.
