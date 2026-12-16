---
name: kae-lighting
description: "Dùng khi cần đặt và duyệt ánh sáng theo mục tiêu cảm xúc, độ rõ hình khối và sự liên tục giữa các shot."
---

# Ánh sáng cho KAE

## Thiết kế và kiểm tra

1. Chọn động cơ chiếu sáng phù hợp bối cảnh, điểm nhìn chính và chi tiết bắt buộc đọc được. Thử hướng sáng chính để tạo hình, độ đầy vùng tối để giữ diễn xuất và tương phản viền khi nhân vật hòa nền. Quan sát bóng tiếp xúc và thay đổi giữa đầu, giữa và cuối chuyển động. [Danielle Feinberg và Erik Smitt về chiếu sáng nhân vật](https://www.khanacademy.org/computing/pixar/art-of-lighting/introduction-to-virtual-lighting/v/characterlighting)
2. Tách hai đường thử. Với ảnh Cycles, đọc `kae schema show preview --json`, soạn cấu hình `lights` và chạy `kae project preview PROJECT --clip CLIP --frame N --json < preview.json`. Với MP4 Workbench, đọc `kae schema show scene --schema-version 2 --json`; đối chiếu `studio.light`, `shadow_direction`, `shadow` và `cavity`, rồi duyệt một timeline ngắn bằng `kae project timeline PROJECT --json < timeline.json`. Kết luận dựa vào đúng đường dựng dùng cho bản duyệt. Thông số KAE `docs/engine/quality.md`
3. So sánh tại cùng góc máy, khung, vật liệu và cấu hình dựng. Khi nối shot cùng bối cảnh, kiểm tra hướng bóng, độ sáng mặt và màu nền ở hai mép cắt. Ghi riêng thay đổi sáng có chủ đích do hành động hoặc chuyển cảnh.

## Bài tập và tiêu chí duyệt

Dựng hai phương án cho cú đưa tay lấy đồ trên bàn. Giữ nguyên mọi thứ trừ hướng chiếu hoặc lượng bóng, chọn một thông số để thử. Đạt khi thấy mắt, bàn tay và bóng tiếp xúc ở cả ba khung kiểm tra, hướng sáng không nhảy vô cớ ở chỗ cắt, và người duyệt mô tả được điểm nhìn ưu tiên. Bàn giao ảnh A/B, thông số, đường dựng và các khung đã xem.

## Vận hành KAE

Chạy `kae capabilities --json` từ gốc workspace, đối chiếu schema của bản cài và dùng `kae project info PROJECT --json` để ghi nhận ID và revision. Soạn JSON nháp riêng, gọi CLI để thao tác dự án và kiểm tra bằng `kae project validate PROJECT --json` trước bàn giao. Duyệt bằng ảnh hoặc đoạn thử ngắn trong workspace thử nghiệm. Nếu thiếu lệnh, giữ bản nháp và ghi rõ bước bị chặn. Giữ AI và ML ngoài sản phẩm và pipeline KAE. Xem hợp đồng CLI `docs/interfaces/tool-contract.md` và quy trình sản xuất `docs/production/production-workflow.md`.

## Công cụ dựng KAE tùy chọn

OpenGL preview dùng đèn cố định và màu vật liệu. Dùng để kiểm tra bố cục, cử chỉ và thời gian. Chỉ duyệt PBR hoặc đèn Cycles trên đường dựng tương ứng của Blender.

## Phối hợp chuyển động và tương tác

Xem trước OpenGL sử dụng màu, roughness và metallic của vật liệu. Đặt hai mẫu cùng màu cạnh nhau để kiểm tra độ bóng khi đổi góc camera. Ánh sáng xem trước là xấp xỉ cố định. Duyệt riêng cấu hình ánh sáng Blender cho bản cần bàn giao.

## Dựng thử Studio

Bật studio để thử GGX và bóng tiếp xúc. So sánh cùng góc máy trên áo vải và kim loại. Duyệt viền tai, vùng mắt và bóng trên mặt phẳng Z bằng 0. Xem docs/engine/studio.md.

## Duyệt cảnh nhiều vai

Khi duyệt Studio, kiểm tra răng cưa và độ sáng ở viền tai, mắt và khớp gối trên bản xuất. OpenGL dùng MSAA 4× trên thiết bị hỗ trợ. Xem docs/engine/picnic.md.

## Cinema

Duyệt bóng từ nguồn sáng chính trong vùng quanh điểm ngắm. Kiểm tra viền tai ở lớp nền mờ và rung bóng khi bám nhân vật. So sánh Cinema với Studio bằng cùng một Story. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Với Take có cinema, dùng daylight theo thời điểm của cảnh. Phối màu background riêng, kiểm tra da mặt, đường viền và độ rõ mắt ở night và overcast. Xem docs/engine/harvest.md.
