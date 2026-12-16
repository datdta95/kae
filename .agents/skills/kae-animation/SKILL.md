---
name: kae-animation
description: "Dựng và chẩn đoán chuyển động thân thể, đạo cụ và rig theo pose, timing, spacing, quỹ đạo và tiếp xúc trong KAE."
---

# Chuyển động KAE

Trong workspace KAE, dùng `kae capabilities --json` để xác nhận lệnh của bản cài. Thay các ID và số frame minh họa bằng dữ liệu thực tế. Dùng CLI cho mọi thao tác dự án và chỉ render preview ngắn theo quy trình sản xuất. Giữ AI và ML ngoài sản phẩm và pipeline KAE.

## Dựng chuyển động

- Bắt đầu bằng pose nhận lực, pose hành động chính và pose dừng. Xác định điểm tựa và phần cơ thể dẫn chuyển động. Đặt breakdown ở chỗ đổi hướng hoặc đổi điểm tựa.
- Tách timing là số frame giữa hai mốc và spacing là quãng đường đi qua giữa các frame. Chỉnh khoảng cách mẫu theo tăng tốc hoặc giảm tốc mong muốn. Rà đường đi của tay, đầu hoặc đạo cụ để tìm góc gãy và chuyển hướng đột ngột.
- Kiểm tra chân trụ và tay cầm trong suốt khoảng tiếp xúc. Khi có trượt, so sánh cả dịch chuyển gốc và pose xương. Chỉ thêm chuyển động nối tiếp của các phần phụ sau khi lực và hướng đã rõ.

## Kiểm chứng trong KAE

Dùng `kae schema show animation --json` để kiểm tra dữ liệu clip và `kae project sample demo --clip hosted_greeting --frame 19 --json` tại các frame trước, trong và sau tiếp xúc. So sánh transforms và poses phù hợp với đối tượng. Duyệt ảnh mốc hoặc một clip thử ngắn bằng `kae project preview demo --clip hosted_greeting --json` với cấu hình preview qua stdin.

## Bài tập và duyệt

Dựng hai bản nâng một hộp với cùng pose đầu và cuối, thay timing và spacing để gợi hai mức trọng lượng. Đạt khi người duyệt phân biệt được trọng lượng, chân trụ giữ vị trí trong khoảng tiếp xúc và bàn tay theo hộp sau khi nắm.

[Animation Mentor — The 12 Principles of Animation](https://www.animationmentor.com/blog/category/animation/12-principles-of-animation/)

## Công cụ dựng KAE tùy chọn

Nếu có `character rig`, dùng `kae character rig bird --json` để lấy armature mẫu Rigify. Mẫu gồm bird, cat, horse, shark, wolf. Kiểm tra tỷ lệ, vị trí khớp và trọng số sau khi gắn da riêng. Tệp .blend mẫu và GLB tĩnh chưa tạo thành nhân vật có xương. Để kiểm chứng action nhập sẵn, tra `library info model`, đối chiếu tên và dùng `project animate` theo docs/engine/skeletal.md.

## Diễn hoạt nhân vật ghép khối

Tra `character presets NAME --asset KIT` trước khi thêm vào plays. Ở 24 fps dùng end = start + repeat × (frames − 1) để giữ tốc độ gốc. kae-walk và kae-run bước tại chỗ, cần thêm đường đi và kiểm tra trượt chân. Xen kẽ kae-idle, kae-hop, kae-flap, kae-swish theo cấu tạo. Action riêng trùng tên sẽ được ưu tiên trong Story. Kiểm tra lại ở điểm nối khi lặp và sau khi đổi cỡ nhân vật.

## Điều khiển nhân vật trong Story

Xem `kae schema show story --json` trước khi dùng controls. Dùng limbs cho hai đoạn có trục dài Z, đặt pole về phía gập gối, goals theo tọa độ cảnh và đáy chân. Hai mốc cùng đích giữ chân, mốc nâng cao tạo pha bước. Với khối đơn dùng plants để chốt nhóm vào frame tiếp đất. Đặt ground và ease phù hợp. Khi chân rời đất vì vượt tầm, hạ hông hoặc rút bước. Không áp plants và limbs lên cùng phần. Tham khảo examples/contact.json và docs/engine/contact.md.

## Phối hợp chuyển động và tương tác

Với sân khấu tĩnh có một khối hộp, dùng floor trỏ tới tên vai sàn. Với địa hình không đều, khai báo terrain thay cho floor. Đặt ground_anchor vào phần hông để cả thân theo độ cao, goals Z là độ nhấc đế. Dùng mix.layer cho các động tác thay thế nhau, mask để giới hạn nhóm và fade_in/fade_out cho đoạn chuyển. Kiểm tra chân giữ, gối, tay đối pha và đuôi trong examples/climb.json. Xem docs/engine/acting-layers.md.

## Lập kế hoạch hành động và kiểm tra cảnh

Khi dùng walk_to, chừa khoảng stop tính từ tâm và radius theo bề rộng của vai đang cầm đồ. Đọc path từ events.json, duyệt góc rẽ, độ dài bước, hướng thân và trượt chân. Với drop, kiểm tra cao độ sàn và hệ số restitution. Vật rơi thẳng, không tự va chạm mọi đồ trong cảnh. Xem docs/engine/planner.md.

## Dựng thử Studio

Thử walk_to.gait bằng walk hoặc run với studio bật. Duyệt khung đặt chân, lúc đổi hướng và lúc nghiêng thân. Kiểm tra tầm với của tay trước khi chỉnh gestures. Chỉ dùng physics cho cầu và sàn phẳng. Xem docs/engine/studio.md.

## Cinema

Dùng nhóm breeze cho lá và cỏ, cloud cho mây, ripple cho gợn sáng và flutter cho vạt khăn. Đối chiếu cùng một khung giữa cửa sổ cắt và toàn cảnh. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Cinema giữ IK tay giữa các cue trên rig armChain. Khi hai grip liền nhau, kiểm tra cả vị trí trước và sau chuyển. Dùng nhóm rain và hover cho chuyển động phụ theo thời gian khung. Xem docs/engine/harvest.md.
