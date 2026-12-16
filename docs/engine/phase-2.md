# KAE 0.3.0 — Scene and Character Foundation

## Dữ liệu và tương thích

Giữ episode.json và giao thức CLI ở phiên bản 1. Các định nghĩa scene và character phiên bản 1 vẫn được đọc và kiểm tra như bản ghi nhận diện. Phiên bản 2 có đủ dữ liệu để tạo hình học. Không tự nâng cấp bản ghi cũ. Một dự án có thể chứa cả hai phiên bản, nhưng cảnh cần tạo lưới phải dùng nhân vật v2. Sao lưu trước khi dùng dữ liệu v2 với công cụ cũ vì Core 0.2 không nhận dạng chúng.

## Ví dụ không cần nhân vật

Trong workspace đã khởi tạo, dùng tên mới. Kiểm tra bản nháp rồi nhập và xuất qua CLI.

```bash
kae schema show scene --schema-version 2 --json
kae schema validate scene --schema-version 2 --json < examples/scene.json
created=$(kae project create workshop_demo --json)
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["project_id"])' <<< "$created")
kae project add-scene workshop_demo --id "$id" --revision 1 --json < examples/scene.json
kae project mesh workshop_demo --scene workshop --json
```

Để xem cách thêm nhân vật trước cảnh, đọc [demo.sh](../../examples/demo.sh). Khi hai tác nhân ghi đồng thời, một bản sửa có thể trả CONFLICT. Đọc lại project info trước khi quyết định gửi lại.

## Hệ tọa độ và vật liệu

- Hệ tay phải, Z hướng lên, đơn vị mét. Nhân vật hướng về phía âm của Y. Vị trí của nhân vật tính tại chân, vị trí của khối tính tại tâm.
- Mỗi khối nằm trong lập phương cạnh 1, tâm ở gốc. Hộp có 6 mặt, hình trụ và hình cầu có 16 phân đoạn quanh trục Z. Các mặt liệt kê chỉ số đỉnh từ 0 theo chiều nhìn từ ngoài vào ngược kim đồng hồ.
- Transform.apply nhân scale dương theo từng trục, xoay lần lượt quanh X, Y, Z cố định theo độ rồi cộng position. Khối con của nhân vật nhận biến đổi cục bộ trước biến đổi của nhân vật. Không có cây đối tượng tùy ý.
- Màu vật liệu dùng bộ ba sRGB trong [0,1]. roughness mặc định 0.5, metallic mặc định 0. Giá trị được bàn giao trong dữ liệu lưới cho backend tương lai.
- Scene.meshes sinh từng lưới theo thứ tự khai báo. Lệnh project mesh gom toàn bộ kết quả vào một phản hồi JSON nên dùng cảnh nhỏ. Cùng dữ liệu tạo cùng hình học. ID dự án và tên tệp UUID được cấp khi ghi.

## Character DNA

[Ví dụ Ada](../../examples/character.json) mô tả chiều cao bằng mét, tỉ lệ cơ thể, bảng màu sRGB dạng #RRGGBB, mắt, mũi, miệng, tính cách, biểu cảm và danh sách clip. Clip và biểu cảm mới là metadata. Character.appearance() tạo các bộ phận ở tư thế trung tính. Đặt nose_size hoặc mouth_width bằng null để ẩn chi tiết tương ứng.

Lưu identity_signature trả về từ schema validate character khi người phụ trách phê duyệt. So sánh chuỗi này cho các lần dùng sau, hoặc gọi candidate.validate_identity(reference) trong Python. Dấu nhận diện gồm ID, tên và đặc điểm ngoại hình. Đổi tính cách hoặc danh sách clip không thay đổi dấu này. Không có cơ sở dữ liệu nhận diện xuyên dự án.

## Khi ghi bị gián đoạn

Lệnh thêm định nghĩa ghi tệp mới rồi kiểm tra toàn dự án trước khi thay episode.json. Khi phát hiện lỗi kiểm tra, lệnh xóa tệp vừa thêm. Nếu tiến trình bị ngắt đột ngột trước khi thay metadata, có thể còn tệp chưa được tham chiếu. Đọc lại project info và đối chiếu danh sách trước khi xử lý. Chỉ dùng tệp đã có trong metadata để tạo lưới.

Các giới hạn số của 0.3.0 ngăn tọa độ tràn khi ghép các phép biến đổi. Mỗi thành phần vị trí và góc xoay có trị tuyệt đối tối đa 10¹². Scale trong [10⁻¹², 10¹²]. Chiều cao nhân vật trong [10⁻⁶, 10⁶] mét. Mỗi chiều của bộ phận phải đạt ít nhất 10⁻¹² mét.

## Nghiệm thu trên Debian 13 x86_64

- 117/117 kiểm thử đạt trong kho và 117/117 đạt từ bản cài độc lập với CPython 3.13. Ruff kiểm tra 32 tệp Python. Đã kiểm tra đủ SHA-256 của 13 tệp trong gói và đối chiếu mã Python trong wheel với kho.
- Đã chạy examples/demo.sh trên gói cài ngoại tuyến trước khi cài pytest. Cảnh hosted tạo 15 lưới, 992 đỉnh và 1.078 mặt đa giác. Hai lần xuất cùng revision cho JSON giống hệt từng byte.
- Kiểm tra hướng mặt, cạnh khép kín, trục xoay, trùng ID, lỗi tham chiếu, thay đổi nhận diện, xung đột revision, tọa độ cực lớn và kích thước cực nhỏ. Không đo tốc độ render, không dựng ảnh và không dùng GPU.
