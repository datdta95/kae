# Ghép cảnh, tương tác và âm thanh 0.11

Chạy [ball.sh](../../examples/ball.sh) theo [hướng dẫn ngoại tuyến](offline.md). Ví dụ [ball-film.json](../../examples/ball-film.json) dùng 72 khung ở 24 fps. Ada nói tiếng Việt và đặt bóng ở cảnh đầu. Rio nói tiếng Anh và nhấc bóng trong cảnh tiếp theo. Có một lần cắt ở khung 43. Mỗi cảnh có đạo cụ riêng.

## Ba cách đếm khung

Mọi chỉ số bắt đầu từ 1 và tính cả hai đầu. Mỗi shot tham chiếu clip đã lưu trong cùng một dự án và có thiết lập movie riêng.

| Trường | Trục thời gian |
| --- | --- |
| movie.camera_keys | Khung gốc của clip trước khi lấy mẫu lại |
| first và count | Khung bắt đầu và số khung trích từ clip sau khi chuyển về 24 fps |
| interactions | Khung trong đoạn đã trích, bắt đầu lại từ 1 ở mỗi shot |
| audio, speech và speech.keys | Khung toàn phim ở 24 fps, tính từ đầu shot thứ nhất |

Giới hạn 24 đoạn, 480 khung, tổng 2 triệu mẫu đỉnh biến dạng. Mỗi clip nguồn vẫn phải xuất được bằng movie. Cắt cảnh trực tiếp theo thứ tự mảng shots. Không tự suy diễn chuyển động nối hai cảnh.

## Lời thoại và âm thanh

Có thể trộn tối đa 32 tệp WAV PCM mono hoặc stereo, 8–96 kHz, số nguyên 8/16/24/32 bit, tối đa 120 giây và 64 MiB mỗi tệp. FFmpeg lọc và hạ tần số lấy mẫu của nguồn trên 48 kHz trước khi trộn. Đường dẫn tương đối trong workspace, không đi qua liên kết tượng trưng. Nên ghi sha256 của từng nguồn. Đặt start_frame, gain từ 0 đến 4 và loop cho nhạc hoặc hiệu ứng. Mỗi tệp chạy đến khi hết hoặc hết phim. Bộ trộn giảm âm lượng chung nếu đỉnh vượt giới hạn. FFmpeg ghép AAC stereo 48 kHz với H.264, giữ nguyên luồng hình.

Một cue có speech chỉ định actor trong cảnh, language (vi hoặc en), text và khoảng điều khiển miệng. Khoảng này không cắt âm thanh. Không lặp lời thoại. Hai người có thể nói đồng thời, các khoảng của cùng một actor không được chồng nhau. Hãy kết thúc lời trước điểm cắt nếu nhân vật không có mặt trong cảnh tiếp theo.

KAE đo mức RMS của riêng bản thoại theo từng 2.000 mẫu stereo, bỏ ngưỡng nền và chuẩn hóa theo đỉnh. Phép đo điều khiển mức mở miệng, không nhận dạng âm vị hay nội dung. Có thể nhập mốc thủ công trong speech.keys, ví dụ `[{"frame":8,"shape":"round"},{"frame":11,"shape":"closed"}]`. Hỗ trợ closed, open, round, wide. Mỗi hình giữ đến mốc kế tiếp hoặc hết khoảng. Trước mốc đầu tiên dùng RMS. Ngoài khoảng dùng biểu cảm gốc.

Giọng ví dụ tạo ngoại tuyến bằng [speech.py](../../examples/speech.py) với thư viện eSpeak NG của Debian ở 162 từ/phút. Hai tệp nhạc và chuông là các nốt sóng sin có biên độ giảm dần. KAE dùng WAV đã chuẩn bị, không đọc thành tiếng trường text. Dùng giọng thu thực khi cần ngữ điệu tự nhiên.

## Tương tác

Dùng nhân vật KAE có pose track. left_hand và right_hand đặt tâm đạo cụ solid hoặc model tại cuối cẳng tay cộng offset theo trục thế giới, đơn vị mét. KAE giữ nguyên góc xoay và tỉ lệ đạo cụ. Sau khi thả, đạo cụ tĩnh giữ vị trí cuối, còn đạo cụ có track tiếp tục theo track. Căn khung nhận và thả để tránh nhảy vị trí. Một tay chỉ cầm một vật tại một thời điểm và hai tay không cùng điều khiển một vật.

look xoay đầu theo hướng gốc tọa độ đích cộng offset. Khi nhìn nhân vật khác, đặt offset ở độ cao khuôn mặt. KAE tính vị trí tay trước khi xoay đầu và làm mượt ở hai đầu khoảng nhìn. Đây là chuyển động theo lịch, chưa mô phỏng lực, va chạm hay ngón tay. Khẩu hình và tay gắn với rig nhân vật KAE, chưa điều khiển trực tiếp bộ xương nhập từ GLB/FBX.

## Bàn giao

Agent chuẩn bị lời, quyền sử dụng âm thanh, khoảng thoại, góc máy, khung tương tác và vị trí đạo cụ. Dùng inspect-timeline trước khi dựng để duyệt nhịp và các ID. KAE kiểm tra tham chiếu, trộn âm thanh, tính khẩu hình và dựng theo lịch. Lưu cùng nhau config/, projects/, timeline JSON và các WAV đúng đường dẫn. Duyệt hình, âm và điểm cắt trên MP4 sau cùng.
