---
name: kae-acting
description: "Thiết kế diễn xuất nhân vật KAE theo mục tiêu, hàm ý, phản ứng, ánh mắt và biểu cảm. Dùng cho cảnh câm và cảnh có lời thoại."
---

# Diễn xuất KAE

Trong workspace KAE, dùng `kae capabilities --json` để xác nhận lệnh của bản cài. Thay các ID và số frame minh họa bằng dữ liệu thực tế. Dùng CLI cho mọi thao tác dự án và chỉ render preview ngắn theo quy trình sản xuất. Giữ AI và ML ngoài sản phẩm và pipeline KAE.

## Dựng nhịp diễn

- Ghi nhân vật muốn người kia làm gì, điều họ che giấu và tín hiệu làm họ đổi ý. Chọn một thay đổi chính ở mỗi nhịp như dời ánh mắt, nén vai hoặc giữ im trước lời nói.
- Thử hai cách diễn cùng câu thoại. Quan sát khoảng ngừng và điểm chuyển chú ý trong bản diễn tham khảo. Chọn pose rõ ở cỡ cảnh đã duyệt rồi thêm thay đổi nhỏ trong pose. Giữ phản ứng nghe của nhân vật khi đối phương nói.
- Dùng khẩu hình để theo lời đã có. Đặt các thay đổi của mắt, lông mày và thân theo ý định của nhân vật. Nếu rig thiếu điều khiển mắt, thử chuyển hướng đầu hoặc đổi dáng thân và ghi rõ lựa chọn.

## Kiểm chứng trong KAE

Đọc `kae schema show performance --json` và `kae schema show expression --json` để biết điều khiển thực tế. Lấy mẫu các frame đổi nhịp bằng `kae project sample demo --clip hosted_greeting --frame 19 --json`. Với timeline đã có cue thoại, truyền timeline qua stdin cho `kae project inspect-timeline demo --json` và rà mẫu mouths theo nhân vật. Duyệt hình ngắn ở tốc độ thật, một lượt im tiếng và một lượt theo thoại nếu có.

## Bài tập và duyệt

Dùng câu “Tôi ổn” cho hai ý định, trấn an thật và che giấu lo lắng. Đạt khi người xem đoán được hai ý định từ hành vi, chỉ ra tín hiệu đổi nhịp và nhận ra nhân vật đang hướng sự chú ý tới ai hoặc vật gì. Ghi lại frame và lý do của lựa chọn diễn.

[Dana Boadway-Masson — Advanced Acting Performance Tips](https://www.animationmentor.com/blog/10-advanced-acting-performance-tips-for-animators/)

## Diễn hoạt nhân vật ghép khối

Đọc preset hỗ trợ bằng CLI. Thử cho người nghe nghiêng đầu bằng kae-listen ở khung 1–37, chớp mắt kae-blink ở 33–39 rồi đáp lại bằng kae-happy ở 38–74. Chọn kae-think, kae-surprised hoặc kae-sad theo thay đổi ý định. Đổi nhịp cho từng vai. Xem thử tắt tiếng, rồi nghe lại có thoại và kiểm tra độ mở miệng khi biểu cảm nhân với khẩu hình. Giữ nhịp im lặng nếu nhân vật đang suy nghĩ.

## Điều khiển nhân vật trong Story

Nếu schema Story có controls.looks, dùng tên vai đối diện hoặc điểm XYZ trong cảnh làm target. Đặt start trước phản ứng, end sau nhịp giữ mắt và ease vừa đủ để vào và ra. Cho vai nghe nhìn người nói, sau đó chuyển sang đạo cụ ở nhịp đổi ý. Dùng nhóm eye cho mắt và đốm sáng, head cho các chi tiết theo đầu. Hướng mặc định là −Y. Khi mục tiêu ra sau lưng, dàn lại góc thân. Không dùng chuyển động đầu thay cho mọi phản ứng.

## Phối hợp chuyển động và tương tác

Khai báo expressions với start, end và ease theo nhịp ý định. Dùng gaze_x, gaze_z cho đồng tử, brow và frown cho mày, smile cho má và miệng, open_jaw cho hàm. Kiểm tra khi kết hợp với looks và khẩu hình. Để nhận vật, nhìn vào điểm tiếp xúc trước, giữ tay ổn định, sau đó hướng mắt về người trao. Duyệt examples/exchange.json.

## Dựng thử Studio

Đặt mood và pause theo ý định từng lượt nói. Xem phản ứng của người nghe cả khi tắt tiếng. Kiểm tra chớp mắt, hướng đầu và thời điểm bàn tay rời đạo cụ. Xem docs/engine/studio.md.

## Duyệt cảnh nhiều vai

Trong Plan bật studio, gán say.listener cho người nghe chính ở cảnh đông vai. Duyệt hướng mắt khi đảo lượt và kiểm tra vai đứng ngoài cuộc. Xem docs/engine/acting-studio.md.

## Cinema

Với coverage, kiểm tra tay nào đang giữ đạo cụ trước khi thêm gesture. Duyệt cả nhịp thở và chuyển động tai khi nhân vật nghe. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Duyệt khung thả và nhận đồ vật trước khi thêm cử chỉ. Dùng approach khi cần chỉ định nhịp trao cụ thể. Kiểm tra đầu ngón tay và hướng đạo cụ bằng mắt. Xem docs/engine/harvest.md.
