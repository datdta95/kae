# Tập phim và hàng đợi cục bộ 0.12

Xem [cách cài đặt và chạy](offline.md) và [kịch bản CLI](../../examples/bounce.sh). Cảnh mẫu gồm Ada theo dõi một quả bóng đỏ nảy qua ba bậc. Phim 72 khung có lời thoại và tiếng chuông đặt theo thời gian va chạm.

## Chuyển động và va chạm

Trong [pose track](../../examples/follow-ball.json), đặt curve bằng continuous để chuyển qua các mốc trung gian cùng chiều mà không dừng ở mỗi mốc. KAE nội suy Hermite theo góc XYZ, dùng trung bình điều hòa của vận tốc hai phía và dừng ở cực trị. Dùng smooth mặc định để giữ hành vi cũ. Biểu cảm vẫn theo smoothstep.

Trong mỗi shot của [timeline](../../examples/bounce.json), bodies chứa tối đa 16 quả cầu solid có tỉ lệ đều. Khung đầu dùng vị trí và góc ban đầu của cảnh. velocity theo m/s, gravity theo m/s² hướng xuống, floor theo mét trên trục Z. restitution và friction nằm trong đoạn 0–1. spin xấp xỉ chuyển động lăn khi tiếp xúc.

Mỗi quả cầu có thể khai báo tối đa 16 obstacles là hộp solid tĩnh không xoay. KAE kiểm tra quãng đường di chuyển trong 10 bước nhỏ mỗi khung hình. Không tính va chạm giữa các quả cầu, vật biến dạng hay nhân vật. Quả cầu và hộp không thể đồng thời có track biến đổi hoặc bị cầm trong shot. Có thể dùng look để theo dõi. Mỗi shot tính lại từ trạng thái ban đầu. Muốn xem tọa độ, đưa phần timeline vào project inspect-timeline rồi đọc samples[].transforms.

## Chốt tập và tiếp tục dựng

1. Agent chọn dự án, xác nhận revision và duyệt timeline. Lệnh episode add nhận tệp có ID tập mới. KAE lưu thông tin dự án, dữ liệu từng khung và âm thanh đã trộn trong outputs/queue.sqlite3. Tập chỉ dùng được với phiên bản KAE đã tạo ra nó. Nếu đổi nội dung, tạo ID mới.
2. Gọi queue add với ID tập. Nhiều việc có thể dùng chung một tập. Queue run chạy một việc theo thứ tự ID, ưu tiên việc cũ nhất có trạng thái queued, paused hoặc running bị ngắt. Khi không có việc phù hợp, kết quả là idle. Mỗi workspace chỉ có một tiến trình dựng tại một thời điểm.
3. Chọn --limit để dừng sau một số khung mới. Ctrl+C tạm dừng. Khi tiến trình bị tắt đột ngột, trạng thái có thể vẫn là running. Chạy lại cùng ID khi khóa đã được nhả. Với failed, xem error và gọi queue run kèm ID sau khi khắc phục nguyên nhân.
4. Mỗi PNG có tệp SHA-256 đi kèm. KAE kiểm tra mã, cấu trúc PNG và kích thước khi tiếp tục. Khung thiếu hoặc hỏng được dựng lại. KAE tính lại trạng thái các khung trước trong shot để giữ vị trí đạo cụ sau khi thả. Khi đang chạy, completed ghi số khung đã xác nhận theo đợt, checkpoints đếm tệp đánh dấu tại thời điểm tra cứu.
5. FFmpeg ghép các khung và âm thanh. ffprobe kiểm tra luồng hình và tiếng, số khung, độ phân giải, tốc độ và thời lượng. Khi complete, path là MP4 và digest là SHA-256 của phim. Nếu MP4 bị xóa hoặc thay đổi, chạy lại ID để ghép từ các khung còn hợp lệ.

## Phạm vi

Giữ [giới hạn phim ngắn](timeline.md) 20 giây, 24 fps, 1080p. Dữ liệu hàng đợi mang tính cục bộ. Để chuyển máy, bàn giao dự án cùng JSON tập và WAV rồi tạo việc mới. Việc đóng gói tự động và nghiệm thu tập 5–10 phút chưa hoàn thành.
