# Nhập mô hình cục bộ 0.7

Xem [hướng dẫn chạy ngoại tuyến](offline.md) và [danh sách tài nguyên](../../examples/ASSETS.md). Ví dụ [meadow.sh](../../examples/meadow.sh) kết hợp hai mô hình GLB và năm đối tượng cùng tham chiếu một cây FBX.

## Agent bên ngoài

1. Chọn tệp đáng tin cậy và kiểm tra quyền dùng, sửa, phân phối cùng yêu cầu ghi công. Chuẩn bị JSON theo [mẫu](../../examples/cow.json). Cung cấp id, name, schema_version 1, category (character, prop hoặc environment), author, source, license, license_url và file. Nên gửi cả sha256 từ nguồn đã đối chiếu. KAE ghi nhận thông tin giấy phép do bên gọi khai báo, không xác minh quyền sở hữu.
2. Đọc capabilities, kiểm tra schema model-import, gọi library import model. Xem mesh_names, bounds (min và max theo XYZ, mét, Z hướng lên), bones, actions, warnings trước khi bố trí. Chọn ID mới nếu cần thay đổi mục đã đăng ký. source_sha256 định danh tệp gốc, sha256 định danh bản ghi chuẩn hóa.
3. Trong scene v2, dùng đối tượng như bên dưới. hide_meshes là tùy chọn, nhận tên chính xác từ mesh_names. Phải còn ít nhất một mesh. Dùng transform theo hệ tọa độ KAE. Điểm gốc và tỉ lệ của tác giả được giữ nguyên.
4. Chạy schema validate scene trong workspace có thư viện, sau đó project add-scene với UUID và revision. Gán track transform theo ID đối tượng, chạy project validate và project movie. Agent không gọi Blender trực tiếp.

```json
{"kind":"model","id":"visitor","model_id":"cow","transform":{"scale":[0.37,0.37,0.37]}}
```

## KAE

- Chấp nhận GLB 2.0 và FBX nhị phân tự chứa, đường dẫn tương đối trong workspace, tệp thường tối đa 64 MiB. Không dùng symlink, tham chiếu ảnh ngoài hoặc tải từ URL. Kiểm tra hash nếu được cung cấp. Blender chạy trong thư mục tạm với factory startup, offline và tắt tự chạy script. Đây không phải môi trường cách ly tệp không tin cậy.
- Giới hạn chuyển đổi 120 giây, mỗi mô hình tối đa 500.000 đỉnh và 500.000 tam giác. Thư viện chỉ lưu dữ liệu JSON. Khi thêm cảnh, mỗi model_id được lưu một lần trong models của cảnh, dùng lại cho các đối tượng khác. Sau đó có thể tách dự án khỏi thư viện và tệp nguồn. Mỗi cảnh mới lưu bản sao riêng.
- project mesh trả vertices ở tọa độ thế giới, faces, colors, materials (chỉ số màu theo mặt), smooth, part_id và model_id. Preview và movie dựng cùng dữ liệu. Ảnh màu nhúng được lấy mẫu tại tâm UV từng tam giác khi hỗ trợ. Không giữ đầy đủ vật liệu PBR, độ trong suốt, ảnh gốc hoặc màu đỉnh. Kiểm tra warnings.
- Nhân vật nhập có tư thế nghỉ cố định. Có thể xoay và tịnh tiến toàn bộ nhân vật. Không dùng project perform cho kind model. Từ 0.8, dùng [project animate](skeletal.md) để phát clip xương và chuyển động tác.
