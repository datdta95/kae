# Trao đạo cụ trong Cinema

Dùng hai `grips` chung một `prop` với khoảng thời gian liền kề. Khai báo `part` và `offset` cho gốc giữ của mỗi bàn tay. Dàn hai tay gặp gần cùng điểm trong cảnh. Cinema tự thêm tối đa sáu khung nội suy khi đổi tay giữa hai grip liền kề và grip nhận dùng `approach: 0`. Khoảng ngắn hơn dùng số khung còn lại. Với một grip chỉ có một khung, cần kéo dài grip để có đủ thời gian chuyển. Giá trị `approach` dương vẫn do tác giả điều khiển.

Đạo cụ bắt đầu chuyển tại vị trí kết thúc grip trước và bám gốc tay nhận sau khoảng nội suy. Vị trí từng phần của đạo cụ giữ độ lệch tương đối với gốc. Cảnh Cinema tiếp tục giải IK cho tay có nhóm `armChain` trên rig workshop kể cả khi giữa hai cử chỉ không có cue `gestures`.

Xem vài khung trước và sau điểm trao để xác nhận tay người nhận đã tới vật, lát cắt vẫn khớp và không có chi tiết xuyên qua nhau. Nội suy gốc và IK hai đoạn dùng vị trí đã dàn. Chúng không giải va chạm cho toàn bộ cánh tay hoặc xoay đạo cụ theo hai bàn tay.
