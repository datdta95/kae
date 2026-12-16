# KAE 0.4.1 — Animation và Blender

## Đường đi của dữ liệu

1. Đăng ký nhân vật, cảnh rồi clip. Xem [script mẫu](../../examples/preview.sh). Clip nằm trong assets/ và được episode.json tham chiếu qua animations. Đăng ký clip kiểm tra cả ID cảnh, các đối tượng và loại đối tượng nhận máy trạng thái. Core vẫn đọc được bản ghi nhận diện animation v1.
2. Kiểm tra dữ liệu bằng project validate. Dùng project sample để đọc trạng thái và biến đổi của các đối tượng có track tại một frame. Đối tượng không có track giữ nguyên biến đổi trong cảnh.
3. Lệnh project preview lấy dữ liệu đã kiểm tra ở cùng revision, tính tất cả mẫu chuyển động rồi gửi JSON cho Blender. Blender chỉ chạy trình điều khiển đóng gói cùng KAE. Dự án không cung cấp mã Python.
4. Cycles CPU tạo ảnh PNG RGB 8 bit. Mỗi workspace chỉ chạy một lần preview tại một thời điểm. Chỉ sau khi kiểm tra số thứ tự, kích thước, CRC và dữ liệu ảnh, công cụ mới chuyển thư mục kết quả vào outputs/preview-UUID. Khi bị lỗi, xem error.code và error.message. Nếu chương trình bị buộc dừng, thư mục tạm có thể còn lại trong outputs/.

## Chạy thử trong kho hoặc gói đã giải nén

Cần kích hoạt venv và có lệnh blender trên PATH để dựng ảnh. Đã thử với Blender 4.5.15 LTS. Sample và schema không cần Blender.

```bash
kae schema show animation --schema-version 2 --json
kae schema validate animation --json < examples/motion.json
kae schema validate preview --json < examples/preview.json
bash examples/preview.sh ada_preview 19
kae project sample ada_preview --clip hosted_greeting --frame 19 --json
kae project preview ada_preview --clip hosted_greeting --json < examples/preview.json
```

Dùng tên mới khi chạy script tạo dự án. Khi chạy lại, dùng hai lệnh cuối trên dự án hiện có. Để xem một khung hình, thêm `--frame 19` vào project preview. Xem data.path trong phản hồi để tìm thư mục chứa frame-0019.png. Phần script tạo dự án ghi tiến độ vào stderr.

## Quy ước clip

[Clip mẫu](../../examples/motion.json) dài 120 khung hình ở 24 FPS. Đánh số từ 1 đến duration_frames. Các keyframe là biến đổi tuyệt đối, thứ tự tăng dần. Giữ nguyên giá trị ở hai đầu nếu ngoài đoạn có keyframe. Không nội suy góc theo đường ngắn nhất. Góc Euler tính bằng độ, thứ tự XYZ như [Phase 2](phase-2.md).

Nội suy được đặt trên keyframe đầu của đoạn. Linear dùng t, ease dùng 3t² − 2t³. Bézier dùng đường cong bậc ba với bốn giá trị 0, a, b, 1, trong đó 0 ≤ a ≤ b ≤ 1. Các giá trị là trọng số chuyển đổi theo thời gian chuẩn hóa. Mỗi máy trạng thái áp dụng cho một nhân vật, chuyển từ trạng thái đã khai báo đúng tại frame được chỉ định. Trạng thái là nhãn để truy vấn. Chuyển động đến từ track được tác giả đặt rõ ràng.

## Cảnh, ánh sáng và giới hạn

[Cảnh sân khấu](../../examples/stage.json) và [Ada](../../examples/performer.json) sử dụng các khối cơ bản. Thuộc tính accessories tùy chọn gồm tối đa 128 chi tiết, tên duy nhất, kích thước và vị trí cục bộ tính bằng mét. Chi tiết di chuyển cùng gốc nhân vật trừ khi gắn với một khớp trong clip có poses. Thuộc tính gắn khớp tham gia dấu nhận diện. Dữ liệu Ada có phụ kiện được dùng trong dự án riêng với ví dụ cũ. Bản cũ không đọc được clip v2 hoặc trường accessories.

[Cấu hình preview](../../examples/preview.json) điều khiển vị trí và điểm nhìn camera, tiêu cự mm, màu nền và 1–8 đèn diện tích. Đèn có vị trí, mục tiêu, công suất, kích thước và màu sRGB. Camera và đèn cố định suốt clip. Có thể chọn 640×360 hoặc 1280×720, từ 1 đến 64 mẫu mỗi điểm ảnh. Giới hạn 60 FPS và 20 giây mỗi chuỗi. Với clip dài hơn 20 giây, chọn một frame. Gói lưu mẫu chuyển động trong bộ nhớ nên ưu tiên cảnh nhỏ.

Backend dùng 6 luồng CPU, không gọi GPU hoặc khử nhiễu bằng mô hình. Hình học Blender làm mịn mặt cầu và bo cạnh hộp, trụ. Dữ liệu chuyển động xác định được theo frame. Màu điểm ảnh có thể khác giữa các bản Blender. Từ bản 0.4.1, các clip có poses dùng [bộ xương và biểu cảm](rig.md). Âm thanh và pipeline xuất phim thuộc các giai đoạn sau.

## Kiểm tra riêng trong Blender

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/checks/blender_geometry.py
```

Dùng cùng lệnh với scripts/checks/blender_rig.py để thử các góc vai và khuỷu tay, kiểm tra sự thay đổi lưới miệng, độ khép mắt và khả năng trở về tư thế gốc.

Lệnh kiểm tra tọa độ tâm và kích thước của ba hình cơ bản khi đối tượng cha có tỉ lệ khác nhau trên từng trục. Chạy riêng ngoài bộ pytest thông thường từ kho mã.

## Kết quả kiểm tra bản 0.4.0

Trên Debian 13, CPython 3.13 và Blender 4.5.15 LTS, 157/157 kiểm thử đạt trong kho và 157/157 trên bản cài ngoại tuyến. Ruff đạt cho 40 tệp. Kiểm tra SHA-256 đạt cả 18 tệp trong gói. Kiểm tra biến đổi với đối tượng cha trong Blender đạt cho cả ba hình cơ bản.

Đã dựng đủ 120 ảnh bằng trình điều khiển Blender trên CPU, kiểm tra dữ liệu PNG và đối chiếu điểm ảnh đầu với cuối vòng lặp. Sau khi chuyển bước áp dụng kích thước cục bộ lên trước bước gán đối tượng cha, đã dựng lại khung 19 từ CLI của gói cài. Có 5 trong 230.400 điểm ảnh khác nhau, tối đa 1 mức trên thang 255 mỗi kênh. Không cam kết PNG giống từng byte.

Bản xem nhanh MP4 được ghép riêng từ chuỗi ảnh bằng FFmpeg với bộ lọc bilateral và unsharp thông thường. ffprobe xác nhận H.264, 640×360, 24 FPS, 120 khung, 5 giây. Lệnh project preview của KAE lưu PNG. Chưa kiểm thử GPU.
