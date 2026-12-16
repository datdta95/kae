# Cinema và cảnh vườn táo

Đây là tùy chọn dựng thử cho OpenGL. Core và các thiết lập mặc định tiếp tục hoạt động ngoại tuyến. Dùng ModernGL, NumPy, eSpeak NG và FFmpeg trên Debian. Mẫu dùng hình học tự tạo và âm thanh tổng hợp theo công thức. Agent chuẩn bị dữ liệu vai và kịch bản. CLI xử lý dự án, còn công cụ giao phim chỉ đọc đầu ra đã duyệt.

## Dựng lại hai bản

Chạy trong môi trường đã cài KAE và các gói OpenGL của dự án. Lệnh tạo workspace mới và giữ các phiên bản trước.

```bash
set -e
root=$PWD
python="$root/.venv/bin/python"
k="$root/.venv/bin/kae"
work=$(mktemp -d)
"$python" examples/picnic.py "$work" --cinema
cd "$work"
"$k" workspace init --json
"$k" library add kit --json <orchard.json
"$k" character create --asset orchard --json <grove.json
"$k" library add kit --json <outputs/kits/grove.json
for lang in vi en; do
  for scene in 1 2 3; do
    name=picnic-$lang-$scene
    "$k" story plan --asset grove --json <"$name.json"
    story=outputs/plans/$name/story.json
    if [ "$scene" != 1 ]; then
      mode=angle
      if [ "$scene" = 3 ]; then mode=toast; fi
      "$python" "$root/examples/picnic.py" "$mode" <"$story" >"$mode-$lang.json"
      story=$mode-$lang.json
    fi
    "$k" story preview --clip main --width 1920 --json <"$story"
    "$k" story review --clip main --width 1920 --json <"$story"
  done
done
```

## Lựa chọn hình và tiếng

- Bật cả `studio` và `cinema` trong Plan hoặc Take. Cinema tính bóng từ nguồn sáng chính bằng bản đồ độ sâu 1536² và lấy mẫu 3×3. Hậu cảnh được làm mờ theo khoảng cách phía sau điểm ngắm. Bóng nằm trong vùng hữu hạn quanh mục tiêu. Kiểm tra rung bóng và viền mờ khi máy chuyển động. Hiệu ứng này áp dụng ở preview OpenGL. Blender có đường dựng riêng.
- Cast nhận `accessory` với `none`, `scarf` hoặc `overalls` trên mẫu workshop. Cụm tóc và lông là hình học. Các nhóm `breeze`, `cloud`, `ripple`, `flutter` tạo chuyển động phụ theo khung tuyệt đối. Nhịp thở dùng nhóm `torso`. Tai dùng cặp ear và inner của bộ tạo vai. Chuyển động mặt nước là gợn hình học.
- Chọn [coverage](coverage.md) để tự bố trí máy và cử chỉ tay rảnh. Góc nhìn qua vai trong cảnh 2 dùng lệnh riêng `angle` theo câu của Mia. Đây là bố trí dành cho cặp vai ở vị trí đã định. Lệnh `toast` ở cảnh 3 lấy mốc nâng táo theo câu cuối. Kiểm tra vật trên tay và đường nhìn từng lượt.
- `voices` ánh xạ tên vai tới `variant` f1–f5 hoặc m1–m7, `pace` 0,75–1,25, `pitch_shift` từ -30 đến 30 và `pause` 0–24 khung cộng vào khoảng nghỉ từng câu. Cao độ được chỉ định riêng từng câu ưu tiên hơn dịch cao độ của vai. Cinema giữ động tác khép môi khi âm p, b, m ngắn nằm giữa hai lần lấy mẫu. Nghe lại tên riêng, dấu tiếng Việt và độ tự nhiên trước khi chốt.
- `score.birds` và `score.foley` trong khoảng 0–1, mặc định 0. Âm chạm đặt giữa động tác nhặt, trao hoặc thả. Nếu thời điểm chạm thật khác, duyệt và chỉnh bản phối. Mẫu xuất dùng bộ lọc FFmpeg highpass, libsoxr, acompressor và alimiter có bù trễ, rồi tạo AAC hoặc PCM 48 kHz.

## Đo và kiểm tra

Từ gốc repo, dùng Python trong .venv. Benchmark so sánh cùng một Story, bỏ âm thanh để tách chi phí dựng hình, đảo thứ tự giữa các lượt và đo cả thời gian CLI lẫn mã hóa. RSS là mức đỉnh tiến trình con trên Linux, không đo VRAM. Chạy trên máy nhàn rỗi nếu cần so sánh tốc độ giữa phiên bản.

```bash
.venv/bin/python scripts/checks/cinema_benchmark.py "$work/outputs/plans/picnic-en-1/story.json" --frames 72 --width 1280 --repeat 3
.venv/bin/python scripts/checks/dub_review.py Picnic-vi.mkv --frames 1047 --cues 11
```

Lệnh thứ hai dùng tệp đã ghép và SRT cùng tên. Điều chỉnh số khung và câu theo bản thực tế. Công cụ kiểm tra một luồng hình Full HD 24 fps, một luồng âm, một luồng phụ đề, nội dung và mốc phụ đề, số mẫu giải mã và đỉnh tín hiệu. Kiểm tra này không đánh giá diễn xuất hay độ dễ nghe.
