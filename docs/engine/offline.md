# Chạy KAE ngoại tuyến trên Debian 13

Gói dành cho CPython 3.13 x86_64 có sẵn venv. Giải nén vào thư mục mới và mở thư mục chứa INSTALL.md. Kiểm tra các tệp trước khi cài.

```bash
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links=./wheels kae
.venv/bin/python -m pip check
.venv/bin/kae config validate --json
.venv/bin/kae project create demo --json
.venv/bin/kae project validate demo --json
```

Nếu dự án demo đã tồn tại, bỏ qua lệnh tạo. Dùng thư mục chứa config/ làm thư mục làm việc. Gói gồm KAE, các wheel phụ thuộc khi chạy và cấu hình mặc định. Gói không chứa dự án, cấu hình riêng của máy đóng gói, log, pytest hay Ruff. Để tạo workspace khác, dùng đường dẫn tuyệt đối đến .venv/bin/kae và chạy lệnh `workspace init --json` từ thư mục mới.

## Chọn thiết bị Blender Cycles

Trong gói Cycles, kích hoạt môi trường bằng `source .venv/bin/activate`. Dùng `python3 examples/cycles_benchmark.py --repeats 3` để đo trên máy hiện tại. Xem hướng dẫn đầy đủ trong `examples/cycles.md`.

## Kịch bản hành động JSON

Kích hoạt môi trường bằng `source .venv/bin/activate`. Xem hướng dẫn trong `examples/direction-json.md`. Chạy `kae direction compile --json < examples/parcel.json` để kiểm tra lịch chuyển động mà không cần Blender.

## Cảnh mẫu Phase 2

Sau khi kiểm tra cấu hình, chạy từ thư mục giải nén.

```bash
source .venv/bin/activate
bash examples/demo.sh ada_demo > ada-mesh.json
kae schema show character --schema-version 2 --json
```

Ví dụ tạo một dự án mới với nhân vật Ada. Tệp đầu ra chứa dữ liệu đỉnh và mặt của 15 lưới. Khi dự án đã có, dùng `kae project mesh ada_demo --scene hosted --json` để đọc lại.

## Chuyển động Phase 3

Cần cài Blender riêng và có lệnh blender trong PATH để dựng ảnh, đã kiểm tra với Blender 4.5.15 LTS. Sau khi kích hoạt venv, chạy trong thư mục giải nén.

```bash
bash examples/preview.sh ada_preview 19
kae project sample ada_preview --clip hosted_greeting --frame 19 --json
kae project preview ada_preview --clip hosted_greeting --json < examples/preview.json
```

Script tạo dự án mới và dựng một ảnh. Lệnh cuối tạo 120 ảnh PNG ở 640×360, 24 FPS. Thư mục đầu ra nằm trong data.path. Dùng lại hai lệnh cuối nếu dự án đã có. Gói không bao gồm Blender hoặc FFmpeg.

## Vẫy tay và biểu cảm từ 0.4.1

Dùng một dự án mới và dựng thử khung hình 33 trước. Hai lệnh kế tiếp đọc tư thế và dựng trọn cảnh 5 giây. Lệnh cuối là ảnh tĩnh 1280×720 với 32 mẫu mỗi điểm ảnh, tốn nhiều thời gian hơn một ảnh 640×360.

```bash
bash examples/wave.sh ada_wave 33
kae project sample ada_wave --clip wave --frame 33 --json
kae project preview ada_wave --clip wave --json < examples/wave-camera.json
kae project preview ada_wave --clip wave --frame 33 --json < examples/portrait.json
```

Lệnh sample trả về poses.host gồm các góc khớp XYZ theo độ và hai giá trị blink, smile trong khoảng từ 0 đến 1. Nếu dự án đã được tạo, bỏ qua script và chạy lại lệnh preview mong muốn.

## Thư viện nhân vật và chuyển động 0.5

Chạy trong workspace đã có config, với môi trường ảo đang kích hoạt và Blender trên PATH. Dùng tên dự án mới mỗi lần chạy. Bỏ số 24 để dựng đủ 60 khung hình.

```bash
bash examples/trio.sh ensemble 24
kae library list action --json
kae library info character --asset pip --json
kae project sample ensemble --clip hello --frame 24 --json
```

Script đăng ký ba nhân vật, hai hành động và một biểu cảm trong library/ của workspace. Đăng ký lại cùng ID và nội dung đã chuẩn hóa là hợp lệ. Chọn ID mới nếu muốn thay đổi nội dung. Dự án đã ghi có đủ dữ liệu để chạy độc lập.

