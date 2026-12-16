# Xem thử solid bằng OpenGL

Dùng Python 3.13, FFmpeg có libx264 và AAC, ffprobe, EGL và OpenGL 3.3. Core không khởi tạo EGL. Chọn nhóm phụ thuộc theo nhu cầu. Từ thư mục mã nguồn chạy ví dụ trong một workspace mới.

```bash
.venv/bin/python -m pip install -e '.[opengl,geometry]'
K="$PWD/.venv/bin/kae"
SRC="$PWD/examples"
WORK=$(mktemp -d)
cd "$WORK"
"$K" workspace init --json
"$K" library add kit --json < "$SRC/animals-nine.json"
"$K" character build cat --asset animals-nine --json
"$K" character build cat --asset animals-nine --union --json
"$K" character rig cat --json
"$K" story preview --clip hello --asset animals-nine --width 1920 --json < "$SRC/animals-preview.json"
"$K" story assemble --asset animals-nine --json < "$SRC/animals-preview.json"
```

Trên máy Debian có NVIDIA và Mesa, nếu EGL mặc định chọn sai thiết bị, kiểm tra tệp ICD rồi đặt biến cho đúng tiến trình. Xác nhận tên thiết bị thật qua trường renderer. Không cần CUDA.

```bash
test -f /usr/share/glvnd/egl_vendor.d/10_nvidia.json && export __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json
```

## Hợp đồng

- `story preview --clip SHOT [--asset KIT] [--frame N] [--limit COUNT] [--width W]` nhận Story qua stdin hoặc Script khi chọn kit. N bắt đầu từ 1 trong shot. COUNT từ 1 đến 480, mặc định 480 và cắt ở cuối shot. W nhận 640, 1280 mặc định hoặc 1920. Kết quả 16:9, 24 fps, MP4 H.264. Đọc path, renderer, frames, audio và captions trong JSON trả về.
- Đặt WAV PCM đã chuẩn bị tại workspace theo [quy ước story](story.md). Preview cắt âm theo biên khung tuyệt đối. MP4 có AAC stereo 48 kHz khi có WAV. Nếu có lời thoại, SRT cùng thư mục chứa tên vai và mốc đã cắt. Không nhúng thêm lớp phụ đề khác khi xem.
- `story assemble [--asset KIT]` dùng lại đúng đầu vào. Mỗi shot cần đầy đủ các preview rộng 1920 từ khung 1, 481, 961 và tiếp tục như vậy đến cuối, mỗi cửa sổ tối đa 480 khung. Ghép theo thứ tự khai báo qua backend FFmpeg hiện có. Kiểm tra mã băm của story đã mở rộng kit, âm thanh, video và định danh cửa sổ. Giữ nguyên thư mục preview, gồm source.json. Nếu thay đầu vào, dùng ID story mới hoặc thư mục làm việc riêng. Lệnh từ chối ghi đè. Kết quả trong outputs/previews/ID-assembled/.
- Áp dụng cùng clip đã biên dịch với Blender cho vị trí, kích thước, góc xoay, nhóm chuyển động, khẩu hình và mốc camera. Hỗ trợ box, sphere, cylinder trong story, tối đa 4096 phần mỗi shot, ID shot tới 128 ký tự. Đèn chính và đèn bổ trợ cố định, môi trường sáng dần về phía trên, camera phối cảnh và màu đầu ra sRGB. Vật liệu lấy cả `roughness` để thay đổi độ rộng vùng phản chiếu và `metallic` để thay đổi màu phản chiếu cùng cường độ khuếch tán. Mô hình PBR đầy đủ, ánh sáng Cycles, mô hình GLB có xương và nguồn FBX dùng backend Blender. OpenGL không tự chuyển sang Blender khi thiếu EGL.
- Dùng [Character Builder](character-builder.md) để xuất hình học tĩnh, [Rigify](rigify.md) để tạo metarig và [skeletal](skeletal.md) để phát action trên mô hình đã gắn xương. Tệp GLB và metarig độc lập. Chưa tự căn xương, tạo trọng số hay gắn da. Giữ kit JSON để thay đổi từng phần và tái sử dụng hành động.
- Mẫu animals-nine là chín nhân vật tạo từ hình khối tại dự án Píp của người dùng. Mẫu tách khỏi mô hình bò Quaternius CC0 ở examples/cow.json. Không suy rộng giấy phép CC0 cho các nhân vật Píp.

## Lựa chọn kỹ thuật

ModernGL chạy trong backend tùy chọn. Vẽ theo nhóm primitive, truyền khung RGB trực tiếp cho FFmpeg để tiết kiệm SSD. Trimesh xuất GLB. Manifold chỉ cần khi gộp các khối cùng vật liệu. Ozz Animation có runtime C++17 và định dạng chuyển đổi riêng theo [tài liệu Ozz](https://github.com/guillaumeblanc/ozz-animation). Chưa thêm phụ thuộc này vì đường Blender đã phát được clip xương và đường xem thử hiện xử lý solid. Cần đo riêng chi phí lấy mẫu xương, biến dạng và chuyển định dạng trước khi cân nhắc tích hợp.

Mỗi loại primitive có bộ đệm instance riêng. Khi dữ liệu nhị phân của một nhóm giữ nguyên, OpenGL dùng lại bộ đệm trong lần vẽ sau. Khi toàn bộ dữ liệu, camera và nền giống khung liền trước, trình xem dùng lại RGB đã đọc và vẫn gửi đủ số khung vào FFmpeg. Bộ nhớ đệm chỉ tồn tại trong lần dựng hiện tại. Kiểm tra bằng `.venv/bin/python -m pytest -q tests/test_gpu_material.py`.

## Chế độ studio

Chế độ studio của OpenGL dùng phản xạ bề mặt GGX với độ nhám và độ kim loại của vật liệu. Một nguồn chính ấm, nguồn bù mát và ánh sáng viền tạo chiều sâu. Ánh sáng được nén dải sáng trước khi xuất khung RGB. Đường OpenGL mặc định giữ phong cách hiện tại.

Bóng tiếp xúc là vệt tròn mềm trên các bề mặt hướng lên gần cao độ Z=0. Trình dựng chọn tối đa 16 phần ảnh hưởng mạnh nhất, ước lượng độ rộng từ kích thước và giảm cường độ khi phần rời mặt đất. Bóng dùng vị trí và kích thước của instance. Hình chiếu này xấp xỉ dáng tổng thể, phù hợp cho sàn phẳng và duyệt phim.

Khi vị trí, điểm ngắm và tiêu cự không thay đổi, trình dựng dùng lại ma trận camera kể cả lúc vật thể chuyển động. Bộ nhớ đệm hình phân biệt chế độ studio và chế độ mặc định.
