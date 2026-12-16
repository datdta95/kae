# Dựng tập phim từ bản thu đã chuẩn bị

Bản mẫu Vườn táo của hai bạn có 20 cảnh, mỗi cảnh 360 khung ở 24 fps. Mỗi bản lồng tiếng dài đúng 7.200 khung. Ba cảnh đầu là phim Picnic riêng, có 11 câu. Cả tập có 62 câu. Cách chia đều thời lượng này phục vụ bài nghiệm thu. Khi dựng phim mới, chọn độ dài cảnh theo nhịp diễn và giữ mỗi lượt preview trong 480 khung.

## Ranh giới công việc

Agent bên ngoài chọn diễn viên, thử giọng, kiểm tra quyền sử dụng và đặt WAV vào thư mục đầu vào. Không đưa trọng số, trình suy luận hay dịch vụ AI vào KAE. Agent vận hành dùng CLI để đăng ký kit, lập Plan, dựng và kiểm tra từng cảnh. Công cụ ghép đọc bản đã duyệt và mốc câu của đúng ngôn ngữ.

Trong Plan, đặt `say.wav` theo đường dẫn tương đối từ workspace. Dùng cùng tần số cho tất cả câu trong một Plan. Ví dụ sau dùng một câu trong bản Việt.

```json
{"type":"say","speaker":"Pip","language":"vi","text":"Nửa này của cậu.","wav":"vi/03-0.wav","mood":"gentle","pause":12}
```

- Đầu vào là WAV mono PCM16 từ 8 đến 48 kHz, tối đa 20 giây mỗi câu. Tổng thời gian của các động tác, khoảng nghỉ và câu thoại phải vừa 480 khung. Bản thu trống, hỏng hoặc không tìm thấy gây lỗi. Không tự chuyển sang eSpeak khi đã chỉ định WAV.
- Các thông số tổng hợp giọng không đổi tốc độ hoặc cao độ của WAV. Mood vẫn điều khiển diễn xuất. Mốc miệng tính theo năng lượng RMS từng khung, chỉ xấp xỉ độ mở. Nếu có mốc âm vị đã hiệu chỉnh, dùng chúng trong Story thay cho mốc ước lượng. Duyệt bản tiếng sau khi ghép hình.
- Chạy `kae story plan --asset harvest --json <vi-07.json` sau khi đăng ký kit và đặt thư mục vi trong workspace. Dùng Story đã dàn cảnh để preview và review, ví dụ `kae story preview --clip main --width 1280 --json <vi-07-story.json` và `kae story review --clip main --width 1280 --json <vi-07-story.json`. Story có soundtrack cần đúng đường dẫn WAV được ghi trong đó.

## Tạo hình và chuyển động

- `character create` nhận `layered: true` trong từng thiết kế Cast. Xem [mẫu Velvet](../../examples/velvet.json). Tùy chọn này tạo lớp lông má, tóc mái và chi tiết khăn hoặc đường may bằng khối hình học. Chưa mô phỏng từng sợi.
- Cảnh Cinema hỗ trợ trường `daylight` trong Take với các giá trị `day`, `overcast`, `sunset` và `night`. OpenGL đổi sắc độ của vật thể. Đặt màu trời riêng trong movie.background. Nhóm rain tạo hạt rơi theo chu kỳ, nhóm hover dùng thời gian tuyệt đối cho côn trùng hoặc vật bay. Xem [chuyển tay và IK](transfer.md) để biết giới hạn khi cầm nắm.
- Dữ liệu OpenGL của vật thể tĩnh được dùng lại trong cùng lượt dựng. Bộ đệm ảnh chỉ giữ khung vừa dựng. Thời điểm, thông số máy, ánh sáng và dữ liệu khối phải nhất quán khi đối chiếu hai lần dựng.

## Kho mẫu 3D

Hai GLB gốc có giấy phép CC0 từ kho glTF Sample Assets của Khronos. Xem thông tin nguồn cho [BarramundiFish](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/BarramundiFish/README.md) và [Lantern](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/Lantern/README.md). Đặt cả GLB và manifest vào thư mục examples của workspace rồi chạy hai lệnh dưới đây. Các mô hình là tài nguyên riêng trong library. Plan của tập phim dùng kit hình khối.

```bash
kae library import model --json <examples/BarramundiFish.json
kae library import model --json <examples/Lantern.json
```

## Nghiệm thu

Đoạn cận 72 khung thay đúng 72 khung của cảnh chính, không thay đổi âm thanh. Canh điểm vào theo câu từng ngôn ngữ. Đối chiếu SHA-256, số khung, tần số, mức đỉnh và SRT rời. Bản MKV dùng PCM cho máy thiếu bộ giải mã AAC. Các lệnh sau chạy tại gốc kho mã, thay đường dẫn bằng bản phim và phụ đề cùng tên.

```bash
.venv/bin/python scripts/checks/dub_review.py Orchard-vi.mkv --frames 7200 --cues 62 --width 1280
.venv/bin/python scripts/checks/dub_review.py Picnic-en.mp4 --frames 1080 --cues 11
```

Kiểm tra tự động chưa đánh giá độ tự nhiên của thoại, mức độ lặp bố cục hoặc quyền thương mại của giọng thu.