## Xuất MP4 Full HD từ 0.6

Cần Blender có Workbench và FFmpeg có bộ mã hóa libx264 trên PATH. Hai công cụ này do máy chủ cung cấp riêng. Đã thử với Blender 4.5.15 và FFmpeg 7.1.5 trên Debian 13. Workbench cần môi trường đồ họa tương thích, có thể chạy với Mesa trên CPU. Không dùng AI hay kết nối mạng.

Sau khi tạo ensemble ở bước trên, chạy các lệnh sau trong cùng workspace.

```bash
kae schema validate movie --json < examples/trio-movie.json
kae project movie ensemble --clip hello --json < examples/trio-movie.json
```

Đọc data.path để mở outputs/movie-…/movie.mp4. Dùng cùng lệnh với tên dự án, ID clip và camera tương ứng cho các cảnh khác. Movie mặc định dùng Workbench với camera và màu nền. Khi chạy project movie riêng lẻ có thể thêm cycles để chọn thiết bị, ánh sáng và số mẫu. Ánh sáng studio cố định khác ánh sáng Cycles của preview. Màu nền chỉ hiện ở phần không bị vật thể che.

Giới hạn đầu vào 20 giây, tối đa 60 fps. Đầu ra H.264, 1920×1080, 24 fps, màu BT.709, không âm thanh. Số khung hình làm tròn lên theo thời lượng. KAE lấy mẫu đường cong và tư thế ở mốc thời gian mới, giữ khung cuối khi cần. Dữ liệu dự án giữ nguyên. Để trống dung lượng cho chuỗi PNG tạm trước khi mã hóa. Các tệp trung gian được dọn khi lệnh kết thúc bình thường hoặc trả lỗi có kiểm soát.

## Nhập mô hình GLB và FBX từ 0.7

Chạy trong thư mục đã giải nén, sau khi kích hoạt venv. Cần Blender 4.5 có bộ nhập glTF và FBX. Script dùng dữ liệu đi kèm, không tải gì từ mạng. Chọn tên dự án mới. Chạy cả cảnh bằng một lệnh.

```bash
bash examples/meadow.sh visitors
```

Để chỉ nhập và xem thông tin một mô hình, dùng các lệnh dưới đây. Nếu đã chạy script thì việc nhập lại cùng nội dung không thay đổi mục trong kho.

```bash
kae schema show model-import --json
kae schema validate model-import --json < examples/mage.json
kae library import model --json < examples/mage.json
kae library list model --json
kae library info model --asset mage --json
```

Xem examples/ASSETS.md để kiểm tra nguồn và giấy phép. Chỉ dùng mô hình cục bộ có nguồn đáng tin cậy. KAE cho phép di chuyển, xoay và co giãn cả mô hình. Từ 0.8, dùng project animate để phát clip xương nhúng. Họa tiết màu được xấp xỉ bằng màu từng tam giác. Đọc warnings trong kết quả khi nhập.

## Chuyển động xương 0.8

Trong thư mục chứa examples/ và config/ với Blender 4.5, FFmpeg có libx264 và venv đã kích hoạt, dùng tên dự án mới.

```bash
bash examples/festival.sh festival
kae project sample festival --clip chorus --frame 11 --json
```

Script nhập mô hình, tạo cảnh và gọi project animate để phát Cheer trên Mage, chuyển góc xoay sang Rogue, đồng thời phát Eating trên bò. Lệnh movie trả data.path trỏ tới MP4 3 giây. Xem examples/festival-motion.json để đổi động tác. Cần ID mới nếu thêm clip vào cùng dự án.

Khi tính chuyển động, giữ tệp nguồn đúng SHA-256 khai báo cho từng mô hình. Sau khi ghi clip, project sample, preview và movie dùng dữ liệu trong dự án. Kiểm tra danh sách xương đã ghép và cảnh báo trong sources. Chỉ chuyển góc xoay giữa các bộ xương tương thích. Không tự động điều chỉnh chân, tay hoặc vị trí gốc. Giới hạn clip 20 giây, tối đa 60 fps và 2 triệu mẫu đỉnh cho mỗi lần tính hay dựng.

## Tìm tài nguyên và ghép động tác 0.9

Cần Blender 4.5 và FFmpeg có libx264 cài sẵn trên máy. Trong thư mục đã giải nén và cài wheel, chạy với tên dự án mới.

