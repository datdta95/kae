---
name: kae-originality
description: Dùng khi so sánh các tập KAE, phân biệt tái sử dụng nhân vật với lặp nội dung hoặc đánh giá thay đổi giữa các bản dựng.
---

# KAE · Tính nguyên bản

## Đối chiếu đúng đơn vị

1. Lập danh sách tập, phiên bản, ngôn ngữ và quan hệ giữa các bản dựng. Tách bản dịch, đoạn trích, bản thử A/B khỏi tập độc lập. Ghi rõ phạm vi thiếu nếu chỉ có một tập. Với kênh lớn, lấy thêm các tập mới, tập nổi bật và tập dùng chung mẫu.
2. Từ thư mục skill, chạy trên các JSON kịch bản nguồn có shots, không dùng tệp MP4 hay dữ liệu nội bộ dự án.

```sh
python3 scripts/compare.py "$CURRENT" "$OTHER" > "$WORK/overlap.json"
```

Có thể truyền thêm đường dẫn sau OTHER. Mã 0 là so sánh thành công, 2 là lỗi đầu vào. Đọc số lượt thoại chung, câu chuẩn hóa và cấu trúc shot theo thứ tự. Kiểm tra lại câu lặp, lời chào, điệp khúc và cảnh câm. Kết quả không đo sự giống nhau về ngữ nghĩa, hình, âm thanh hoặc quyền tác giả. Hai bản dịch có thể không trùng chữ nào.
3. So thủ công mục tiêu, trở ngại, lựa chọn tạo hậu quả, cách giải quyết, hành động nhìn thấy, góc máy và âm thanh. Đánh dấu bằng mã shot và mốc thời gian. Phân biệt phần nhận diện chung với phần câu chuyện thay đổi. Xem [chính sách YouTube](https://support.google.com/youtube/answer/1311392) trước khi nhận xét rủi ro.
4. Thử thay tên nhân vật và bỏ phần mở đầu. Nếu toàn bộ quyết định và kết quả vẫn giống tập trước, đề xuất thay một hành động có hệ quả. Ví dụ thay vì lại tìm đường theo tiếng chim, để Píp chủ động im lặng nghe bạn rồi chọn đường theo dấu chân. Bàn giao cặp tập, bằng chứng, điểm khác có ý nghĩa, phần cần xem lại cho `$kae-screenplay`. Không đặt ngưỡng phần trăm đậu.

Làm việc trên bản xuất và bản nháp cục bộ. Chỉ thao tác dự án KAE qua CLI. Giữ AI và ML ngoài sản phẩm và pipeline. Không gửi tư liệu, đăng, đổi cài đặt hay đặt lịch nếu chưa được giao rõ.
