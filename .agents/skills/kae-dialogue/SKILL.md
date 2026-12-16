---
name: kae-dialogue
description: Viết và đạo diễn đối thoại tự nhiên trong KAE khi nhân vật đọc đều, thiếu tương tác, nói như đọc kịch bản hoặc cần chỉnh nhịp hỏi đáp, ánh mắt và phản ứng người nghe. Dùng cho cảnh nhiều vai hoặc đối đáp với âm thanh ngoài hình.
---

# KAE · Đạo diễn đối thoại

Mục tiêu là để người xem hiểu vì sao nhân vật nói ngay lúc ấy và người nghe thay đổi ra sao. Dùng cho cảnh đối thoại. Giữ nhịp dẫn chuyện hoặc độc thoại khi đó là chủ ý của tác giả.

## Chẩn đoán trước khi sửa

Nghe riêng đường tiếng, xem hình tắt tiếng rồi xem cả hai. Ghi ví dụ cụ thể có mốc thời gian. Tách vấn đề câu chữ, giọng, khoảng chờ, hướng nhìn và dựng hình. Khi không thể nghe trực tiếp, nói rõ điều đó, chỉ kết luận những gì có bằng chứng. Với cảnh cần giữ nguyên lời, chỉ điều chỉnh diễn xuất, nhịp và hình. Nếu được viết lại, giữ mục đích, sự kiện và quan hệ giữa các vai, đánh dấu chi tiết mới trong bản thử.

## Đạo diễn theo lượt

Lập bảng ngoài KAE. Mỗi hàng gồm ID lượt, người nói và người nghe, tín hiệu vừa nhận, ý định, câu nói, từ nhấn, nhịp nghỉ, phản ứng nhìn thấy và dấu hiệu chuyển lượt. Bỏ các trường thừa khi đơn giản. Xem [ví dụ Píp](references/pip.md).

- Đọc nối hai câu. Câu sau nên trả lời, phản bác, hỏi lại, trấn an hoặc phản ứng với chi tiết vừa xuất hiện. Nếu đổi thứ tự mà ý vẫn không thay đổi, xem lại liên kết. Ưu tiên lời nói cụ thể và đại từ phù hợp quan hệ. Dùng ngập ngừng, câu bỏ lửng, lặp từ hoặc nói chen có dụng ý. Không tự thêm tật nói cho mọi vai.
- Dành khoảng ngắn cho câu đáp chắc chắn. Cho người nghe thời gian nhớ lại, nhận ra hoặc lắng nghe. Để âm thanh ngoài hình xuất hiện đủ sớm để giải thích phản ứng. Đừng lấp mọi khoảng im lặng bằng nhạc. Nếu có nói chồng, giữ từ quan trọng nghe rõ và kiểm tra từng đường thoại riêng.
- Giao cho `$kae-voice` ý định và người nhận lời, đoạn cần hạ giọng, trọng âm, cao độ, hơi thở và nhịp. Giữ danh tính giọng. Khi nguồn giọng không nhận chỉ dẫn diễn xuất, thử các bản thu khác, tốc độ, dấu câu và cường độ trong phạm vi phù hợp. Phân biệt thao tác đã thực hiện với chỉ dẫn mới ghi ra giấy. Tạo WAV ngoài KAE theo quyền đã có, giữ mô hình và dịch vụ AI ngoài sản phẩm và pipeline.
- Giao cho `$kae-scene` hướng nhìn qua các góc máy. Cho người nghe nhìn theo, ngưng một cử động, đổi tư thế hoặc nhướng mày ngay khi nhận tín hiệu, có thể trước khi người nói dứt câu. Mắt dẫn hướng, đầu và thân theo sau khi hợp lý. Giữ bàn chân, điểm tựa và khoảng cách an toàn. Để một vai dẫn sự chú ý, tránh cả nhóm vẫy tay hay chớp mắt cùng nhịp. Khi cắt sang người nghe, có thể giữ tiếng người nói ở ngoài hình.
- Đo WAV sau khi chọn bản đọc. Đồng bộ lại ánh mắt, cử chỉ, khẩu hình và phụ đề cho từng ngôn ngữ. Giữ thời gian lời thoại trong shot theo khung bắt đầu từ 1, tính cả hai đầu. Mốc âm vị tính bằng ms từ đầu câu. Ưu tiên sửa bản nháp và stage lại qua CLI. Nếu cắt bản xem thử sau render, cắt hình và tiếng ở cùng biên khung, cập nhật SRT và ghi rõ bản nào đã qua hậu kỳ.