```bash
source .venv/bin/activate
bash examples/glade.sh glade
kae library search model --category character --license CC0-1.0 --json
kae library search motion --asset mage --query "sit floor" --json
kae library search sequence --query "walk sit" --json
kae project sample glade --clip arrival --frame 39 --json
```

Script nhập tài nguyên, đăng ký meet, tạo clip arrival và trả đường dẫn phim 5 giây trong data.path. Nếu dùng gói dự án đã dựng sẵn, giải nén riêng rồi chạy từ thư mục chứa config/ và projects/ bằng môi trường đã kích hoạt. Dùng tên arrival cho cả dự án và clip trong gói có sẵn. Để dựng lại phim, chuyển nội dung examples/glade-movie.json từ bộ cài vào stdin của `kae project movie arrival --clip arrival --json`.

## Đạo diễn cảnh và chuyển động 0.10

Sau khi cài wheel và kích hoạt venv, dùng thư mục chứa config/ và examples/. Hai ví dụ cần Blender 4.5. Dựng MP4 cần thêm FFmpeg có libx264. Chọn tên dự án mới nếu đã chạy trước đó.

```bash
bash examples/parade.sh show
kae library search scene --query "balloon rio" --json
kae project sample show --clip encore --frame 15 --json
bash examples/relay.sh relay
kae project movie relay --clip relay --json < examples/glade-movie.json
```

Parade xuất MP4 4 giây ở 24 fps, có ba lần cắt cảnh. Relay chuyển hai động tác từ Mage sang Rogue và trả mẫu khung 13. Lệnh cuối xuất phim thứ hai nếu cần.

Nếu đã có gói dự án 0.10, giải nén gói vào thư mục riêng. Kích hoạt môi trường từ bộ cài và chuyển đến thư mục chứa projects/ vừa giải nén. Dùng trực tiếp hai lệnh dưới đây để dựng lại từ dữ liệu đã lưu.

```bash
kae project movie show --clip encore --json < examples/parade-movie.json
kae project movie relay --clip relay --json < examples/glade-movie.json
```

## Dựng nhiều cảnh có tiếng 0.11

Dùng Debian 13 x86_64, Python 3.13, Blender 4.5, FFmpeg có libx264 và AAC. Các bản WAV ví dụ đã nằm trong bộ cài. Từ thư mục có examples/ và config/ sau khi cài wheel, chạy với tên dự án mới.

```bash
source .venv/bin/activate
kae schema validate timeline --json < examples/ball-film.json
bash examples/ball.sh cinema
```

Script tạo hai cảnh, thêm nhân vật, ghi clip, kiểm tra timeline và xuất phim 3 giây. Đường dẫn MP4 nằm trong data.path của kết quả cuối. Nếu đã có gói dự án 0.11, giải nén riêng, dùng venv đã kích hoạt rồi chạy từ thư mục có projects/ vừa giải nén.

```bash
kae project inspect-timeline cinema --json < examples/ball-film.json
kae project timeline cinema --json < examples/ball-film.json
```

Lệnh inspect-timeline dùng Python và KAE. Với WAV trên 48 kHz, cần thêm FFmpeg để lọc trước khi hạ tần số lấy mẫu. Lệnh timeline dựng phim với Blender và FFmpeg. Lệnh movie cũ vẫn xuất video không tiếng. Khi thay lời, dùng WAV PCM thu sẵn hoặc tạo WAV mới với eSpeak NG truyền thống nếu máy có libespeak-ng1 và espeak-ng-data.

```bash
printf 'Xin chào!' | python examples/speech.py vi examples/hello.wav
sha256sum examples/hello.wav
```

Cập nhật file, sha256, nội dung text và các mốc thoại trong bản sao ball-film.json. Đường dẫn tệp tính từ thư mục làm việc. Lệnh tạo giọng không ghi đè tệp có sẵn.

## Tập phim và hàng đợi 0.12

Dùng bộ cài trên Debian 13 x86_64 với Blender 4.5, FFmpeg (libx264, AAC) và ffprobe. Trong thư mục đã giải nén, kích hoạt venv và chạy một lần trên workspace mới.

```bash
source .venv/bin/activate
bash examples/bounce.sh bounce
kae queue run --limit 6 --json
kae queue list --json
kae queue run --json
```

