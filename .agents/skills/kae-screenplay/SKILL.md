---
name: kae-screenplay
description: Viết hoặc chuyển thể ý tưởng, lời kể, kịch bản đạo diễn và bài minh họa thành phân cảnh KAE, chia shot, định thời và xuất story hoặc script JSON.
---

# KAE · Viết kịch bản

Với đối thoại, dùng `$kae-dialogue` để nối câu trả lời với tín hiệu vừa nhận và ghi phản ứng của người nghe. Tôn trọng yêu cầu giữ nguyên lời. Để ghi chú diễn xuất ngoài JSON của KAE.

## Từ ý tưởng đến cảnh quay

Đọc yêu cầu về khán giả, mục đích, thời lượng, ngôn ngữ và giới hạn nội dung. Bảo toàn lời thoại, mốc cảnh, tên riêng mà người dùng yêu cầu giữ. Nếu cần rút gọn, đưa phần thay đổi vào ghi chú. Tách lời dịch khỏi bản gốc. Với minh họa kỹ thuật, ghi trạng thái đầu, nguyên nhân, thay đổi quan sát được và trạng thái cuối. Với truyện, xác định điều nhân vật muốn, trở ngại, hành động và kết quả.

Viết bản đạo diễn có thể đọc độc lập. Đặt mã ổn định cho tập, cảnh, shot và lượt thoại. Mỗi shot ghi thời điểm bắt đầu, thời lượng, bối cảnh, bố cục và chuyển động máy, vật thể và vị trí đầu/cuối, hành động nhìn thấy được, âm thanh, lời thoại, người nói, nhịp nghỉ và cảm xúc. Giữ hướng nhìn, tay cầm đạo cụ và vị trí qua điểm cắt. Khi không có thoại, mô tả cách hình ảnh truyền đạt ý chính. Không ép thêm nhân vật vào phim kỹ thuật.

Đọc [mẫu đạo diễn](references/sample.md) và [story tương ứng](assets/signal.json) khi cần khởi đầu. Dùng bảng shot và ghi chú diễn xuất làm tài liệu ngoài KAE. Chỉ chuyển trường mà schema đang chạy chấp nhận vào JSON.

## Ánh xạ và kiểm chứng

1. Trong môi trường cài KAE, chạy `kae capabilities --json`. Đọc `kae schema show story --json` hoặc `kae schema show script --json` và quy ước ở `docs/engine/story.md` khi có mã nguồn. Dùng story tự chứa nếu đã có materials, assets, actions và shots. Dùng script với kit đã định danh nếu nhiều tập chia sẻ tài sản. Thiếu tài sản thì bàn giao danh sách cần chuẩn bị cùng bản đạo diễn và đánh dấu tham chiếu chờ xác minh.
2. Ở 24 fps, đổi **các biên tuyệt đối** sang khung, lấy hiệu hai biên để tính số khung shot. Mốc trong shot bắt đầu ở 1 và tính cả hai đầu. Với khoảng giây [a,b) tính từ đầu shot, lấy start = round(24a)+1, end = round(24b). Xử lý mốc ngắn hơn một khung và kiểm tra tổng khung bằng thời lượng yêu cầu. Shot dài được KAE chia thành đoạn tối đa 480 khung. Kiểm tra giới hạn phim theo phiên bản.
3. Gắn thoại vào shot. Để khoảng nghỉ thực tế, đo WAV trước khi chốt nhịp. Nếu hai người đồng thanh, tạo hai dòng cùng văn bản và mốc. ID actor phải trỏ đến placement có mouth. Lời dẫn ngoài hình không cần actor. Bàn giao thoại cho `$kae-voice` và chỉ dẫn thị giác cho `$kae-scene` nếu phạm vi cần sản xuất.
4. Khi cần JSON dùng được, kiểm tra trong thư mục mới. Với story chạy `kae schema validate story --json < story.json` rồi `kae story stage --json < story.json`. Với script, khởi tạo workspace mới, đăng ký kit bằng CLI và chạy `kae schema validate script --json < script.json`, `kae story stage --asset ID_KIT --json < script.json`. Kiểm tra mã thoát, ok, data.frames, fps, segments và workspace. Thao tác stage tạo lịch. Chỉ dựng khi được giao.
5. Bàn giao kịch bản, bảng thời lượng, dữ liệu có thể tái sử dụng và bằng chứng kiểm tra. Nêu rõ phần chưa có WAV, chưa dựng hoặc chưa duyệt. Nếu người dùng chỉ cần bản viết, dừng ở bản viết.

## Thử kể bằng hình

Theo [Disney Story](https://www.disneyanimation.com/process/story/), phác ba hình cho một bước ngoặt. Ghi nhân vật muốn gì, điều gì làm họ đổi ý và hành động cho thấy quyết định mới. Che lời kể và hỏi người xem hiểu chuyện gì vừa thay đổi. Nếu họ chỉ đoán được nhờ câu giải thích, thử sửa hành động trước. Bàn giao cho `$kae-storyboard` cùng thời lượng dự kiến.
