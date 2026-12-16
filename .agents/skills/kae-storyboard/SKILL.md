---
name: kae-storyboard
description: "Lập storyboard, danh sách shot và nhịp animatic từ kịch bản đã duyệt cho KAE. Dùng để kiểm tra thông tin hình ảnh, điểm cắt và thứ tự kể chuyện."
---

# Storyboard KAE

Trong workspace KAE, dùng `kae capabilities --json` để xác nhận lệnh của bản cài. Thay các ID và số frame minh họa bằng dữ liệu thực tế. Dùng CLI cho mọi thao tác dự án và chỉ render preview ngắn theo quy trình sản xuất. Giữ AI và ML ngoài sản phẩm và pipeline KAE.

## Từ nhịp kịch bản đến panel

- Xác định điều khán giả biết ở đầu và cuối cảnh. Đánh dấu nhịp làm thay đổi hiểu biết, lựa chọn hoặc quan hệ của nhân vật.
- Gán mã shot ổn định. Với mỗi panel cần thiết, ghi mã shot, hành động nhìn thấy, đối tượng khán giả cần nhìn, cỡ cảnh, chiều di chuyển, điểm cắt dự kiến và thời lượng theo fps đã chọn. Dùng nhiều panel trong cùng shot khi bố cục hoặc hành động thay đổi đáng kể.
- Dựng thử thứ tự panel với thời lượng tạm. Duyệt bản im tiếng để kiểm tra hành động, rồi nghe với thoại hoặc âm thanh sẵn có để chỉnh khoảng nghỉ. Ghi panel nào chỉ để thử và liên kết shot đã duyệt với clip nguồn nếu có.

## Kiểm chứng trong KAE

Dùng `kae project info demo --json` kiểm tra dự án và revision. Khi đã có clip, dùng `kae project preview demo --clip hosted_greeting --frame 19 --json` với cấu hình preview qua stdin để lấy ảnh mốc. Khi đã có timeline hợp lệ, dùng `kae project inspect-timeline demo --json` với JSON timeline qua stdin để đối chiếu shot và cảnh tham chiếu. Bảng panel là tài liệu bàn giao.

## Bài tập và duyệt

Vẽ 4–6 panel cho cảnh một người tìm thấy thư rồi đổi ý. Thử hai vị trí cắt sang lá thư. Đạt khi người duyệt im tiếng chỉ ra được vật được tìm thấy, khoảnh khắc đổi ý và vị trí tương đối của thư với nhân vật. Bảng cuối ghi clip hoặc trạng thái chờ dựng cho từng shot.

[Pixar in a Box — Visual Language và Storyboarding](https://en.khanacademy.org/computing/pixar/storytelling/visual-language)
