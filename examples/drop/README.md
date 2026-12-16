# Một giọt nước

Phim mẫu KAE 1.0.0rc1 dài 8 giây, 24 hình/giây. Hai chú chim thấy cây héo, chuyền nhau giọt nước ở thác rồi tưới cây. Mỗi cảnh có scene, clip và đường máy riêng.

| Khung phim | Cảnh | Chuyển động |
| --- | --- | --- |
| 1–64 | dune | Nhìn xuống cây, buồn rồi nhìn nhau |
| 65–128 | falls | Chim xanh đón nước rồi chuyền cho chim cam |
| 129–192 | meadow | Giọt nước rơi xuống đất, cây nở hoa, hai chim nhảy mừng |

## Dựng lại

Dùng Python 3.13, KAE 1.0.0rc1 trong PATH, Blender và FFmpeg. Nếu dùng repo, chạy từ thư mục gốc để chuẩn bị thư mục làm việc mới.

```bash
work=$(mktemp -d)
cp examples/{drop_story.py,moon_stage.py,moon_birds.py,voices.py,bells.wav,ding.wav} examples/drop/*.wav "$work/"
cd "$work"
```

Nếu dùng drop-source.zip, giải nén và mở thư mục source. Chạy các lệnh sau trong thư mục mới. ID 1 áp dụng khi hàng đợi ban đầu trống.

```bash
kae workspace init --json
kae config validate --json
python3 drop_story.py
kae queue run 1 --json
kae queue report 1 --json
```

Agent soạn kịch bản, xác định lịch diễn, chuẩn bị WAV và xem lại bản dựng. Script gọi CLI KAE để tạo dự án, kiểm tra, chốt tập, xuất ZIP và xếp hàng. KAE trộn tiếng, dựng và kiểm tra MP4. Gói raindrop.zip chứa tập đã chốt. Mã nguồn cho phép đổi câu chuyện rồi dựng trong workspace mới.

## Tái sử dụng lịch diễn

Trong moon_birds.py, Cue dùng số khung bắt đầu từ 1 trong cảnh. x và z là khoảng dịch chuyển từ vị trí nghỉ theo trục thế giới. look_x và look_z nằm trong đoạn từ -1 tới 1. wing tính bằng độ. emotion nhận neutral, happy, sad hoặc surprise. Mỗi bên giữ tư thế đầu và cuối ngoài khoảng có mốc. Hai kênh âm lượng phải dài bằng nhau. Khi bỏ qua cues, lịch 216 khung của Đưa sao về trời được giữ nguyên.

```python
from moon_birds import Cue, birds

levels = {-1: [0.0] * 48, 1: [0.0] * 48}
cues = {
    -1: [Cue(1, look_x=1), Cue(32, z=0.2, emotion="happy", wing=35), Cue(48)],
     1: [Cue(1, look_x=-1), Cue(32, look_z=1, emotion="surprise")],
}
birds(part, levels, cues=cues)
```

Hàm part trong drop_story.shot chuyển khối và chuyển động thành dữ liệu cảnh. Đường đi giọt nước trong drop và lịch diễn trong acting được đặt theo thời gian. Mẫu chưa dùng mô phỏng tiếp xúc. Ánh mắt theo mốc đã soạn. Độ mở mỏ kết hợp biểu cảm và năng lượng WAV, chưa phân biệt âm vị.

Ba câu tiếng Việt tạo ngoại tuyến bằng examples/speech.py với eSpeak NG, lần lượt vi 162, vi-vn-x-south 162 và vi 185 từ/phút. Nhạc bells.wav và ding.wav lấy từ kho ví dụ KAE. Các WAV được đóng gói sẵn. Giữ phụ đề drop.vi.srt cạnh MP4 khi phát.
