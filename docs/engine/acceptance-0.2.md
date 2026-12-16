# Nghiệm thu KAE Core Foundation 0.2.1

Ngày 15/12/2026 trên Debian 13.8, CPython 3.13 x86_64. Bản 0.2.1 giữ hợp đồng CLI phiên bản 1 và bổ sung khởi tạo workspace, tra cứu và kiểm tra bản nháp cho năm loại dữ liệu.

- 73/73 kiểm thử đạt trong workspace và 73/73 đạt trên gói cài ngoại tuyến đã giải nén vào thư mục mới. Ruff check và format --check đạt trên 24 tệp.
- Kiểm tra SHA-256 đạt 9/9 tệp. Cài bằng --no-index và --no-cache-dir, pip check đạt. Đã chạy tạo workspace, tạo và kiểm tra dự án, kiểm tra bản nháp tiếng Việt trước khi cài riêng pytest.
- Khởi tạo đồng thời chỉ cho một lần thành công. Giữ nguyên config đã tồn tại kể cả thư mục trống và liên kết tượng trưng. Cần hệ thống tệp hỗ trợ renameat2 với RENAME_NOREPLACE. Khi thiếu hỗ trợ, lệnh dừng và không xuất bản cấu hình dở dang.
- Kiểm tra bản nháp qua stdin không ghi tệp. Dữ liệu sai mã hóa UTF-8 trả lỗi có trường file bằng stdin. Hợp đồng scene, character và animation chỉ xác nhận các trường nhận diện trong Core 0.2.

## Kết quả bản 0.2.0 trước đó

Ngày 15/12/2026, Debian 13.8 amd64, Python 3.13.5. Đối chiếu [mục 11](../../writing-block.md#11-definition-of-done--core-foundation-02).

| Tiêu chí | Kết quả và minh chứng |
| --- | --- |
| 1–2. Cài đặt, venv | Đạt. Cài editable và cài gói thông thường trong venv mới từ wheel cục bộ. pip check đạt. |
| 3. Khởi tạo và dừng | Đạt. test_engine.py và test_integration.py kiểm tra trạng thái, lỗi khởi tạo, thử lại khi dọn module thất bại. |
| 4–5. Cấu hình và log | Đạt. test_config.py, test_logger.py và chạy CLI xác nhận log trên stderr và logs/kae.log. |
| 6–8. Module, phụ thuộc và sự kiện | Đạt. test_registry.py và test_events.py kiểm tra trùng tên, thiếu phụ thuộc, chu trình, thứ tự và lỗi subscriber. |
| 9–10. Dự án và báo lỗi | Đạt. test_project.py, test_validation.py và test_cli.py kiểm tra tạo, nạp, di chuyển, xung đột ghi, tham chiếu sai, UTF-8, vị trí lỗi và khôi phục chỉ mục. |
| 11. Kiểm thử | Đạt 58/58 trong workspace và 58/58 khi chạy từ ngoài kho trên bản cài độc lập. Ruff check và format --check đạt cho 21 tệp Python. |
| 12–14. CPU, không AI, không cloud | Đạt. Không gọi GPU, Blender, FFmpeg hay dịch vụ bên ngoài. Gói runtime khai báo Pydantic 2.12.5. Đã kiểm tra danh sách phụ thuộc cài đặt. |
| 15. Hướng dẫn | [README](../../README.md) có lệnh cài đặt, chạy CLI và kiểm thử. |

Lần cài trực tuyến đầu không lấy được setuptools. Đã dùng wheel từ cache để cài ngoại tuyến. pytest 9.2.0 nằm trong venv, Ruff 0.15.9 dùng bản sẵn có của người dùng. Chưa xác minh cài toàn bộ extra dev từ mạng. Không kiểm tra được trạng thái Git vì phiên làm việc không thấy metadata của repository.

Phạm vi xác nhận chỉ gồm Core và CLI trên máy cục bộ. Chưa có backend 3D, import dự án, sản xuất âm thanh hay xuất video.

## Kiểm tra bổ sung gói ngoại tuyến

Trên bản giải nén mới, SHA256SUMS khớp cả 9 tệp. Đã cài bằng pip với --no-index và --no-cache-dir, kiểm tra cấu hình, tạo demo và kiểm tra dự án trước khi cài riêng pytest từ kho wheel cục bộ. Hai tiến trình cập nhật cùng revision cho một lần ghi thành công và một lỗi CONFLICT. JSON và SQLite khớp ngay sau khi ghi. Đã thử khôi phục catalog trên cùng ProjectManager và bàn giao các tệp định nghĩa do người quản lý đặt sẵn.
