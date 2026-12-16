# Nghiệm thu kỹ thuật 1.0.0rc1

Bản ứng viên dùng Debian 13 x86_64, CPython 3.13, Blender 4.5.15 và FFmpeg 7.1.5. Cài trong môi trường ảo mới theo hướng dẫn ngoại tuyến. Dùng workspace trống có config và examples. SDK giọng nói, mô hình và dịch vụ ngoài không tham gia. KAE giữ giới hạn 20 giây cho mỗi timeline. Bài thử dài chỉ ghép các đoạn đã dựng.

## Tạo nguồn và ghép

Sau khi kích hoạt venv, chạy các lệnh sau. Hai ID lần lượt là 1 và 2 nếu hàng đợi ban đầu trống. Đổi số trong lệnh và mảng jobs nếu dùng workspace khác. Chỉ tạo mỗi dự án một lần.

```bash
python3 examples/showcase.py dialogue --install --fast
python3 examples/showcase.py yoke --fast
kae episode pack dialogue --json
kae episode pack yoke --json
kae queue run 1 --json
kae queue run 2 --json
kae queue report 1 --json
kae queue report 2 --json
python3 -c 'import json; print(json.dumps(dict(schema_version=1,id="sync5",jobs=[1,2,2]*50)))' > sync5.json
kae film build --json < sync5.json
python3 examples/film_acceptance.py outputs/jobs/1/movie.mp4 outputs/jobs/2/movie.mp4 outputs/films/sync5/movie.mp4
```

Trong cây mã nguồn, thay examples/film_acceptance.py bằng scripts/checks/film_acceptance.py. Các đoạn kỹ thuật có một vòng quay dài 1,5 giây. Lặp hai lần sau mỗi lượt hội thoại 3 giây để tạo 50 chu kỳ, tổng cộng 150 lượt phát và 149 điểm nối. KAE kiểm tra gói AAC 48 kHz của MP4 do KAE tạo và từ chối gián đoạn trước khi ghép.

## Tiêu chí

- Hình H.264 Full HD 24 fps, tiếng AAC stereo 48 kHz. Hai luồng bắt đầu ở 0 và dài đúng 300 giây theo đơn vị thời gian của từng luồng.
- Băm từng khung đã giải mã bằng FFmpeg framemd5 và so với chuỗi nguồn. Đủ 7.200 khung đúng thứ tự, gồm cả khung ở điểm nối.
- So mức âm RMS của từng cửa sổ 10 ms với lời thoại gốc. Tìm độ dịch từ −100 đến +100 ms trong mỗi chu kỳ. Yêu cầu đỉnh ở 0 ms và độ tương đồng tối thiểu 0,98. Bỏ biên 100 ms khi kiểm tra khoảng lặng để tránh nhiễu biên nén. RMS tối đa trong phần im lặng là 16 theo đơn vị PCM16. Phép thử không đo độ lệch nhỏ hơn bước 10 ms hay chất lượng diễn xuất.
- Đối chiếu mã băm của gói tập sau khi mở ở workspace mới. Thử ngắt việc bằng --limit, làm hỏng tệp trên bản sao thử nghiệm và kiểm tra khung còn tốt không bị ghi lại.
- Đánh giá riêng thời gian chạy, RSS cực đại của tiến trình con và dung lượng tệp trong outputs. RSS của tiến trình con lớn nhất không đại diện tổng RAM đồng thời. Khi đo trên tmpfs cần tính thêm bộ nhớ dành cho tệp.

## Phạm vi phát hành

Đây là bài kiểm tra ghép phim, dùng cấu hình duyệt nhanh và WAV eSpeak có sẵn. Trước bản chính thức cần nghiệm thu trên hệ điều hành Debian mới và đánh giá tập có nội dung riêng 5–10 phút trong đợt sản xuất. Không dùng thời gian ghép lại cảnh làm ước tính thời gian dựng nội dung mới. Giữ bản KAE cũ cho việc đã chốt ở phiên bản đó, hoặc mở lại ZIP trên workspace trống và chốt lại bằng bản mới.
