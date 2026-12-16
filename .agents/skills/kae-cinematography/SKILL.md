---
name: kae-cinematography
description: "Thiết kế bố cục, vị trí, ống kính và chuyển động camera cho shot KAE. Dùng khi cần camera plan hoặc đánh giá khung hình preview."
---

# Quay phim KAE

Trong workspace KAE, dùng `kae capabilities --json` để xác nhận lệnh của bản cài. Thay các ID và số frame minh họa bằng dữ liệu thực tế. Dùng CLI cho mọi thao tác dự án và chỉ render preview ngắn theo quy trình sản xuất. Giữ AI và ML ngoài sản phẩm và pipeline KAE.

## Thiết kế theo điểm nhìn

- Chốt khán giả cần nhìn gì ở đầu và cuối shot. Dùng cỡ cảnh để cân bằng thông tin không gian với thông tin biểu cảm. Ghi khoảng trống theo hướng nhìn và kiểm tra độ tách chủ thể khỏi nền.
- Chọn vị trí camera theo quan hệ tiền cảnh và hậu cảnh, sau đó chọn tiêu cự theo khung cần thấy. Khi so sánh hai tiêu cự cùng cỡ chủ thể, điều chỉnh khoảng cách camera và kiểm tra lại tỷ lệ hậu cảnh.
- Với camera động, ghi lý do chuyển động, mốc bắt đầu, mốc kết thúc và khung có nguy cơ che chủ thể. Kiểm tra trục hành động nếu shot nối với góc đối diện.

## Kiểm chứng trong KAE

Dùng `kae schema show preview --json`, rồi đối chiếu `camera_keys` với hợp đồng direction trong repo. Camera keys tính theo frame clip gốc. Truyền cấu hình qua stdin cho `kae project preview demo --clip hosted_greeting --frame 19 --json`. Chọn thêm frame đầu, giữa và cuối chuyển động để rà khung, sau đó mới duyệt preview ngắn ở tốc độ thật nếu cần.

## Bài tập và duyệt

Giữ gần bằng nhau kích thước nhân vật trong hai khung, đổi tiêu cự và vị trí camera để so sánh hậu cảnh. Đạt khi người duyệt đọc đúng điểm nhìn, nhận ra quan hệ không gian cần kể và khung trung gian giữ được hành động quan trọng. Bàn giao thông số và ảnh mốc kèm revision.

[Pixar in a Box — Scene Composition](https://en.khanacademy.org/computing/pixar/virtual-cameras/virtual-cameras-1/a/scene-composition)

## Lập kế hoạch hành động và kiểm tra cảnh

Chọn camera follow để theo vai chính trong Plan, wide khi cần xem bố trí. Kiểm tra cỡ cảnh, đường nhìn và vai phụ ở mép hình. Khi cần chuyển cảnh cụ thể, chỉnh camera_keys trong bản sao Story với ID mới. Giữ tệp Plan nguồn.

## Dựng thử Studio

Thử camera bằng director trong Plan. Duyệt đường nhìn và hướng chuyển động hai phía của từng điểm cắt. Khi máy tiến gần, kiểm tra đỉnh đầu và tay đang trao vật. Xem docs/engine/studio.md.

## Cinema

Bắt đầu bằng camera coverage, duyệt từng điểm cắt ở tốc độ thật. Với góc qua vai, điều chỉnh riêng theo hướng nhìn và khoảng cách hai vai. Xem cách đặt máy ở angle trong examples/picnic.py. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Nếu khung hội thoại che khuất thao tác, dựng insert có chủ thể, điểm ngắm và đường máy riêng. Duyệt điểm nối theo vị trí, hướng và tỷ lệ của đạo cụ. Xem docs/engine/harvest.md.
