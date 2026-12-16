---
name: kae-review
description: Dùng cho preview KAE, kiểm tra hàng đợi, thiết bị render, MP4, AAC, khẩu hình, phụ đề và báo cáo nghiệm thu.
---

# KAE · Duyệt phim

Với cảnh trò chuyện, dùng `$kae-dialogue` để so sánh lời, nhịp và phản ứng. Nghe riêng, xem tắt tiếng rồi xem kết hợp. Báo rõ khâu nào chưa thể duyệt và phân biệt kiểm tra kỹ thuật với chất lượng diễn xuất.

Xác nhận phạm vi, phiên bản và thiết bị. Tôn trọng giới hạn preview ngắn của dự án. Đọc docs/engine/story.md, docs/engine/queue.md và docs/engine/cycles.md khi cần. Chỉ dùng CLI quản lý dự án, không sửa checkpoint. Kiểm tra dung lượng trống, khả năng Blender và FFmpeg trước khi dựng.

Ví dụ dưới đây lấy tối đa 120 khung từ đầu một shot có kit đã nạp. Thay hai ID theo dữ liệu. Với story tự chứa thì bỏ --asset và đọc story.json.

```bash
kae story stage --asset ID_KIT --clip ID_SHOT --frame 1 --limit 120 --json < script.json
```

Chỉ khi ok, chuyển đến đúng data.workspace và kiểm tra số khung, mốc đầu, cuối và film.json trước khi chạy `kae film render --json < film.json`. Nếu bị ngắt, xem trạng thái qua CLI rồi tiếp tục cùng film.json khi phù hợp. Không xóa dữ liệu phục hồi nếu chưa được giao. Nếu ID trùng, dùng workspace mới hoặc kiểm tra lần dựng sẵn có.

Workbench là mặc định khi không khai báo cycles. Với Cycles, kiểm tra movie.cycles.device và thiết bị thực tế trong báo cáo. Phân biệt GPU dựng hình với GPU tạo WAV bên ngoài. Không dùng khử nhiễu AI.

Dùng đường dẫn phim trả về để chạy `ffprobe -v error -show_streams -show_format -of json movie.mp4` tại thư mục chứa phim. Đối chiếu khung, fps, độ phân giải, thời lượng, mốc bắt đầu, audio nếu có và phụ đề rời. Kiểm tra giải mã, hình đầu giữa cuối, cắt cảnh, cử chỉ, nhịp thoại và chất lượng nghe. Nêu riêng các mục chỉ kiểm tra tự động. Báo số đoạn đã stage, số việc thực sự hoàn tất, đường dẫn MP4, phụ đề, lỗi và giới hạn. Một preview đạt không chứng minh cả tập đã dựng.

## Duyệt riêng hình, tiếng và bản phối

Xem tắt tiếng để kiểm tra hành động và nhận diện. Nghe không nhìn để bắt lỗi lẫn vai, lời đọc đều và nhạc che tiếng. Sau đó xem có hình theo [hướng dẫn lồng tiếng hoạt hình Netflix](https://partnerhelp.netflixstudios.com/hc/en-us/articles/10258372720147-Dubbing-Creative-Guidelines-Animation-Anime), đối chiếu phản ứng, hơi thở và môi theo từng ngôn ngữ. Ghi timecode, phiên bản, hiện tượng, tác động và cách thử lại. Tách số đo, nhận xét người xem và mục chưa kiểm chứng. Với bản dùng lại hình sau khi thay thoại, mở lại duyệt khẩu hình. Dùng `$kae-delivery` kiểm tra chuyển track trên ứng dụng đích.

## Công cụ dựng KAE tùy chọn

Với `story preview`, đọc renderer trả về để xác nhận thiết bị thật. Kiểm tra chuyển động nhóm, mốc thoại, biên mỗi đoạn, số khung và tên vai trong movie.srt. Khi đổi JSON hoặc WAV, dùng phiên bản mới và dựng lại các đoạn trước khi ghép. Không thay tệp source.json hay tự xóa checkpoint để bỏ qua lỗi.

## Diễn hoạt nhân vật ghép khối

Đối chiếu danh sách `character presets NAME --asset KIT` với nhóm thực tế. Duyệt đầu, đỉnh và cuối chu kỳ, chỗ nối hai đoạn, độ bám của mắt và miệng, giới hạn khung hình. Khi nhận GLB từ `character skin`, kiểm tra mã băm, số xương bằng số phần cộng một, danh sách clip và tư thế nghỉ. Trong workspace thử, đối chiếu library import model, project animate và project sample ở giữa clip. Kiểm tra trực quan phần nghiêng có co giãn.

## Điều khiển nhân vật trong Story

Với controls, duyệt cả khung ngay trước và sau tiếp xúc, đầu gối ở cực trị, độ cao đế chân và trượt X/Y. So khung giữa bản toàn cảnh với cửa sổ cắt qua điểm giữ chân ở workspace thử riêng. Kiểm tra góc nhìn khi hai vai khác chiều cao và mục tiêu đi ra sau lưng. Khi KAE giới hạn tầm với, báo rõ đoạn mất tiếp xúc. Kiểm tra riêng hướng mặt, mắt, miệng khi có lời thoại. Dữ liệu controls đi qua Story, không đi theo clip GLB.

## Phối hợp chuyển động và tương tác

Đối chiếu khung đầy đủ với đoạn cắt giữa pha trộn, khi chuyển tay và sau lúc thả. Kiểm tra cả chân trụ lẫn mép đế trên dốc. Với shader OpenGL, kiểm tra tên thiết bị, độ nhám và độ kim loại. Không suy chất lượng Cycles từ hình xem trước. Xác nhận số khung xuất ngay cả khi nhiều khung giống nhau.

## Lập kế hoạch hành động và kiểm tra cảnh

Chạy story review cùng clip, width và bản Story đã dùng cho preview. Đọc data.passed và data.issues dù ok là true. Kiểm tra freeze, white, black, slide, foot_target, kích thước và FPS. Đối chiếu đoạn giữ hình có chủ ý, phát hiện nhầm và các chuyển động nhỏ bằng mắt. Không tự phê duyệt chất lượng giọng hay bản quyền dựa vào báo cáo.

## Dựng thử Studio

Trong shot studio, đọc actor_out_of_frame, head_cropped và body_penetration theo khoảng khung. So với ý đồ cận cảnh, kiểm tra che khuất và tiếp xúc bằng mắt. Dùng benchmark ba cảnh khi cần kiểm tra khả năng tái lập. Xem docs/engine/studio.md.

## Duyệt cảnh nhiều vai

Kiểm tra khung sát lúc đổi người giữ đồ vật, trước và sau điểm cắt. Xem cả đoạn ở tốc độ phát thường để phát hiện động tác bị lặp, nhảy vị trí hoặc hai đạo cụ che nhau. Duyệt riêng cho mỗi bản thoại.

## Cinema

Dùng scripts/checks/cinema_benchmark.py để đo cùng Story. Ghi số lượt, độ rộng, thiết bị và tác vụ chạy đồng thời. Dùng dub_review.py để so từng bản ghép với SRT. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Đọc từng báo cáo preview và review theo đúng ID, chiều rộng và Story. Kiểm tra lại phim đã ghép bằng dub_review.py với số câu theo kịch bản, gồm cả bản MKV và MP4. Xem docs/engine/harvest.md.
