---
name: kae-youtube-publishing
description: Dùng khi chuẩn bị tiêu đề, mô tả, ảnh thu nhỏ, phụ đề, ngôn ngữ, phân loại Shorts và gói phát hành YouTube cho phim KAE.
---

# KAE · Gói đăng YouTube

## Chuẩn bị gói cục bộ

1. Xác định bản phát, tập hay trích đoạn, người xem, tiếng gốc và đích phát. Lấy thông số bằng `$kae-delivery`. Đối chiếu [quy tắc Shorts](https://support.google.com/youtube/answer/15424877) theo ngày đăng, tỷ lệ và độ dài. Clip ngang 16:9 dài 15,5 giây vẫn là video ngang. Nếu cần bản dọc, duyệt lại vị trí mặt, hành động và chữ. Không kéo giãn hình.
2. Cho hai tiêu đề trung thực, một mô tả ngắn đúng nội dung, nguồn và ghi công theo giấy phép. Phân biệt ngôn ngữ trong metadata. Chọn khung thật cho [ảnh thu nhỏ](https://support.google.com/youtube/answer/72431) bằng mốc thời gian, xem ở kích thước điện thoại và kiểm tra chủ thể. Không hứa cảnh đoàn tụ khi phim mới có tiếng gọi. Không nhồi [thẻ từ khóa](https://support.google.com/youtube/answer/146402).
3. Ưu tiên bản sạch có phụ đề rời đúng ngôn ngữ để có thể tắt. Nếu chỉ có chữ gắn vào hình, ghi rõ hạn chế và thử phát tránh hai lớp chữ. Kiểm tra đầu, cuối, chuyển câu, dấu tiếng Việt, tên vai, tốc độ đọc và khớp hình. Không dùng lại SRT bản khác khi chưa đối chiếu. Giữ bản truy cập có thông tin người nói và âm thanh cần thiết.
4. Dùng [phiếu bàn giao](references/release.md). Đính kèm báo cáo `$kae-youtube-compliance` và QC, ghi rõ cảnh báo, quyền và các lựa chọn Studio đề xuất. Nếu thiếu dữ liệu kênh, ghi chưa biết. Đóng gói riêng các tệp công khai và ghi chú nội bộ. Không kèm dữ liệu riêng, hợp đồng hoặc tệp dự án trong gói công khai.
5. Mặc định dừng ở bản nháp cục bộ. Khi được giao đăng, tuân thủ đúng kênh, phạm vi hiển thị và thời điểm đã được giao. Không tuyên bố đã đăng nếu chưa có xác nhận. Sau khi có dữ liệu được phép, chuyển cho `$kae-retention`.

Làm việc trên bản xuất và bản nháp cục bộ. Chỉ thao tác dự án KAE qua CLI. Giữ AI và ML ngoài sản phẩm và pipeline. Không gửi tư liệu, đăng, đổi cài đặt hay đặt lịch nếu chưa được giao rõ.
