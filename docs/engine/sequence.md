# Chuỗi chuyển động 0.9

Từ workspace có examples/, Blender 4.5 và FFmpeg, chạy [cảnh mẫu](../../examples/glade.sh) bằng `bash examples/glade.sh glade`. Hai nhân vật dùng cùng [meet](../../examples/meet.json) và có [đường đi riêng](../../examples/glade-motion.json). Mẫu dùng các mô hình [CC0](../../examples/ASSETS.md), ẩn phụ kiện và áo choàng để tránh xuyên nền khi ngồi.

## Thiết kế và kiểm tra

1. Agent chọn mô hình theo nguồn và giấy phép. Dùng `kae library search model --category character --license CC0-1.0 --json` sau khi nhập. Tìm động tác bằng `kae library search motion --asset mage --query "sit floor" --json`. Kiểm tra từng rig vì cùng tên động tác có thể cho tư thế khác nhau.
2. Agent chọn nhịp, đường đi và các động tác. Dùng `kae schema validate sequence --json < examples/meet.json` và `kae library add sequence --json < examples/meet.json`. Tìm lại bằng `kae library search sequence --query "walk sit" --json`.
3. Trong motion, mỗi binding chọn một action hoặc một sequence theo ID. Khi gọi project animate, KAE kiểm tra tên action trên từng mô hình, xác minh tệp gốc và dùng Blender để tính tư thế. Từ 0.10, chuỗi có thể dùng action trên mô hình đích hoặc [chuyển từ rig khác](direction.md).
4. Kiểm tra `kae project sample glade --clip arrival --frame 39 --json`. Trong skeletal.host, action là Idle, transition.from là Walking_A. Xem video để duyệt chuyển động, trang phục và tiếp xúc nền. Sau khi ghi clip, dự án giữ lịch và dữ liệu lưới riêng. Đổi đường đi cần tính lại clip bằng ID mới.

## Thời gian

Mỗi đoạn có action, count (số khung), loop và blend (số khung chồng với đoạn trước). Hai tùy chọn cuối mặc định là false và 0. Đoạn đầu không chồng. Mỗi lần chồng phải ngắn hơn cả hai đoạn và không thể có ba đoạn cùng lúc. Tổng count trừ tổng blend phải bằng duration_frames − start_frame + 1. Giới hạn 20 giây, 60 fps, 1.200 khung và 2 triệu mẫu đỉnh cho mỗi clip.

Ở 24 fps, meet bắt đầu các đoạn tại khung 1, 37, 49, 82 và 104. Trong phần giao, khung thứ i tính từ 1 có t = i / (blend + 1) và trọng số cho đoạn mới bằng t²(3 − 2t). Blender nội suy góc xoay bằng quaternion. Với một khung giao, mỗi đoạn đóng góp một nửa.

## Giữ chân và căn mặt đất

- `plant` dùng IK hai xương của Blender để hạn chế trượt mắt cá khi chân chạm đất. Cần chuỗi upperleg → lowerleg → foot có hậu tố .l và .r, mô hình đứng thẳng, giữ nguyên góc xoay, tỉ lệ và độ cao trong thời gian phát. KAE bù dịch chuyển ngang theo track. Agent tự đặt quãng đường phù hợp sải chân. IK có giới hạn tầm với và không cố định từng ngón chân.
- `ground` đưa điểm thấp nhất của phần lưới hiển thị biến dạng theo xương về Z cục bộ bằng 0 sau IK. Nếu thiếu lưới này, KAE dùng lưới gắn vào xương. Phụ kiện rời vẫn có thể xuyên nền. Tắt khi nhảy. Cả hai tùy chọn mặc định tắt.
- Chạy `blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/checks/blender_foot.py` từ mã nguồn để so độ trượt mắt cá trái của Mage và Rogue trong 12 khung đầu Walking_A ở bước 0,031 m mỗi khung. Đây là phép thử riêng cho IK.
