# Đạo diễn cảnh 0.10

KAE chạy ngoại tuyến với Python, Pydantic, Blender và FFmpeg. Agent bên ngoài chọn diễn xuất, cảnh và góc máy, chuẩn bị JSON và đánh giá kết quả. KAE kiểm tra tham chiếu, tính đường đi, biến dạng lưới và dựng phim. [Cài đặt và chạy demo](offline.md#đạo-diễn-cảnh-và-chuyển-động-010).

## Dùng lại cảnh

Xem [parade.sh](../../examples/parade.sh) để ghép diễn viên vào cảnh. Chạy `kae library add scene --json < examples/parade.json` để lưu scene v2. Tìm theo tên, ID nhân vật hay mô hình bằng `kae library search scene --query "balloon rio" --json`. Xem danh sách phụ thuộc với `kae library info scene --asset parade --json`.

Cảnh lưu đạo cụ, vật liệu, thiết lập studio và bản sao mô hình nhập. Các nhân vật KAE được tham chiếu bằng ID. Thêm họ vào dự án bằng project use-character trước khi chạy `kae project use-scene NAME --asset parade --id UUID --revision N --json`. Mỗi lần ghi thành công, dùng revision mới mà CLI trả về. Sau khi lưu, có thể mở dự án độc lập với thư viện.

Trong [parade.json](../../examples/parade.json), studio điều khiển ánh sáng Workbench của movie. rotation_deg xoay đèn từ −180 tới 180 độ, shadow đặt độ đậm bóng từ 0 tới 1, exposure từ −5 tới 5. Đặt shadow bằng 0 để tắt bóng. Preview dùng đèn diện tích của Cycles khai báo trong lights riêng, nên màu và bóng có thể khác phim.

## Máy quay

Cả preview và movie nhận camera ở khung 1 và danh sách camera_keys tùy chọn. Mỗi khóa chỉ định frame tăng dần, position, target, lens_mm và cách đi tới khóa đó. Dùng smooth để tăng và giảm tốc, linear để nội suy tuyến tính, cut để giữ góc cũ đến đúng khung mới. Giữ điểm ngắm khác vị trí máy quay trong suốt đường đi.

[parade-movie.json](../../examples/parade-movie.json) cắt ở các khung nguồn 14, 26 và 37. Clip 12 fps chuyển thành phim 24 fps với các khung cắt tương ứng 27, 51 và 73. KAE lấy mẫu giữa các khóa theo thời gian nguồn, kể cả khi chỉ xem một khung. Lưu tệp camera cùng dự án để tái tạo cách dựng.

## Biểu cảm

Dùng [surprise.json](../../examples/surprise.json) làm mẫu expression. Tại mỗi khóa, blink khép mắt, smile nâng khóe miệng, mouth_open mở miệng và mouth_round thu chiều ngang. Mỗi giá trị trong đoạn 0–1, bỏ trống là 0. KAE nội suy theo thời gian cục bộ tính từ start_frame của binding. Dùng project perform cho nhân vật KAE có các bộ phận tương ứng. Khẩu hình do người dùng hoặc Agent đặt theo khung. KAE chưa xử lý âm thanh hoặc điều khiển khuôn mặt của GLB/FBX.

## Chuyển chuỗi giữa các bộ xương

[relay.sh](../../examples/relay.sh) dùng [salute](../../examples/salute.json) và [kế hoạch relay](../../examples/relay.json) để chuyển Idle và Cheer từ Mage sang Rogue. Đặt sequence, donor_id và donor_file trên binding đích. Đặt loop trong từng đoạn. Dùng tên action của nguồn.

Blender ghép tư thế nguồn rồi chuyển góc xoay theo trục nghỉ của xương đích. Tịnh tiến và tỉ lệ của nguồn không chuyển theo. KAE ưu tiên tên trùng, sau đó xét tên không gian, dấu phân cách, bên trái/phải và bí danh phổ biến như hips và pelvis. Tên mơ hồ hoặc quan hệ tổ tiên không tương thích sẽ gây lỗi nếu không thể ghép tự động. Khi chỉ định mapping, chỉ các cặp đã chọn được dùng. Kiểm tra sources[].resolved_mapping, mapped_bones và warnings trong phản hồi project animate. Luôn xem thử tư thế thật vì hai rig có thể khác tỉ lệ.
