# Tìm đường và vật rơi

Hai hàm trong `kae.story.motion_math` dùng số thực và chạy cục bộ trên CPU. Đơn vị tọa độ, độ cao và bán kính là mét. Thời gian tính bằng giây.

## Đường đi trên XY

`route(start, end, obstacles, radius)` trả danh sách điểm XY theo thứ tự đi, gồm điểm đầu và điểm cuối. Mỗi vật cản là một hình chữ nhật tĩnh có dạng `(xmin, ymin, xmax, ymax)`. Bán kính mở rộng hộp riêng theo hai trục, tạo khoảng cách bảo thủ tại các góc. Đường có thể đi dọc biên đã mở rộng. Tăng bán kính để chừa thêm khoảng hở khi nội suy tư thế.

Bộ tìm đường thử đoạn thẳng trước. Nếu đoạn bị chặn, nó xét đường nhìn thẳng qua các góc của hộp và dùng Dijkstra với khoảng cách Euclid. Khi các đường có độ dài bằng nhau, thứ tự góc theo tọa độ giữ kết quả ổn định. Điểm đầu hoặc cuối nằm trong phần bên trong của hộp đã mở rộng, hoặc đích bị bao kín, sẽ báo `ValueError`. Cách này phù hợp với số lượng nhỏ vật cản trong một cảnh. Địa hình, chiều cao và chướng ngại đang chuyển động cần được xử lý ở bước khác.

## Rơi và nảy thẳng đứng

`fall(height, seconds, restitution=0.0, gravity=9.81)` lấy độ cao khi vật thả từ trạng thái đứng yên, tương đối với một mặt sàn ngang cố định. Hệ số nảy từ 0 đến 1 nhân với vận tốc khi chạm sàn. Với 0, vật nằm lại trên sàn ngay lần chạm đầu tiên. Với 1, vật nảy tới độ cao ban đầu mỗi lần. Với giá trị ở giữa, tổng thời gian các lần nảy là một cấp số nhân và vật dừng ở cuối khoảng đó. Hàm tính trực tiếp tại thời điểm yêu cầu, đồng nhất khi dựng toàn cảnh hoặc một đoạn cắt.

Mô hình chỉ tính độ cao và tiếp xúc với sàn. Xoay vật, va chạm ngang và tương tác giữa nhiều vật thể cần mô hình khác.

```sh
.venv/bin/python -m pytest -q tests/test_motion_math.py
.venv/bin/ruff check kae/story/motion_math.py tests/test_motion_math.py
```