Script tạo dự án, chốt tập bounce-01 và xếp việc vào hàng đợi. Nếu đã tải gói dự án bounce riêng, giải nén ở thư mục mới. Dùng venv từ bộ cài, chuyển vào thư mục có projects/ vừa giải nén rồi chạy trực tiếp các lệnh sau.

```bash
kae episode add bounce --json < examples/bounce.json
kae queue add bounce-01 --json
kae queue run --json
```

Dùng ID từ queue add để chọn một việc cụ thể, ví dụ `kae queue run 1 --json`. Nhấn Ctrl+C để tạm dừng. Chạy lại với cùng ID để tiếp tục. Khi status là complete, data.path trỏ tới MP4. Giữ nguyên outputs/ gồm cả queue.sqlite3 và jobs/ đến khi hoàn thành. Mỗi khung Full HD tốn thêm dung lượng đĩa cho PNG. Không chạy lại script tạo dự án khi chỉ muốn tiếp tục.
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
# Điều khiển hình ảnh và chuyển động 0.15

Kích hoạt môi trường KAE trong workspace mới có config và examples. Có thể chạy riêng từng mẫu. Nếu chạy cả hai, dùng ID trả về từ từng lệnh showcase thay cho số minh họa. Mỗi workspace có một tiến trình dựng tại một thời điểm.

```bash
python3 examples/showcase.py dialogue --install
kae queue run 1 --json
kae episode pack dialogue --json
python3 examples/showcase.py yoke
kae queue run 2 --limit 3 --json
kae queue run 2 --json
kae queue report 2 --json
kae episode pack yoke --json
```

Cờ --install thêm bộ cấu hình âm thanh của ví dụ 0.14 một lần. Bỏ cờ khi workspace đã có các mục này. Đoạn thoại dùng WAV eSpeak NG đã cung cấp, gồm hai góc máy với Ada và Rio, hai giọng Việt và tương tác với bóng. Đoạn yoke không cần thư viện nhân vật hoặc âm thanh. Ví dụ tạo một đĩa quay với chốt lệch tâm bán kính 0,7 m. Tọa độ ngang của khung trượt bằng 0,7 cos(θ), hành trình 1,4 m. Chốt chuyển động dọc trong rãnh. Sau 36 khung, góc tăng đúng một vòng. Mẫu bỏ khung cuối trùng khung đầu để phát lặp. Đây là minh họa động học theo tọa độ cho trước. Mẫu không tính tải, ma sát hoặc ứng suất.

## Ánh sáng và viền khối

Trong scene v2, studio nhận thêm các trường tùy chọn của Workbench. Các trường này áp dụng cho movie và timeline. Ảnh preview dùng Cycles và cấu hình lights riêng. Lệnh dưới đây cho biết schema tương ứng của bản cài.

```bash
kae schema show scene --schema-version 2 --json
```

| Trường | Giá trị và tác dụng |
| --- | --- |
| light | basic, outdoor, paint, rim hoặc studio trong Blender 4.5 |
| shadow_direction | Vector ba thành phần khác vector không. KAE chuẩn hóa hướng. Đặt shadow lớn hơn 0 để thấy bóng |
| cavity | off, screen, world hoặc both để làm rõ vùng lõm và đường gờ |
| cavity_ridge và cavity_valley | Cường độ từ 0 đến 2 |
| anti_aliasing | 5, 8, 11, 16 hoặc 32 mẫu. Tăng số mẫu có thể làm chậm việc dựng |

Bắt đầu với 8 mẫu, xem điểm tiếp xúc của vật thể, độ rõ của mắt và các viền khi chuyển động. Các cảnh hiện có giữ mặc định khi bỏ các tùy chọn. Tệp PNG mới bỏ ngày giờ và thời gian dựng để có thể đối chiếu khi phục hồi. Thông tin thời gian của việc vẫn nằm trong queue report.

## Nhịp chuyển động

- Đặt interpolation thành smoother ở key bắt đầu của track vật thể hoặc transition thành smoother ở camera key đích. Đường cong bậc năm có vận tốc và gia tốc bằng 0 ở hai đầu. Dùng linear cho vật quay đều.
- Đặt curve và face_curve độc lập trên mỗi pose track. Với continuous, khớp hoặc biểu cảm đi qua các mốc cùng chiều mà không dừng ở mọi mốc. Các cực trị giữ tiếp tuyến ngang. Giá trị mặc định là smooth.
- Đặt smooth_levels thành true trong timeline.audio[].speech để lấy trung bình có trọng số 1, 2, 1 cho ba khung liên tiếp. Ngoài cửa sổ của người nói, mức âm bằng 0. Áp dụng âm vị và mốc miệng thủ công sau bước này. Âm thanh gốc giữ nguyên.

