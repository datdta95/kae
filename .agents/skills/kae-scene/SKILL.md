---
name: kae-scene
description: Dùng cho KAE khi chuyển bảng shot thành cảnh, kit dùng lại, placement, động tác, máy quay, ánh sáng và khai báo diễn viên nói.
---

# KAE · Đạo diễn cảnh

Với đối thoại, dùng bảng lượt từ `$kae-dialogue` để căn ánh mắt, tư thế người nghe và thời điểm cắt máy vào tín hiệu thực trong WAV. Kiểm tra hướng nhìn qua điểm cắt.

Đọc docs/engine/story.md và `kae capabilities --json` của bản đang dùng. Làm việc trên JSON đầu vào tách khỏi dự án đã chốt. Dùng CLI cho mọi thao tác quản lý KAE.

- Khi cần đổi tạo hình hoặc phân biệt vai, lấy hồ sơ và kit từ `$kae-character-design`. Đối chiếu tỉ lệ khi đưa vào cảnh và bảo toàn ID nhóm bộ phận.
- Chọn story tự chứa hoặc kit dùng lại với script. Kiểm tra `kae schema show story --json`, `kae schema show kit --json` và `kae schema show script --json` theo loại đang soạn. Bản mẫu tối giản có ở examples/kinetic.json khi có repo.
- Định nghĩa vật liệu và các bộ phận của asset. Đặt mã nhóm cho bộ phận cần diễn. Mỗi placement tham chiếu asset với vị trí, tỷ lệ và plays riêng. Kiểm tra gốc xoay, hướng nhìn, khoảng cách và tiếp đất ở đầu, giữa, cuối mỗi chuyển động. Đặt hai khóa đầu cuối giống nhau cho động tác lặp. Mốc at của action từ 0 đến 1, dịch chuyển và quay cộng vào tư thế gốc, scale nhân theo trục. Giá trị ngoài lượt diễn giữ theo khóa biên.
- Giữ trục nhìn xuyên điểm cắt, chọn cỡ cảnh làm rõ tương tác. Ghi camera và ánh sáng trong trường được schema hỗ trợ. Xác định phần mouth và actor theo ID placement ở từng shot. Kiểm tra cử chỉ ăn khớp với mốc WAV cuối cùng. Khi nhân vật ngoài hình, giữ thoại ngoài hình.
- Trong thư mục làm việc mới, để WAV đúng đường dẫn tương đối, thay ID_KIT bằng ID thật. Với thư viện đã đăng ký, tìm lại đúng phiên bản thay vì thêm trùng. Kit thay đổi cần ID mới.

```bash
kae workspace init --json
kae library add kit --json < kit.json
kae schema validate script --json < script.json
kae story stage --asset ID_KIT --json < script.json
```

Với story tự chứa chỉ cần validate story rồi `kae story stage --json < story.json`. Kiểm tra từng mã thoát và ok, lưu data.workspace cùng danh sách segments. Xác nhận tổng số khung và shot. Stage tạo lịch, chưa có MP4. Bàn giao dữ liệu và mã shot cần thử cho `$kae-review`.

## Duyệt bố cục thô

Theo [Disney Layout](https://www.disneyanimation.com/process/layout/), đặt camera và tư thế lớn trước khi làm chi tiết. Dùng `$kae-cinematography` xác định điều khán giả phải thấy, `$kae-acting` chọn khoảnh khắc người nghe đổi ý, `$kae-animation` thử chuyển trọng tâm và `$kae-lighting` so độ nổi của chủ thể. Chạy `$kae-continuity` trên khung ra và vào của shot liền kề. Nếu ánh mắt bị che, thử dịch vị trí hoặc đổi góc trước khi thêm lời giải thích.

## Công cụ dựng KAE tùy chọn

Nếu có `story preview`, với kit đã nhập chạy `kae story preview --asset KIT --clip SHOT --width 640 --json < script.json`. Thay KIT và SHOT theo dữ liệu. Dùng `--frame` và `--limit` để cô lập mốc chuyển động. Với Story tự chứa, bỏ `--asset`. Lấy đường dẫn thực tế từ JSON. Không chuyển đường dựng cho shot có Cycles.

## Phối hợp chuyển động và tương tác

Dùng grips trên shot để chuyển một đạo cụ qua các tay. Mỗi đoạn ghi prop, actor, part, offset, start, end và approach. Kết thúc đoạn cũ trước lúc bắt đầu đoạn mới. Chốt điểm tiếp nhận trong khoảng approach rồi kiểm tra vị trí sau khi thả. Sàn floor là mặt phẳng kéo dài từ một hộp tĩnh. Giữ chuyển động trong biên nhìn thấy của sàn.

## Lập kế hoạch hành động và kiểm tra cảnh

Bố trí các hàng asset bằng environment và prefix không trùng. Đánh dấu obstacle chỉ cho vật cản tĩnh. Kiểm tra khoảng cách ngang khi pick_up và give. Mỗi vai giữ một vật. Muốn nhặt lại vật đã thả trong cùng lượt, dùng grips trong Story. Đọc docs/engine/planner.md.

## Cinema

Dùng lại kit và bảng vai cho từng ngôn ngữ. Dàn tiền cảnh, trung cảnh và hậu cảnh ở độ sâu khác nhau. Kiểm tra cả gợn nước và bóng cây trong các góc máy hẹp. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Dùng lại kit theo từng giai đoạn phát triển của đạo cụ. Gắn hover cho từng bộ phận chuyển động chung, rain cho các giọt mưa. Duyệt vật ở tiền cảnh khi cắt giữa hai cỡ hình. Xem docs/engine/harvest.md.
