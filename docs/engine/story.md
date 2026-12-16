# Dựng phim theo shot qua KAE CLI

Một bản dựng gồm dữ liệu cảnh và động tác, lịch shot và tùy chọn một WAV đã phối. Người dựng xác định góc máy, nhân vật, diễn xuất và thời điểm thoại. KAE tính chuyển động, khẩu hình, cắt âm thanh, tạo dự án, chốt hàng đợi và ghép video. Core dùng CPU. Máy dựng có thể chọn Cycles CUDA riêng cho từng shot. Không cần chương trình dựng riêng cho từng phim.

## Thử một dự án không có nhân vật

Chạy từ thư mục gốc mã nguồn với môi trường Python đã cài KAE. Các lệnh sau tạo workspace mới, dựng kim đồng hồ trong một giây và xác minh phim. Lệnh render cần Blender và FFmpeg.

```bash
source .venv/bin/activate
src=$PWD
work=$(mktemp -d)
cd "$work"
kae schema show story --json
kae story stage --json < "$src/examples/kinetic.json"
cd outputs/stories/kinetic
kae film render --json < film.json
```

Trong gói cài đặt ngoại tuyến, kích hoạt môi trường đã cài wheel rồi đặt src thành thư mục chứa examples. Kết quả nằm ở outputs/films/kinetic/movie.mp4 trong workspace vừa tạo. Báo cáo report.json giữ hash của MP4 và từng nguồn, cùng source_devices khi có Cycles.

## Thư viện dùng chung nhiều tập

Một story tự chứa materials, assets, actions, shots. Khi dùng chung nội dung, đưa materials, assets và actions vào một kit có schema_version 1, id và name. Mỗi script chỉ cần schema_version 1, id, shots và soundtrack nếu có. Thư viện bất biến theo ID. Dùng ID mới khi thay đổi dữ liệu. KAE kiểm tra tham chiếu giữa script và kit khi stage và lưu bản sao đã giải quyết tham chiếu trong story.json.

```bash
kae library add kit --json < kit.json
kae library search kit --query bunny --json
kae schema validate script --json < script1.json
kae story stage --asset forest --clip s02-shot03 --frame 29 --limit 120 --json < script1.json
cd outputs/stories/ep1-preview
kae film render --json < film.json
```

Không có --clip, stage chuẩn bị toàn bộ lịch và không gọi Blender. Với --clip, mặc định lấy từ khung 1 tới tối đa 480 khung, cắt ngắn ở cuối shot. Mỗi lần xuất tạo workspace riêng tại outputs/stories/ID hoặc ID-preview. Lệnh từ chối ghi đè. Chọn ID khác hoặc thư mục khác cho lần duyệt tiếp theo. Đường dẫn trả về nằm trong data.workspace.

- Mỗi asset là một nhóm solid v2 với nhóm bộ phận tùy chọn. Mỗi placement chỉ định asset, độ lớn đồng nhất, vị trí thế giới và các lượt diễn. Có thể dùng cùng một asset nhiều lần trong một shot.
- Mỗi action dùng các mốc at từ 0 đến 1. Dịch chuyển và góc quay cộng vào transform gốc, scale nhân theo trục. Mỗi phần quay quanh tâm riêng. Không khai báo group sẽ áp dụng cho mọi phần. Động tác lặp cần hai đầu trùng nhau. KAE giữ giá trị đầu và cuối bên ngoài khoảng diễn. Quy ước khung bắt đầu từ 1, gồm cả hai đầu.
- Khẩu hình dùng trường mouth trỏ tới một phần của asset. Mỗi dòng có speaker, text, start, end trong shot. Nếu actor có mặt, cung cấp ID placement và phonemes theo mili giây tương đối từ đầu câu. Mốc eSpeak dùng quy tắc mở, đóng và làm tròn. Lời ngoài khung không cần actor. Khi hai vai đồng thanh, ghi hai dòng cùng thời gian và văn bản. KAE gộp phụ đề trùng lời thành một lượt. Phụ đề rời movie.srt trong workspace, thời gian theo bản dựng 24 fps.
- Nguồn soundtrack là WAV PCM trong thư mục làm việc, tối đa 64 MiB theo hợp đồng đọc WAV. Độ dài phải khớp tổng số khung nhân sample rate chia 24, làm tròn xuống. Cắt tại mốc mẫu tuyệt đối để không tích lũy sai số. Nếu chỉ có văn bản thì đầu ra không có tiếng.
- Shot dài được chia thành đoạn tối đa 480 khung. KAE giữ pha động tác, âm vị và camera tại điểm chia. Mỗi phim tối đa 240 đoạn và 30 phút. manifest.json liệt kê đoạn, khung đầu trong shot và phim, job và số khung. film.json chứa thứ tự ghép.
- film render đọc Film như film build, kiểm tra ID trước, chạy một lần cho từng job khác nhau theo thứ tự đầu tiên, rồi ghép đúng thứ tự kể cả đoạn lặp. Chạy lại sau khi gián đoạn với cùng film.json. Nếu trạng thái paused, kiểm tra queue info trước khi tiếp tục. Có thể chạy riêng queue run ID --limit 1 để đo. Tùy chọn --prune-completed xóa checkpoint PNG của từng job sau khi xác minh MP4, kể cả job hoàn thành trước đó. Khi đó không thể dùng lại các PNG đã dọn.
- Chọn movie.cycles.device bằng cuda để bắt buộc GPU, cpu để dùng CPU hoặc auto để ưu tiên CUDA. Nếu bỏ cycles thì dùng Workbench. Xem thêm [quy tắc chọn thiết bị](cycles.md).

Đây là quy trình lắp ghép từ dữ liệu đã đạo diễn. Tệp Markdown, nhạc, bản ghi giọng và mốc âm vị cần được chuẩn bị trước. Không chạy mã trong dữ liệu. Trong phát triển chỉ kiểm tra render ngắn. Kiểm thử cục bộ từ mã nguồn bằng `python -m pytest -q tests/test_story.py` và `ruff check .` trong .venv.