## Kiểm tra nhịp

Khi có SRT và WAV cùng gốc thời gian, dùng công cụ chỉ đọc kèm skill. Ưu tiên WAV chỉ chứa lời thoại.

```bash
skill="${CODEX_HOME:-$HOME/.codex}/skills/kae-dialogue"
python3 "$skill/scripts/timing.py" scene.srt dialogue.wav --db -40
```

Đầu vào là SRT UTF-8 theo thời gian tăng dần và WAV PCM16. Kết quả JSON dùng mili giây. gap_ms đo khoảng giữa hai phụ đề liên tiếp, số âm chỉ phần chồng nhau. audible_gap_ms ước tính từ cửa sổ RMS 10 ms trong mỗi phụ đề, theo ngưỡng dBFS. Giá trị null có thể do chưa có câu trước hoặc không thấy âm trên ngưỡng. Công cụ không nhận diện người nói. Nhạc, tiếng động, giọng rất nhỏ, thoại chồng hoặc phụ đề sai mốc có thể làm sai phép đo. Không dùng độ biến thiên khoảng nghỉ làm tiêu chuẩn đạt.

## Duyệt và bàn giao

Giữ bản gốc, tạo bản thử ngắn nếu được giao. So A/B cùng ngôn ngữ và mức nghe tương đương. Khi cần xác định nguyên nhân hãy thay từng yếu tố, khi thay cả lời lẫn hình thì ghi nhận đây là so sánh tổng thể. Kiểm tra câu cuối không mất âm, phản ứng có nguyên nhân và khán giả biết ai đang nói với ai. Giao bản thoại, bảng mốc và phần cần nghe lại cho `$kae-review`. Bảng đạo diễn chỉ là tài liệu ngoài schema. Dùng CLI cho mọi thao tác quản lý dự án.

## Phá nhịp đọc tuần tự

Thử bài tập [Paul Schrader tại BAFTA](https://www.bafta.org/media-centre/press-releases/bafta-screenwriters-lecture-series-paul-schrader/). Đọc từ câu cuối lên đầu, để câu đáp xuất hiện trước câu hỏi. Đánh dấu nơi người nghe chỉ lặp thông tin hoặc trả lời quá dễ đoán. Trở về thứ tự thật và thử thay một lượt bằng ánh mắt, ngập ngừng hoặc hành động làm thay đổi lời kế tiếp.

Ví dụ khi Píp vừa nhận ra tiếng mẹ, thử cho Thỏ dừng giữa câu vì thấy Píp vểnh tai. Chừa chỗ nghe tiếng chim rồi mới để Píp reo. Kiểm tra tín hiệu này có trong truyện. So hai bản cùng giọng và cùng âm lượng, chỉ đổi một yếu tố. Hỏi người nghe ai vừa phát hiện điều gì, vì sao câu sau bật ra. Giữ câu đơn giản nếu trẻ cần nó để theo kịp.

## Dựng thử Studio

Thử các mood neutral, joy, gentle, concern và curious cho từng lượt say. Dùng pause để dành thời gian cho phản ứng. Nghe liền hai lượt và bỏ khoảng nghỉ thừa nếu đối đáp giống đọc từng dòng. Xem docs/engine/studio.md.
