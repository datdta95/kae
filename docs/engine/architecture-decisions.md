# Quyết định kiến trúc Core 0.2

- **Core dùng chung.** Khán giả và phong cách thuộc về từng dự án. Core nhận dữ liệu thuần để có thể chạy và kiểm thử không cần GPU, trình dựng hình hay dịch vụ mạng.
- **Tách dữ liệu khỏi phần mềm.** Engine có phiên bản phát hành riêng. Mỗi dự án mang phiên bản schema và số lần lưu riêng. Khi có thư viện tài sản, dự án sẽ tham chiếu phiên bản tài sản cụ thể. 0.2 chưa triển khai thư viện.
- **Một nguồn dữ liệu.** Khi sao chép dự án chỉ cần mang thư mục dự án. SQLite lập chỉ mục từ JSON. Nếu ghi chỉ mục gặp lỗi sau khi lưu JSON, giữ bản đã lưu và cảnh báo để tránh người gọi lặp thao tác.
- **Ghi cục bộ.** Dùng khóa tư vấn trên Linux cho các tiến trình KAE, đối chiếu revision trong khóa và thay file nguyên tử. Khóa không điều phối chương trình sửa tệp ngoài KAE hoặc máy khác.
- **Thực thi.** Đăng ký module tường minh, khởi tạo theo phụ thuộc và thu hồi theo thứ tự ngược. Sự kiện đồng bộ, lỗi một subscriber được ghi log để subscriber khác vẫn nhận sự kiện.
- **Giao diện.** CLI cung cấp cùng kết quả cho người dùng và script. Tách log khỏi stdout để bên gọi đọc được JSON. Phiên bản CLI độc lập với schema và phiên bản engine.

## Giao diện Python

- `load_config(root, overrides=None)` trả về cấu hình bất biến. Hai tệp trong config/ phải tồn tại. Mặc định cần đủ khóa, engine và dự án chỉ ghi đè các giá trị cần thiết.
- `Engine(root, overrides=...)` quản lý một vòng đời. Đăng ký module qua `engine.registry.register(module)` trước `initialize()`. Mỗi module khai báo name, tuple dependencies và hai phương thức initialize(), shutdown(). Khi khởi tạo dở dang, shutdown() của module lỗi cũng được gọi để thu hồi tài nguyên.
- Sau `initialize()`, gọi `start()` rồi `shutdown()` trong finally. Gọi lại shutdown() khi đã dừng không làm thay đổi trạng thái. Tạo Engine mới để chạy lần khác.
- `engine.events.subscribe(name, callback)` đăng ký một lần. Thay đổi đăng ký qua subscribe hoặc unsubscribe trong callback có hiệu lực từ lần publish tiếp theo. CLI phát project.validated với UUID dự án khi kiểm tra thành công.
- `ProjectManager(root)` có create(name), load(name, refresh=False) và update(name, project_id, revision, patch). Đặt refresh=True khi cần lập lại chỉ mục. Xem [kiểm thử tích hợp](../../tests/test_integration.py) để chạy một vòng đời có module nhận sự kiện.

Khi shutdown() của module thất bại, registry giữ lại module đó để thử lại trong lần shutdown() tiếp theo. Module đã đóng thành công sẽ không bị đóng lần nữa. Engine giữ trạng thái ERROR cho đến khi dọn xong.
