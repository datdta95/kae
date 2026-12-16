# The Little Bunny and the Lost Star

Bản xem trước truyện tiếng Anh cho trẻ ba tuổi, sáu chương trong 300 giây. Lời kể và hội thoại được chép từ kịch bản người dùng cung cấp. Bốn giọng eSpeak NG chạy ngoại tuyến. Nhạc hộp nhạc và tiếng chim, gió, chuông trong music.py được tổng hợp cục bộ. Các nhân vật, cây, đồi và bầu trời được dựng bằng mã hình học trong forest.cpp.

## Dựng lại trên Debian 13

Dùng Python 3.13 với bản KAE có lệnh direction compile. Cần thêm g++, FFmpeg và ffprobe với libx264, drawtext, libespeak-ng1, espeak-ng-data và phông DejaVu Sans Bold. Nếu cài bằng gói KAE Direction, kích hoạt môi trường của bộ cài trước khi chạy. Chạy từ thư mục chứa examples.

```bash
export BUNNY_WORK=$(mktemp -d)
kae capabilities --json
python3 examples/bunny/audio.py --output "$BUNNY_WORK"
python3 examples/bunny/music.py --folder "$BUNNY_WORK"
python3 examples/bunny/animate.py
python3 examples/bunny/finish.py "$BUNNY_WORK/film"
```

Tùy chọn `--plan` của animate.py chỉ biên dịch lịch diễn và tọa độ. Mỗi đoạn dài 10 giây, 240 khung, có tệp plan-NN.json gọi CLI KAE. Sau khi tinh chỉnh kịch bản, cần đối chiếu mốc thoại trong lines.json với các khoảng hành động do người dựng đặt trong animate.py. Hãy giữ sáu cảnh và định dạng speaker|text nếu dùng lại audio.py. Đổi mốc chương trong cả audio.py và animate.py khi thay đổi thời lượng. Bản cuối có phụ đề tiếng Anh tùy chọn và các chương để tua.

## Phạm vi

KAE tính đường đi, bước nhảy, các mốc hướng nhìn và nhặt sao. Script sản xuất đặt máy quay, tạo tư thế vẫy tay, chỉnh đường bay và điều khiển miệng theo năng lượng WAV. Bộ dựng xem trước C++ riêng dùng phép chiếu trực giao, kiểm tra độ sâu và chiếu sáng trên các khối elip ba chiều bằng CPU. FFmpeg ghép 30 đoạn hình và thêm lời, nhạc, phụ đề, tên phim và chương. Không có AI trong các lệnh sản xuất. Phim chưa qua quy trình dựng Blender của KAE, chưa có đồng bộ âm vị, mô phỏng tiếp xúc tay hay diễn viên lồng tiếng thật.
