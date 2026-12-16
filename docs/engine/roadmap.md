# Nghiệm thu KAE 1.0

Theo [lộ trình gốc](../../writing-block.md#7-development-roadmap), KAE đang ở giai đoạn 5 trong 5. Các mốc dưới đây là đề xuất để nghiệm thu engine. Số mốc không ấn định số bản phát hành.

## Phạm vi đã kiểm chứng

| Giai đoạn | Chức năng đã có | Minh chứng |
| --- | --- | --- |
| 1. Core | Vòng đời engine, cấu hình, module, sự kiện, lưu và kiểm tra dự án | [Nghiệm thu Core](acceptance-0.2.md) |
| 2. Cảnh và nhân vật | Hình học, vật liệu, định danh nhân vật, mô hình nhập | [Cảnh](phase-2.md), [mô hình](models.md) |
| 3. Hoạt hình | Keyframe, trạng thái, chuyển động xương, camera và Blender | [Animation](phase-3.md), [đạo diễn](direction.md) |
| 4. Âm thanh | WAV, thoại Việt và Anh, khẩu hình theo mức âm, âm vị hoặc mốc thủ công, [xử lý giọng](voice.md) | [Timeline](timeline.md) |
| 5. Sản xuất | Chốt tập ngắn, xếp việc, chạy tiếp, ghép phim, xác nhận đầu ra và lịch sử việc | [Hàng đợi](queue.md) |

Bài thử 0.12 dùng phim 72 khung. Sau lần ngắt ở khung 7, cả 7 khung được giữ lại. Trong lần kiểm tra khác, một khung bị hỏng và một khung bị thiếu. KAE dựng lại đúng hai khung. Trên cùng máy và cùng bộ phần mềm, hai MP4 có cùng SHA-256. Hiện giới hạn vẫn là 20 giây cho mỗi timeline.

## Tiến độ nghiệm thu

1. **Quy trình sản xuất 0.13.** [Gói tập, báo cáo, cache, ghép phim và âm vị](delivery.md) đã có. Còn đo RAM và dung lượng đỉnh khi chạy dài. Giới hạn cache hiện là ước lượng theo từng việc.
2. **Hình ảnh 0.15.** [Hội thoại và cơ cấu tay quay](quality.md) dùng chung CLI và hàng đợi.
3. **Hiệu năng 0.16.** [Duyệt nhanh và dùng lại khung hình](performance.md).
4. **Nghiệm thu 1.0.** [Bài thử kỹ thuật RC1](acceptance-1.0.md) kiểm tra ghép phim bằng các đoạn lặp. Cài ngoại tuyến trên Debian sạch. Thử lại với một câu chuyện và một minh họa kỹ thuật để kiểm tra khả năng tái sử dụng. Tổ chức riêng lượt dựng tập 5–10 phút khi sẵn sàng sản xuất, kiểm tra đồng bộ tiếng, khả năng phục hồi và tài nguyên sử dụng. Đặc tả loại lượt dựng dài khỏi bộ kiểm thử phát triển thường ngày.

Toàn bộ tính năng chạy cục bộ. Agent bên ngoài điều phối qua CLI. KAE không phụ thuộc AI.
