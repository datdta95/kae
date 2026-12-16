# Đưa sao về trời · Bản dựng 2

Xem [Một giọt nước](../drop/README.md) để dùng cùng nhân vật với lịch chuyển động và thời lượng khác qua tham số `cues`.

Mẫu phim dài 9 giây dùng KAE 1.0.0rc1, Python 3.13, Blender 4.5 và FFmpeg trên Debian. Các tệp a.wav, b.wav và c.wav là lời thoại tiếng Việt tổng hợp ngoại tuyến bằng eSpeak NG từ bản dựng đầu. Nhạc chuông do script tổng hợp từ các nốt. Mẫu sử dụng các khối hình học KAE và không cần mạng.

## Dựng trong workspace riêng

Từ repo, sau khi kích hoạt môi trường có lệnh kae, sao chép script và các câu thoại vào cùng một thư mục trống.

```bash
work=$(mktemp -d)
cp examples/moon_*.py examples/moon/*.wav "$work/"
cd "$work"
```

Nếu đã giải nén moon-source.zip, mở thư mục source và chạy trực tiếp phần dưới. ID 1 áp dụng cho hàng đợi trống. Nếu chạy bị ngắt, chạy lại queue run với cùng ID.

```bash
kae workspace init --json
kae config validate --json
python3 moon_story.py moon
kae queue run 1 --json
kae queue report 1 --json
```

## Tái sử dụng

- Agent chọn kịch bản, nguồn âm, bố cục, thời điểm và cấu hình. KAE quản lý dự án, kiểm tra timeline, chốt và đóng gói tập, trộn âm, dựng và kiểm tra MP4.
- Trong moon_story.py, biến lines đặt tên WAV, khung bắt đầu tính từ 1 và nhân vật. Dùng -1 cho chim trái, 1 cho chim phải. Ba câu lần lượt bắt đầu ở khung 33, 77, 174. Thay WAV bằng PCM16 mono và cập nhật phụ đề khi đổi thoại.
- moon_stage.envelope lấy năng lượng âm theo khung. Đây là điều khiển độ mở mỏ theo âm lượng, chưa phân biệt âm vị. Bốn tệp WAV đi vào timeline dưới dạng audio cue thông thường. Nhân vật gồm các khối solid, không dùng speech track của rig.
- moon_stage.garden nhận hàm tạo khối và seed để bố trí lại vườn. Giữ seed để lặp lại bố cục. Hàm birds dùng hai dãy 216 mức âm từ 0 đến 1. Nhịp cú nhảy và chớp mắt nằm trong moon_birds.pose. Muốn đổi thời lượng, điều chỉnh cả lịch chuyển động, số khung, máy quay và nhạc.
- Để đổi diện mạo, nhập BirdStyle từ moon_birds và thay lời gọi birds trong một bản sao của script. Màu phải có trong bảng vật liệu của cảnh.

```python
birds(part, levels, styles={-1: BirdStyle("pink", "red", (-1.4, 0, 1.09))})
```

Để tạo phiên bản khác mà vẫn giữ nguyên nguồn, dùng workspace mới. Tệp outputs/packages/moon.zip chứa tập đã chốt. Bộ mã nguồn cho phép chỉnh các thành phần trước khi chốt lại.
