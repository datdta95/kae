---
name: kae-art-direction
description: "Dùng khi cần định hình ngôn ngữ thị giác, bảng màu theo nhịp truyện và quy tắc chọn tài sản cho phim KAE."
---

# Chỉ đạo mỹ thuật cho KAE

## Từ nhịp truyện đến quy tắc thị giác

1. Chọn từng nhịp cần đổi cảm xúc và ghi rõ đối tượng khán giả cần nhìn thấy trước. Vẽ thumbnail có bố cục, khối sáng tối và một vùng nhấn. Dùng chuỗi ô màu để mô tả chuyển biến giữa các cảnh, chẳng hạn tăng chênh lệch sáng tối khi nhân vật phát hiện đạo cụ. [Production Designers Collective về color script](https://www.productiondesignerscollective.org/how-do-you-define-production-design-for-animation/)
2. Lập bảng tài sản theo cảnh với hình khối, tỷ lệ tương đối, vật liệu và màu cần giữ cho nhân vật, đạo cụ và nền. Kèm nguồn, quyền sử dụng, ID thư viện khi có. Chọn những khác biệt thị giác giúp kể chuyện và áp dụng nhất quán qua các góc máy. [Walt Disney Animation Studios về visual development](https://disneyanimation.com/process/visual-development/)
3. Đối chiếu tài sản có sẵn bằng `kae library list scene --json` và `kae library info scene --asset ID --json`. Dùng `kae schema show scene --schema-version 2 --json` để soạn cảnh tương ứng. Với clip thử đã đăng ký, kiểm tra vài khung chính bằng `kae project preview PROJECT --clip CLIP --frame N --json < preview.json`. Ghi các ý đồ vượt khả năng biểu đạt của schema vào bảng bàn giao.

## Bài tập và tiêu chí duyệt

Soạn ba ô cho đoạn một nhân vật bước vào phòng, thấy vật lạ rồi quyết định nhặt lên. So sánh hai phương án điểm nhấn ở cùng góc máy, sau đó xem ảnh ở kích thước nhỏ và dưới dạng xám. Đạt khi người duyệt chỉ đúng vật cần nhìn ở nhịp phát hiện, nhận ra cùng nhân vật và đạo cụ qua ba ô, và mô tả được thay đổi cảm xúc dựa trên bố cục hoặc tương phản. Bàn giao color script, bảng tài sản và ảnh kèm revision.

## Vận hành KAE

Chạy `kae capabilities --json` từ gốc workspace, đối chiếu schema của bản cài và dùng `kae project info PROJECT --json` để ghi nhận ID và revision. Soạn JSON nháp riêng, gọi CLI để thao tác dự án và kiểm tra bằng `kae project validate PROJECT --json` trước bàn giao. Duyệt bằng ảnh hoặc đoạn thử ngắn trong workspace thử nghiệm. Nếu thiếu lệnh, giữ bản nháp và ghi rõ bước bị chặn. Giữ AI và ML ngoài sản phẩm và pipeline KAE. Xem hợp đồng CLI `docs/interfaces/tool-contract.md` và quy trình sản xuất `docs/production/production-workflow.md`.