## Mở lại trên workspace mới

Giải nén một ZIP bằng python3 -m zipfile -e vào thư mục trống. Tại đó chạy các lệnh sau, thay yoke bằng dialogue cho tập thoại.

```bash
sha256sum -c SHA256SUMS
kae project validate yoke --json
kae episode add yoke --json < episode.json
kae queue add yoke --json
```

Đối chiếu sha256 trả về từ episode add với snapshot_sha256 trong manifest.json. Dùng đúng phiên bản KAE đã chốt tập khi chạy tiếp việc cũ.
# Dựng nhanh và tái sử dụng khung hình 0.16

## Duyệt chuyển động

Trên workspace mới có examples và config, kích hoạt môi trường KAE rồi chạy các lệnh sau. Dùng số việc do showcase trả về.

```bash
python3 examples/showcase.py dialogue --install --fast
kae queue run 1 --json
kae episode pack dialogue --json
```

Có thể dùng `python3 examples/showcase.py yoke --fast` cho cảnh cơ khí. Cờ --fast của ví dụ đặt trường performance thành fast trong studio của từng scene trước khi chốt tập. Workbench áp dụng FXAA một lượt và tắt cavity, kể cả khi scene có anti_aliasing và cavity riêng. Ánh sáng, bóng, camera, thời lượng, 1920 × 1080 và 24 fps giữ nguyên. Vùng lõm và đường viền có thể kém rõ. Trước khi xuất bản chính, bỏ trường performance ở nguồn và chốt phiên bản tập mới. Có thể tạo lại ví dụ trong workspace khác không dùng --fast.

## Đổi nhạc mà giữ phần hình

Dùng lệnh sau trong workspace của ví dụ dialogue. Lệnh lấy bản định nghĩa đã chốt, đổi ID và tắt bản nhạc nền đầu tiên. Thay các ID việc nếu workspace đã có việc khác.

```bash
kae episode info dialogue --json | python3 -c 'import json,sys
p=json.load(sys.stdin)["data"]["definition"]
p["id"]="remix"
p["timeline"]["audio"][0]["gain"]=0
json.dump(p,sys.stdout)' > remix.json
kae episode add dialogue --json < remix.json
kae queue add remix --json
kae queue run 2 --reuse-from 1 --json
kae queue report 2 --json
```

Job 1 phải đã hoàn thành trong cùng workspace. Job 2 lấy bản sao độc lập những ảnh PNG đã xác minh. Mỗi lần dùng cờ, queue info và queue report ghi reuse với attempt, source và frames. Tổng số khung hoàn thành bao gồm cả ảnh dùng lại. --limit và --cache-mib vẫn áp dụng cho ảnh mới trong thư mục đích. Chạy tiếp với cùng cờ nếu muốn tiếp tục lấy ảnh từ việc nguồn.

KAE so khớp phiên bản KAE, cấu hình cảnh, đối tượng và chuỗi trạng thái từ đầu mỗi shot đến khung hiện tại. Trạng thái trước đó có thể ảnh hưởng đạo cụ sau khi buông tay. Khi trạng thái khác, KAE dựng lại từ khung bị ảnh hưởng đến hết shot. Shot sau được xét độc lập. Thay nhạc không tác động hình có thể dùng lại toàn bộ. Đổi lời thoại làm thay đổi khẩu hình sẽ khiến một số khung phải dựng lại. Không trộn hình fast với hình chất lượng mặc định.

Tệp thiếu, sai SHA-256 hoặc không có chỉ mục như việc cũ trước 0.16 sẽ được dựng lại. Liên kết tượng trưng trong cache bị từ chối. Cần giữ cache nguồn đến khi hoàn tất công việc liên quan. Lệnh queue prune dọn ảnh hợp lệ và chỉ mục của việc được chọn. Nên dùng cùng bản Blender và môi trường đồ họa nếu cần đồng nhất giữa các lần dựng. Khi đổi bản Blender hoặc trình điều khiển, dùng việc mới không có --reuse-from.

Mỗi việc vẫn có bộ ảnh riêng và thực hiện mã hóa MP4. Tính năng này tiết kiệm thời gian dựng Blender nhưng cần thêm dung lượng lưu ảnh. Lần dựng mới với cấu hình mặc định không có cam kết tăng tốc.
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
