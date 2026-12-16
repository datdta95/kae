---
name: kae-delivery
description: Dùng khi kiểm định bản phim đã xuất, kiểm tra phát lại đa ngôn ngữ, đóng gói bản gốc và các phiên bản phát hành KAE.
---

# Bàn giao phim KAE

## Lập phiếu bàn giao

- Ghi đích phát, máy và ứng dụng, kích thước, fps nguồn, tổng khung, codec, màu, yêu cầu mức âm, thứ tự và track mặc định, ngôn ngữ và phụ đề rời hoặc nhúng theo đơn hàng. Ví dụ [hướng dẫn YouTube](https://support.google.com/youtube/answer/1722171) khuyến nghị giữ fps nguồn và đặt moov ở đầu MP4. Chỉ áp dụng cho đích phù hợp. Giữ bản gốc. Thao tác dự án qua CLI, không đưa AI vào KAE hay pipeline.
- Với Python 3.11+, ffprobe và FFmpeg hỗ trợ fps_mode, từ thư mục skill chạy trên bản xuất sẵn. Ví dụ cho phim 5 phút 24 fps có đủ hai bản tiếng và hai phụ đề nhúng.

```sh
python3 scripts/inspect_master.py "$MASTER" --frames 7200 --fps 24 --size 1280x720 --audio vie --audio eng --subtitle vie --subtitle eng > "$WORK/qc-v1.json"
```

- Mã 0 đạt các mục đã so, 1 sai thông số, 2 lỗi công cụ hoặc dữ liệu. Xem warnings về thời điểm và thời lượng tiếng. Script giải mã hình và tiếng, đọc nhãn track và đếm chương. Bỏ cờ nào thì không đối chiếu yêu cầu đó. FPS trung bình không chứng minh nhịp từng khung đều. Kiểm tra riêng codec, màu, mức âm, cờ mặc định và nội dung thực tế.
- Trên trình phát đích, mở mới phim, tua qua các chương, nghe từng track với phụ đề tắt, bật từng bản phụ đề rồi kiểm tra câu đầu, câu cuối, đoạn nói nhanh và điểm cắt. Xem toàn bộ từng bản trước khi ký duyệt. Chia dòng theo cụm nghĩa theo [hướng dẫn phụ đề Netflix](https://partnerhelp.netflixstudios.com/hc/en-us/articles/215758617-Timed-Text-Style-Guide-General-Requirements). Ghi lỗi theo thời gian, track và ứng dụng. Nếu FFmpeg đọc được nhưng máy đích lỗi, thử riêng hình, tiếng và một tệp tốt trên cùng máy để phân biệt lỗi tệp, bộ giải mã và đầu ra âm thanh.
- Bàn giao bản gốc, bản phát, phụ đề, ghi công, quyền sử dụng, SHA-256, báo cáo kỹ thuật và biên bản duyệt theo ngôn ngữ. Đánh dấu chờ nếu chưa nghe xem hoặc thiếu xác nhận quyền. Không tự tải lên.

## Công cụ dựng KAE tùy chọn

Nếu có `story assemble`, mỗi shot cần preview 1920 × 1080 theo cửa sổ từ 1, 481, 961 và tiếp tục cách nhau 480 khung. Đảm bảo tất cả sử dụng cùng Story hoặc Script, kit và WAV. Gọi `kae story assemble --asset KIT --json < script.json` hoặc bỏ cờ asset với Story. Lấy đúng path, kiểm tra phim và SRT rời, đối chiếu ngôn ngữ thực tế vì AAC có thể thiếu nhãn. Đừng suy ra có phụ đề nhúng từ trường captions.

## Cinema

Giữ từng bản thoại kèm SRT cùng tên và một luồng phụ đề có thể tắt. Kiểm tra từng tệp với scripts/checks/dub_review.py, số khung và số câu theo bản thực tế. Giải mã thử cả AAC và PCM. Xem docs/engine/cinema.md.

## Phân biệt giọng nháp và giọng bàn giao

Đối chiếu từng câu trên bản xuất với bảng giọng đã duyệt của $kae-voice. Kiểm tra cả hai vai qua điểm cắt, nghe câu cuối và đối chiếu phụ đề từng ngôn ngữ. Nếu còn eSpeak NG hoặc chưa xác nhận nguồn giọng, ghi rõ bản nháp và các câu còn chờ. Không tự đổi nguồn thoại để hoàn tất bàn giao.

## Dựng tập từ cảnh ngắn

Với bản 720p truyền --width 1280 cho dub_review.py. Đo thời lượng từ số khung, số mẫu âm thanh và kiểm tra phụ đề đã nhúng so với SRT rời. Xem docs/engine/harvest.md.
