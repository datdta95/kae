---
name: kae-sound-design
description: "Dùng khi cần lập cue thoại, Foley, âm nền, hiệu ứng và nhạc cho preview KAE."
---

# Thiết kế âm thanh cho KAE

## Tạo cue và duyệt phối

1. Dò hình để lập bảng cue gồm lớp âm, mốc phát, điểm kết, nguồn và quyền sử dụng. Xác định tiếng cần nghe rõ để hiểu hành động. Dựng lời thoại trước, thêm Foley tại tiếp xúc nhìn thấy, nền liên tục và nhạc theo chức năng cảm xúc. Nghe từng lớp rồi nghe cùng hình. [Walt Disney Animation Studios về Foley và phối](https://disneyanimation.com/process/post-production/) · [Korey Periera về Foley và room tone](https://blog.frame.io/2019/05/20/7-presentations-editors-should-watch/)
2. Chuẩn bị WAV PCM, giữ bản thoại sạch riêng. Đọc `kae schema show audio-intake --json`, nhập nháp qua `kae audio intake --json < intake.json`. Lấy cue trả về, lưu SHA-256, bỏ mốc âm vị của bản cũ khi thay bản thu. Có thể nghe cấu hình thư viện bằng `kae audio preview voice --asset ID --json < intake.json` hoặc `kae audio preview sound --asset ID --json < intake.json`. Hướng dẫn voice `docs/engine/voice.md`
3. Đặt cue theo khung toàn timeline 24 fps, bắt đầu từ 1. Dùng `kae project inspect-timeline PROJECT --json < timeline.json` để kiểm tra tham chiếu, khoảng thoại và mẫu miệng, rồi xuất đoạn ngắn bằng `kae project timeline PROJECT --json < timeline.json`. Chỉ lặp cue nền hoặc hiệu ứng phù hợp. Khi thoại bị che, hạ lớp cạnh tranh rồi nghe lại với âm lượng phát nhỏ. Hợp đồng timeline `docs/engine/timeline.md`

## Bài tập và tiêu chí duyệt

Trên đoạn hai shot ngắn, phối một câu thoại, Foley lúc chạm bàn và âm nền qua điểm cắt. Đạt khi nghe rõ từng từ ở âm lượng nhỏ, tiếng chạm trùng khung tiếp xúc đã ghi, nền không đứt đột ngột và khẩu hình bắt đầu, kết thúc hợp lý với bản thu. Bàn giao bảng cue, WAV kèm nguồn và mã băm, timeline và MP4 thử.

## Vận hành KAE

Chạy `kae capabilities --json` từ gốc workspace, đối chiếu schema của bản cài và dùng `kae project info PROJECT --json` để ghi nhận ID và revision. Soạn JSON nháp riêng, gọi CLI để thao tác dự án và kiểm tra bằng `kae project validate PROJECT --json` trước bàn giao. Duyệt bằng ảnh hoặc đoạn thử ngắn trong workspace thử nghiệm. Nếu thiếu lệnh, giữ bản nháp và ghi rõ bước bị chặn. Giữ AI và ML ngoài sản phẩm và pipeline KAE. Xem hợp đồng CLI `docs/interfaces/tool-contract.md` và quy trình sản xuất `docs/production/production-workflow.md`.

## Dựng thử Studio

Giữ seed cố định khi so sánh score. Chỉnh music, steps và ambience riêng trong khoảng 0 đến 1. Nghe tiếng bước lúc đổi tốc độ và mức nhạc dưới câu nói nhỏ nhất. Xem docs/engine/studio.md.

## Cinema

Dùng score.birds và score.foley ở mức thấp rồi nghe cùng thoại. Kiểm tra âm chạm ở giữa hành động so với thời điểm tiếp xúc. Khi dùng bộ giới hạn âm lượng, bù trễ và đối chiếu số mẫu. Xem docs/engine/cinema.md.
