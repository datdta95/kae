# Bộ giải IK hai đoạn

`kae.character.ik.solve_two_bone(root, target, pole, upper, lower)` tính vị trí
khớp gối và đầu chân theo hai độ dài cố định. Ba điểm đầu vào là bộ ba XYZ trong
cùng hệ tọa độ, với pole là điểm dùng để chọn phía gập gối. Hàm chạy trên CPU,
xử lý từng tư thế độc lập và chỉ dùng phép tính hình học.

Với mục tiêu nằm trong tầm với, đầu chân trùng với mục tiêu. Với mục tiêu ngoài
tầm với, khoảng cách từ gốc đến đầu chân được giới hạn trong khoảng
`abs(upper - lower)` đến `upper + lower`. Bộ giải giữ hai độ dài ổn định trong
giới hạn sai số dấu phẩy động.

Đặt pole lệch khỏi đường nối gốc với mục tiêu để điều khiển hướng gập rõ ràng.
Khi pole gần như đồng tuyến, bộ giải dùng trục tọa độ ít song song nhất với
hướng chân để tạo mặt phẳng gập. Khi mục tiêu trùng gốc, hướng từ gốc đến pole
gợi ý hướng gập, với trục X làm mặc định nếu pole cũng trùng gốc.

Để kiểm tra bộ giải, chạy `.venv/bin/python -m pytest -q tests/test_ik.py`.
