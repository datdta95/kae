# Lưới cao độ địa hình

KAE dùng lưới cao độ để lấy mẫu bề mặt tiếp xúc của cảnh. Mọi tọa độ tính bằng mét theo hệ trục thế giới của KAE, với Z hướng lên.

```json
{
  "origin": [-1, 4],
  "spacing": 2,
  "heights": [
    [0, 4, 8],
    [8, 16, 24]
  ]
}
```

- `origin` là tọa độ XY của phần tử đầu tiên. `spacing` là khoảng cách dương giữa hai mẫu liền kề, dùng chung cho hai trục.
- `heights` chứa cao độ Z tuyệt đối. Hàng kế tiếp tăng Y và cột kế tiếp tăng X. Các hàng phải có cùng số cột. Một hàng hoặc một cột tạo bề mặt phẳng theo chiều còn thiếu.
- `height(x, y)` nội suy song tuyến tính trong ô chứa điểm. Ví dụ trên trả cao độ 7 mét tại `(0, 5)`.
- `normal(x, y)` trả pháp tuyến đơn vị hướng lên từ đạo hàm của cùng bề mặt. Khi điểm nằm đúng đường nối các ô, đạo hàm lấy phía tăng tọa độ nếu phía đó có ô.
- Ngoài biên, cao độ dùng giá trị tại điểm gần nhất trên lưới và độ dốc theo chiều đi ra ngoài bằng 0.

Mô-đun lấy mẫu chạy trên CPU và dùng công thức xác định. Lưới mô tả một cao độ duy nhất cho mỗi tọa độ XY, nên phù hợp với mặt đất và dốc thay đổi liên tục. Công việc dựng hình bề mặt nhìn thấy trong cảnh do phần khai báo hình học đảm nhiệm.

Kiểm thử bằng `.venv/bin/python -m pytest -q tests/test_terrain.py`.
