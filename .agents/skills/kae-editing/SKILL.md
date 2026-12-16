---
name: kae-editing
description: "Dùng khi cần chọn điểm cắt, nhịp cảnh và cấu trúc timeline cho đoạn phim KAE ngắn."
---

# Dựng phim cho KAE

## Dựng theo nhịp và kiểm tra continuity

1. Ghi câu hỏi người xem đang theo, thông tin mới của từng shot và phản ứng cần giữ. Cắt thử sớm hoặc muộn quanh hành động, ưu tiên lúc khán giả đã đọc được nhịp cảm xúc. Sau đó kiểm tra hướng nhìn, trục di chuyển, trạng thái đạo cụ và vị trí trọng tâm thị giác. [Walter Murch về sáu tiêu chí dựng phim](https://www.youtube.com/watch?v=s49Al2CMfTI) · [Walt Disney Animation Studios về dựng và nhịp](https://disneyanimation.com/process/editorial--sound/)
2. Dùng `kae schema show timeline --json` để soạn hai bản timeline. Shot tham chiếu clip cùng dự án. Các chỉ số bắt đầu từ 1. `first` và `count` áp dụng trên hình đã lấy mẫu về 24 fps. `movie.camera_keys` theo clip gốc, `interactions` theo đoạn trích, cue âm và mốc miệng theo toàn timeline. Sau khi đổi điểm cắt, tính lại cue toàn phim có liên quan. Shot sau bắt đầu ở khung 1 cộng tổng `count` các shot trước. KAE cắt trực tiếp theo thứ tự mảng. Hợp đồng timeline `docs/engine/timeline.md`
3. Kiểm tra từng bản bằng `kae project inspect-timeline PROJECT --json < timeline.json`, xem mẫu ngay trước và sau điểm cắt. Dùng `kae project timeline PROJECT --json < timeline.json` cho đoạn thử ngắn. Xem một lượt tắt tiếng để kiểm tra kể chuyện bằng hình và một lượt có tiếng để kiểm tra nhịp thoại, nền và Foley.

## Bài tập và tiêu chí duyệt

Dựng cảnh một nhân vật nhìn thấy vật lạ bằng hai phương án cắt sang cận cảnh, một ngay khi hướng mắt đổi và một sau khi phản ứng đã rõ. Căn lại cue cho mỗi bản. Đạt khi người xem xác định đúng ai nhìn gì, hướng chuyển động và trạng thái đạo cụ khớp tại điểm nối, lời thoại dễ theo dõi, và quyết định chọn bản có lý do gắn với thời điểm tiết lộ. Bàn giao timeline, bảng shot có điểm vào và độ dài, MP4 thử và nhận xét tại khung liên quan.

## Vận hành KAE

Chạy `kae capabilities --json` từ gốc workspace, đối chiếu schema của bản cài và dùng `kae project info PROJECT --json` để ghi nhận ID và revision. Soạn JSON nháp riêng, gọi CLI để thao tác dự án và kiểm tra bằng `kae project validate PROJECT --json` trước bàn giao. Duyệt bằng ảnh hoặc đoạn thử ngắn trong workspace thử nghiệm. Nếu thiếu lệnh, giữ bản nháp và ghi rõ bước bị chặn. Giữ AI và ML ngoài sản phẩm và pipeline KAE. Xem hợp đồng CLI `docs/interfaces/tool-contract.md` và quy trình sản xuất `docs/production/production-workflow.md`.

## Cinema

So sánh bản sửa theo đầu câu của mỗi bản lồng tiếng. Khi dựng qua vai, kiểm tra cắt tai, hướng đồng tử và vị trí đạo cụ hai bên điểm cắt. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Đặt cảnh cận theo mốc câu từng bản thoại. Thay đúng số khung ở giữa cảnh để giữ nhạc và phụ đề thẳng hàng. Không kéo dài bản ghép bằng cách cộng thêm thời lượng của cảnh cận. Xem docs/engine/harvest.md.
