# Kinetic Animation Engine

Đọc [đặc tả](writing-block.md) và [quy trình phát triển](docs/engine/development-workflow.md) trước khi sửa mã. Giữ quy trình điều phối của người dùng. Phạm vi hiện tại là Phase 5 — Production Pipeline, gồm thư viện 0.5, xuất MP4 ngắn 0.6, nhập mô hình 3D 0.7, chuyển động xương 0.8, quản lý chuỗi động tác 0.9 và camera, biểu cảm, thư viện cảnh, chuyển chuỗi động tác 0.10. Bản 0.11 hỗ trợ âm thanh, khẩu hình, tương tác và ghép cảnh ngắn. Bản 0.12 bổ sung chuyển động liên tục, va chạm, tập phim và hàng đợi dựng phim ngắn. Bản 0.13 bổ sung gói tập, nhật ký, quản lý cache, ghép đoạn và mốc âm vị. Bản 0.14 nhập WAV và xử lý cấu hình giọng. Agent có thể chuẩn bị WAV bằng VieNeu ngoài KAE. Bản 0.15 mở rộng ánh sáng, camera và biểu cảm. Bản 0.16 hỗ trợ duyệt nhanh và dùng lại khung hình. Bản ứng viên 1.0.0rc1 kiểm tra thời gian AAC và ghép phim dài từ đoạn ngắn. Giữ tương thích Core 0.2.

- Core chạy cục bộ bằng CPU. Không đưa AI, ML, mạng nơ-ron, mô hình sinh, API AI hay dịch vụ đám mây vào sản phẩm hoặc pipeline.
- Dùng Python có type hints, dữ liệu JSON khai báo và SQLite cục bộ. Tách Blender khỏi Core. Không dùng khử nhiễu bằng AI. Chỉ render preview ngắn.
- Agent sản xuất chỉ thao tác dự án qua [CLI](docs/interfaces/tool-contract.md). Tách vai trò phát triển khỏi [vận hành](docs/production/production-workflow.md).
- Viết test cùng thay đổi. Chạy pytest và Ruff trong .venv. Không sửa dự án thật để chạy thử. Báo rõ phần chưa kiểm chứng.
