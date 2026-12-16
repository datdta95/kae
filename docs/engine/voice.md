# Giọng và âm thanh 0.14

KAE xử lý WAV cục bộ. Chọn bản thu hoặc chuẩn bị WAV bên ngoài, giữ nguồn và quyền sử dụng riêng. Ví dụ dùng hai câu tiếng Việt đã thu bằng eSpeak NG và các âm thanh có sẵn trong bộ mẫu. Để chạy ví dụ trong workspace mới có config và examples, kích hoạt môi trường KAE rồi chạy các lệnh sau.

```bash
kae audio intake --json < examples/ada-line.json
python3 examples/voices.py --install > rally.json
kae library search voice --query trầm --json
kae library list sound --json
kae audio preview voice --asset warm --json < examples/rio-line.json
bash examples/duet.sh show rally.json rally
kae queue run 1 --json
kae episode pack rally --json
```

Dùng số việc mà queue add trả về. Chỉ dùng --install một lần cho mỗi workspace. Các dự án trong cùng workspace dùng lại cấu hình. Để đổi workspace, nạp lại examples/profiles.json bằng --install hoặc dùng library add cho từng mục. Mỗi cấu hình có ID cố định, đổi ID khi điều chỉnh.

## So sánh giọng

Chạy `python3 examples/voices.py --audition > samples.json` sau khi cài cấu hình. Mở các đường dẫn file trong samples.json. Mười cấu hình áp dụng cho cùng một câu. Ba cấu hình đầu dùng FFmpeg, các cấu hình còn lại dùng SoundTouch hoặc Rubber Band. Trên Debian 13, kiểm tra `ffmpeg -filters 2>/dev/null | grep rubberband` và `dpkg-query -W libsoundtouch1`. Cài bằng `sudo apt install ffmpeg libsoundtouch1` khi cần. Hai cấu hình thoại và tiếng chuông trong video mẫu chỉ cần FFmpeg. Chọn processor rõ ràng để tránh thay đổi kết quả giữa các máy.

## Thay bản thu

Sao chép WAV vào workspace. Soạn yêu cầu giống examples/ada-line.json, cập nhật file, sha256, speech.text và start_frame. Bỏ phonemes nếu bản thu không có dữ liệu riêng. Không dùng lại mốc của giọng cũ. Intake trả mã băm, kích thước theo thời gian, số khung 24 fps và cue. Kiểm tra mã băm trước khi dùng lại. Với lời thoại, KAE tính cửa sổ động tác miệng theo năng lượng âm thanh. Tiếng nền có thể làm sai thời điểm, nên dùng bản thoại tách riêng. KAE không nhận dạng lời nói.

Dùng `python3 examples/voices.py --ada ada.json --rio rio.json > rally.json` để thử hai bản khác. Ví dụ gán spark cho Ada và warm cho Rio. Dùng trực tiếp cue của intake khi muốn giữ nguyên giọng. Lệnh preview xuất WAV stereo 48 kHz và cue có các mốc âm vị điều chỉnh theo tempo. Gain kết hợp được áp dụng khi trộn. Thay toàn bộ cue ở timeline.audio, kiểm tra điểm cắt và xem trước bằng project inspect-timeline. Mỗi timeline và bản nghe thử dài tối đa 20 giây. Episode pack lưu WAV đã sử dụng trong tập. Giữ bản thu gốc và cấu hình riêng nếu cần sửa lại.
