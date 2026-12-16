# Một quả táo, hai người bạn

Pip mang một quả táo đến buổi dã ngoại. Mia nhường bạn ăn, rồi hai bạn nghĩ ra cách chia đôi. Cắt từ quả nguyên sang hai nửa giữa cảnh 2 và 3. Động tác kết là cùng nâng táo. Giọng eSpeak NG dùng để ráp nhịp. Bản Anh và Việt có cùng bố cục và thời gian thoại riêng.

## Dựng lại

Ở gốc kho mã, dùng môi trường đã cài KAE với OpenGL, FFmpeg và eSpeak NG. Script chỉ tạo đầu vào JSON cho CLI. Giữ workspace trước nếu cần so sánh hai lượt.

```bash
set -e
root=$PWD
k="$root/.venv/bin/kae"
work=$(mktemp -d)
"$root/.venv/bin/python" examples/picnic.py "$work"
cd "$work"
"$k" workspace init --json
"$k" library add kit --json <orchard.json
"$k" character create --asset orchard --json <grove.json
"$k" library add kit --json <outputs/kits/grove.json
for lang in en vi; do
  for scene in 1 2 3; do
    name=picnic-$lang-$scene
    "$k" story plan --asset grove --json <"$name.json"
    f=outputs/plans/$name/story.json
    if [ "$scene" = 3 ]; then
      "$root/.venv/bin/python" "$root/examples/picnic.py" toast <"$f" >"toast-$lang.json"
      f=toast-$lang.json
    fi
    "$k" story preview --clip main --width 1920 --json <"$f"
    "$k" story review --clip main --width 1920 --json <"$f"
  done
done
```

## Kiểm tra trước khi ghép

- Kiểu `face` mặc định của Cast là `visor`. Giá trị `animal` dùng mõm sáng, mũi, điểm sáng trong mắt, bàn tay tròn và khớp gối bám theo chân khi đi. Giữ các nhóm rig của mẫu workshop. Tùy chọn này dành cho nhân vật có cấu trúc của mẫu.
- Khi bật Studio, OpenGL dùng khử răng cưa đa mẫu 4× nếu thiết bị hỗ trợ ít nhất bốn mẫu. Chỉ cấp phát bộ đệm đó khi cần. Duyệt cạnh tai, điểm sáng trong mắt, đường viền thân và khớp chân ở kích thước phát thật.
- Kiểm tra [vai nghe](acting-studio.md) và ánh mắt khi đảo lượt nói. Ví dụ `toast` chỉ dành cho cảnh 3 của phim này, đặt hai tay theo khung thoại cuối của từng bản. Nếu thay kịch bản, cần duyệt lại các cue cầm và trao táo.
- Mỗi cảnh dưới 480 khung. Kiểm tra `data.passed` và `data.issues` của từng cảnh trước khi nối. Dùng tổng khung chia 24 để tính thời điểm phụ đề, ghép WAV trước khi mã hóa AAC, giữ phụ đề rời hoặc một luồng phụ đề có thể tắt. Để xem cục bộ khi thiếu AAC, xuất MKV với PCM.
