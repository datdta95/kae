---
name: kae-voice
description: Chuẩn bị thoại KAE đa ngôn ngữ, quản lý giọng theo vai, diễn xuất, WAV, thời gian thoại, khẩu hình và phụ đề.
---

# KAE · Thoại và phân vai

Với nhiều vai, dùng `$kae-dialogue` để ghép thử các câu liền nhau, kiểm tra khoảng chờ bằng WAV và SRT rồi nghe lại. Bàn giao thời gian thực cho người dàn cảnh theo từng ngôn ngữ.

Đọc docs/engine/story.md và docs/engine/voice.md của bản đang dùng. Lập bảng riêng theo ID câu, mã shot, vai, lời gốc, bản dịch, sắc thái, ngắt nhịp, nguồn WAV và trạng thái duyệt. Giữ mã vai ổn định dù tên hiển thị được dịch. Chốt giọng theo vai và ngôn ngữ, ghi tốc độ và phiên bản nguồn để dùng lại. Với giọng thử, ghi rõ lựa chọn tạm thời.

Agent có thể chuẩn bị bản thu hoặc WAV từ công cụ ngoài được phép, độc lập với KAE. Giữ model, thư viện TTS, lời nhắc và quá trình sinh tiếng ngoài sản phẩm và pipeline KAE. Không gửi bản thảo ra dịch vụ bên ngoài nếu chưa được phép. Khi người dùng yêu cầu không AI cả ở đầu vào, dùng bản thu hoặc nguồn phi AI phù hợp. Không khẳng định giọng đã đạt cảm xúc chỉ dựa vào tham số hay RMS.

1. Nghe thử đoạn có nhiều vai và các câu chuyển cảm xúc. Kiểm tra tên riêng, thanh điệu, tiếng cuối, sự nhất quán của vai và khoảng thở. Chỉ dẫn đạo diễn là ghi chú trừ khi công cụ thật sự nhận và dùng được chúng.
2. Đo từng WAV. Kiểm tra PCM, tần số lấy mẫu, kênh, khoảng lặng, đỉnh và vỡ tiếng. Bố trí trong shot, dành khoảng nghỉ, thay nhịp hoặc thu lại nếu dài. Không cắt mất âm cuối. Giữ các lượt đồng thanh đúng chủ ý, khai báo một dòng cho mỗi diễn viên.
3. Với story 24 fps, số mẫu soundtrack mỗi kênh bằng floor(tổng khung × sample_rate / 24), tối đa 64 MiB theo hợp đồng hiện tại. Ví dụ mono PCM16 24 kHz cần 1.000 mẫu mỗi khung. Đặt WAV trong thư mục chạy lệnh stage. Tính theo biên tuyệt đối, kiểm tra cả khoảng im lặng đầu và cuối. Bản chỉ có thoại phải được ghi rõ khi chưa có nhạc hoặc hiệu ứng.
4. Mỗi dòng dialogue dùng speaker, text, start, end trong shot. Actor hiện hình tham chiếu placement với mouth. Phonemes dùng ms tương đối từ đầu câu. Ưu tiên mốc âm vị đã kiểm chứng. Nếu ước lượng bằng năng lượng, ghi là khẩu hình gần đúng. Khi đổi WAV, tính lại thời gian và mốc. Lời ngoài hình không cần actor.
5. Đối chiếu từng cue với WAV, phụ đề và số lượt gốc. Bàn giao WAV, bảng phân vai, chữ, mốc và các câu cần nghe lại. Dùng `kae schema validate script --json < script.json` và stage với đúng kit, hoặc validate story tự chứa. Không ghi trực tiếp vào dự án KAE.

## Thử vai theo cảnh

Áp dụng [hướng dẫn đạo diễn lồng tiếng hoạt hình Netflix](https://partnerhelp.netflixstudios.com/hc/en-us/articles/10258372720147-Dubbing-Creative-Guidelines-Animation-Anime). Chọn một câu có hai cách diễn, ví dụ trấn an bạn và giấu nỗi sợ của chính mình. Thu cả lời dẫn vào và phản ứng sau đó. Nghe khi che tên vai rồi xem cùng hình, ghi người nghe nhận ra ai và cảm xúc chuyển ở từ nào. Giữ hơi thở có dụng ý. Với Việt và Anh, khớp điểm đổi ý, đóng môi và nhịp nhìn. Nếu câu quá dài, viết lại theo ý trước khi thử thay tốc độ. Lưu lựa chọn riêng từng ngôn ngữ.

## Lập kế hoạch hành động và kiểm tra cảnh

Với Plan, dùng say có speaker, language và speed. eSpeak NG cục bộ phát giọng thử và trả âm vị cùng lúc. Không dùng track này để duyệt cuối khi chưa nghe. Kiểm tra mốc khép môi và tên người nói trong SRT. Khi dùng bản thu mới, cập nhật cả mốc âm vị và thời lượng thay vì chỉ thay tệp WAV.

## Dựng thử Studio

Dùng eSpeak NG để ráp thử. Giữ pitch từ 0 đến 100, pause từ 0 đến 72 khung. So sánh cùng câu với hai mood. Nghe lại trọng âm và tên riêng trước khi duyệt WAV. Xem docs/engine/studio.md.

## Cinema

Giữ cùng bảng voices theo vai qua các cảnh của mỗi ngôn ngữ. Đặt variant, pace, pitch_shift và pause theo vai. Bỏ pitch từng câu nếu muốn dùng cao độ theo mood và vai. Duyệt các âm p, b, m ngắn. Xem docs/engine/cinema.md.

## Phân biệt giọng nháp và giọng bàn giao

Với phim chính thức, dùng lại giọng đã duyệt cho từng vai và ngôn ngữ. Khi chưa chốt giọng Anh, agent bên ngoài thử Kokoro và Qwen3-TTS trên cùng đoạn đối đáp có đổi cảm xúc. Với tiếng Việt, ưu tiên VieNeu. Giữ toàn bộ công cụ và mô hình này ngoài KAE và pipeline. Tôn trọng yêu cầu đầu vào phi AI nếu có.

Ghi nguồn, phiên bản, mã giọng, vai, ngôn ngữ, quyền sử dụng và trạng thái duyệt. Nếu nguồn ưu tiên không sẵn sàng, báo rõ vai còn thiếu và giữ nhãn nháp. eSpeak NG dùng để ráp cảnh. Khi nhận WAV đã chốt, đo lại độ dài, cập nhật mốc âm vị, cử chỉ và phụ đề từng bản. Nghe lại đoạn đối đáp đã phối trước khi bàn giao.

## Dựng tập từ cảnh ngắn

Đặt say.wav theo đường dẫn tương đối của workspace. Khi có WAV, KAE dùng thời lượng thực của bản thu và bỏ qua tổng hợp câu. Ước lượng độ mở miệng theo năng lượng là gần đúng. Kiểm tra từng vai và không suy ra chất lượng diễn xuất từ mức âm lượng. Xem docs/engine/harvest.md.
