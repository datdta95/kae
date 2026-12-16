# Kiểm tra bố cục và va chạm trong cảnh studio

`story review` kiểm tra tư thế đã bake của mỗi khung khi shot bật `studio`. Các trạng thái liên tục được gộp thành một khoảng khung, tính từ 1.

- `actor_out_of_frame` báo vai có nhóm mắt khi toàn bộ các hộp bao đã biến đổi nằm ngoài cùng một mặt của vùng nhìn. Vai không có mắt được loại khỏi kiểm tra bố cục để tránh đánh dấu đạo cụ và hậu cảnh.
- `head_cropped` báo phần đầu vượt mép trên khi tâm của ít nhất một phần mắt còn trong hình. Tiêu chí này giúp giảm cảnh báo cho vai đã rời khỏi mép trên. Các cảnh cận có chủ đích và vai có mắt được bố trí ngoài hình vẫn cần người duyệt đối chiếu.
- `body_penetration` đo hai cầu của `physics.bodies` từ tâm đặt ban đầu cộng chuyển vị đã bake. Báo khi độ xuyên vượt 2 mm hoặc 2% bán kính nhỏ hơn, lấy ngưỡng lớn hơn. Trường `metres` ghi độ xuyên lớn nhất trong khoảng.

Kiểm tra dùng vùng nhìn hình học và hình cầu va chạm. Kiểm tra bằng mắt vẫn cần cho che khuất, mép dưới và mép bên của khuôn mặt, sàn nghiêng, va chạm hình bất quy tắc và lựa chọn bố cục có chủ đích.
