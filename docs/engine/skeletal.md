# Phát và chuyển động tác giữa các mô hình

KAE 0.8 dùng Blender Action, Armature và bộ tính biến dạng của Blender. Lệnh `project animate` dành cho đối tượng `kind: model`. Với nhân vật dựng từ thông số KAE, dùng [project perform](library.md).

## Quy trình cho Agent bên ngoài

1. Kiểm tra `kae capabilities --json` rồi [nhập mô hình](models.md) và thêm cảnh. Đọc `kae library info model --asset mage --json` để chọn đúng tên action và kiểm tra quyền sử dụng. Danh sách action có thể bao gồm clip không tác động đến xương.
2. Viết kế hoạch theo [festival-motion.json](../../examples/festival-motion.json). Xác thực bằng `kae schema validate motion --json < examples/festival-motion.json`. Lệnh này kiểm tra cấu trúc và thời gian. project animate kiểm tra tệp thực và bộ xương.
3. Lấy UUID và revision từ project info. Chạy `kae project animate NAME --id UUID --revision N --json < examples/festival-motion.json`. Kiểm tra sources, mapped_bones và warnings. Chỉ ghi clip khi mọi đối tượng đều thành công và revision vẫn khớp.
4. Gọi project validate, sample và preview. Lệnh sample trả skeletal theo ID, tên action, mẫu cục bộ (0 trước lúc bắt đầu), donor và SHA-256 của dữ liệu đỉnh khi đã phát. Đối chiếu tư thế, điểm tiếp đất, thời gian lặp và va chạm trước khi xuất movie. Xem [ví dụ ngoại tuyến](offline.md).

## Cách chọn nguồn

- Mỗi binding chỉ định object_id trong cảnh, file gốc của mô hình đích và action hoặc sequence. Mặc định start_frame là 1 và loop là false. Mỗi đối tượng có tối đa một binding. Tư thế nghỉ được giữ trước start_frame. Khi hết động tác, giữ mẫu cuối hoặc lặp từ đầu theo loop. Các track transform độc lập cho phép đặt và di chuyển cả mô hình.
- Khi chuyển động tác, thêm donor_id và donor_file. ID nguồn được tìm trong cảnh trước rồi đến thư viện. KAE kiểm tra SHA-256 của tệp đích và nguồn. Tệp phải nằm trong workspace. Giấy phép của cả hai vẫn áp dụng.
- Khi không khai báo mapping, các xương xoay phải có tên trùng hoặc bí danh tương ứng duy nhất và quan hệ cha con tương thích. Để đổi tên, truyền mapping từ tên xương nguồn sang tên xương đích. Ví dụ `{"Bone":"Target"}`. Ánh xạ tường minh chỉ chuyển các xương được chọn, không gán hai nguồn vào cùng một đích.
- Chỉ hỗ trợ một armature trên mỗi tệp, động tác có kênh xương và lưới có thứ tự đỉnh ổn định. Chuyển góc xoay theo hệ trục tư thế nghỉ của từng xương. Phép chuyển bỏ qua tịnh tiến và tỉ lệ từ nguồn. Có thể bật plant trên rig đích phù hợp. Không có IK tự bù tỉ lệ hoặc ghép người với động vật.

## Dữ liệu lưu trữ và giới hạn

KAE lấy mẫu các đỉnh đã biến dạng trong hệ tọa độ mô hình, lưu trong animation v2 dưới dạng float32 little-endian mã hóa Base64. Clip tự chứa kết quả và thông tin nguồn, không chứa bản sao tệp GLB hoặc FBX. Đổi thứ tự đỉnh hoặc mặt sẽ làm sai mã kiểm tra. Để chỉnh động tác, giữ kế hoạch gốc và tệp nguồn rồi tạo clip mới. Cảnh mẫu 72 khung hình dùng khoảng 14 MiB dữ liệu chuyển động.

Giới hạn 2.000.000 mẫu đỉnh cho cả clip. Khi tính, cộng số đỉnh của từng mô hình kể cả mesh ẩn nhân với số khung từ start_frame đến cuối. Khi dựng, tính lại với các mesh hiện và số khung đầu ra. Movie lấy mẫu ở 24 fps, nội suy tuyến tính tọa độ đỉnh giữa hai mẫu. Ưu tiên lập kế hoạch 24 fps khi xuất MP4. Clip dài tối đa 20 giây, 1–60 fps.

Dùng `blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/checks/blender_import.py` trong mã nguồn để thử FBX và chuyển sang GLB không có sẵn clip, với tên xương đích khác tên nguồn.

Từ 0.9, có thể [ghép nhiều action và bật IK](sequence.md) trong một binding.
