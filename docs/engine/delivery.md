# Sản xuất và bàn giao 0.13

Trong workspace mới có thư mục examples, thực hiện tuần tự để lấy đúng ID 1 và 2. Trên dự án đang dùng, thay các ID bằng kết quả queue add. Mẫu ghép xen kẽ hai đoạn 3 giây bốn lần để thử các điểm nối.

```bash
bash examples/duet.sh show
kae episode pack duet --json
kae queue run 1 --json
kae queue report 1 --json
bash examples/bounce.sh bounce
kae queue run 2 --json
kae film build --json < examples/film.json
kae queue cache 1 --json
```

Mỗi timeline dài tối đa 20 giây. Film nhận tối đa 240 lượt phát theo thứ tự khai báo, tổng tối đa 30 phút. KAE xác minh SHA-256 của MP4 từng việc, sao chép luồng H.264 1080p24, ghép PCM stereo 48 kHz theo số khung, bù khoảng lặng cho đoạn thiếu tiếng và mã hóa lại AAC khi có âm thanh. Thư mục outputs/films/ID chứa movie.mp4 và report.json. Chọn ID mới khi xuất lại. Cần dung lượng tạm cho video và PCM.

## Mở lại tập

Episode add lưu dữ liệu dựng và ZIP trong SQLite cùng một giao dịch. Episode pack xuất ZIP từ dữ liệu đã chốt, kể cả sau khi xóa nguồn. Tập chốt trước 0.13 cần chốt lại từ dự án gốc bằng ID mới. ZIP chứa cảnh, nhân vật và clip tham chiếu, WAV gốc theo hash, cấu hình mặc định và thông tin phiên bản. Chỉ chia sẻ khi có quyền phân phối các tài nguyên này. ZIP không kèm runtime, cache hay lịch sử dự án.

```bash
dest=$(mktemp -d)
python3 -m zipfile -e outputs/packages/duet.zip "$dest"
(cd "$dest" && sha256sum -c SHA256SUMS && kae project validate show --json && kae episode add show --json < episode.json)
```

So sánh sha256 với snapshot_sha256 trong manifest.json. Dùng cùng phiên bản KAE và công cụ hệ thống. Queue report ghi lịch sử UTC, lỗi, lần chạy, thông tin tập và kết quả xác minh vào outputs/jobs/ID/report.json.

## Dung lượng

Queue run nhận --limit để giới hạn số khung mới và --cache-mib để ước lượng số khung còn chứa được trong thư mục frames của một việc. KAE dự trù khoảng 8 MiB mỗi khung. Nếu tạm dừng, chạy tiếp với ngân sách lớn hơn. Đây là giới hạn mềm, chưa kiểm soát RAM của Blender, dung lượng SQLite hay tệp tạm FFmpeg. Sau khi kiểm tra phim, dùng `kae queue prune 1 --json` để xóa các cặp PNG và SHA-256 hợp lệ của việc đã hoàn thành. Giữ lại MP4, tập, báo cáo và tệp lạ. Khi mất phim sau dọn cache, phải dựng lại.

## Giọng đọc

Công cụ tùy chọn examples/speech.py gọi libespeak-ng1 và espeak-ng-data trên Debian. Chạy --help để xem 3 giọng Việt và 8 lựa chọn tiếng Anh. Có thể dùng WAV thu sẵn.

```bash
printf '%s' 'Nhìn này, quả bóng đỏ!' | python3 examples/speech.py vi-vn-x-south south.wav --phonemes > south.json
```

Đặt mảng kết quả vào audio[].speech.phonemes, cập nhật file, sha256 và cửa sổ thoại cho WAV mới. Trường language trong speech vẫn là vi hoặc en. Mỗi mục có phone và ms tính từ đầu WAV, tăng hoặc bằng nhau. KAE chọn mốc cuối trước hoặc đúng giữa khung, kết hợp mức âm với nhóm âm vị để điều khiển độ mở và độ tròn môi. Các keys thủ công có ưu tiên từ mốc đầu tiên. Nếu thiếu âm vị, KAE dùng mức âm. Không suy đoán phiên âm từ bản thu.
