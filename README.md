# Kinetic Animation Engine 1.0.0rc1

[Dựng theo shot, thư viện dùng chung và xuất phim qua CLI](docs/engine/story.md).

[Chọn CPU hoặc CUDA cho Blender Cycles và đo cùng khung hình](docs/engine/cycles.md).

[Chỉ đạo bằng JSON](docs/engine/direction-json.md) hỗ trợ đi, chạy, nhảy, theo dõi mục tiêu, nhặt, trao và nhận vật.

KAE tạo cảnh, nhân vật và chuyển động từ JSON. Core và lệnh lấy mẫu chạy cục bộ bằng CPU, không yêu cầu Blender, GPU, AI hoặc dịch vụ mạng. Lệnh dựng ảnh cần Blender. Bản 1.0.0rc1 xuất PNG hoặc MP4 Full HD 24 fps với âm thanh tùy chọn. Lệnh movie hỗ trợ Blender Workbench hoặc Cycles và FFmpeg có libx264.

[Tiến độ so với đặc tả và nghiệm thu 1.0](docs/engine/roadmap.md).

**Phim mẫu trong kho nguồn** [Đưa sao về trời](examples/moon/README.md) dùng hai nhân vật có thể đổi màu và vị trí, chuyển động mỏ theo âm lượng WAV và ba góc máy trong một bối cảnh.

[Một giọt nước](examples/drop/README.md) dùng lại hai nhân vật trong ba bối cảnh. Mỗi nhân vật có lịch riêng cho hướng nhìn, vị trí, góc cánh và biểu cảm.

**Ứng viên 1.0** [Nghiệm thu ghép phim 5 phút, kiểm tra từng khung và đồng bộ AAC](docs/engine/acceptance-1.0.md).

**Từ 0.16** [Chế độ duyệt nhanh và dùng lại ảnh đã dựng](docs/engine/performance.md).

**Từ 0.15** [Ánh sáng, chuyển động, biểu cảm và hai ví dụ nghiệm thu](docs/engine/quality.md).

**Từ 0.14** [Nhập WAV, nghe thử 10 cấu hình giọng và dựng hội thoại tiếng Việt](docs/engine/voice.md).

**Từ 0.13** [Gói tập, mốc âm vị, nhật ký, cache và ghép phim](docs/engine/delivery.md).

**Từ 0.12** [Chuyển động liên tục, va chạm, tập phim và hàng đợi](docs/engine/queue.md). Trong workspace mới chạy `bash examples/bounce.sh bounce` rồi `kae queue run --json`.

**Từ 0.11** [Ghép cảnh, trộn WAV, đồng bộ khẩu hình và cầm đạo cụ](docs/engine/timeline.md). Chạy `bash examples/ball.sh cinema` trong workspace đã khởi tạo.

**Từ 0.10** [Điều khiển camera, khẩu hình, thư viện cảnh và chuyển chuỗi động tác](docs/engine/direction.md). Chạy `bash examples/parade.sh show` để dựng phim hoặc `bash examples/relay.sh relay` để kiểm tra chuyển động giữa hai bộ xương.

**Từ 0.9** [Tìm mô hình, ghép động tác và giữ chân trên nền](docs/engine/sequence.md). Chạy `bash examples/glade.sh glade` trong workspace đã khởi tạo để dựng cảnh hai nhân vật dùng chung một chuỗi.

**Từ 0.8** [Phát và chuyển động tác giữa hai bộ xương](docs/engine/skeletal.md) bằng `bash examples/festival.sh chorus`.

**Từ 0.7** [Nhập GLB và FBX](docs/engine/models.md) và dựng cảnh mẫu bằng `bash examples/meadow.sh visitors` sau khi cài đặt. [Nguồn tài nguyên](examples/ASSETS.md).

Xem [cách xuất MP4](docs/engine/offline.md#xuất-mp4-full-hd-từ-06) và [khảo sát GLB, FBX](docs/engine/import-study.md).

Xem [thư viện dùng chung 0.5](docs/engine/library.md) và [cách chạy cảnh ba nhân vật](docs/engine/offline.md#thư-viện-nhân-vật-và-chuyển-động-05).


## Cài đặt trên Debian 13

Chạy từ thư mục chứa pyproject.toml và config/. Cần Python 3.13 với venv và SQLite. Nếu Debian thiếu venv, cài gói python3-venv trước.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pip check
kae --version
kae capabilities --json
```

Để chỉ cài runtime, dùng `python -m pip install .`. Khi đã có đủ wheel cục bộ, thêm `--no-index --find-links=/path/to/wheels` vào lệnh pip install. Pydantic 2.12.5 dùng cho runtime. Bộ kiểm tra dùng pytest 9 và Ruff 0.15.9.

## Xem Ada vẫy tay

Kích hoạt venv và kiểm tra Blender có trong PATH. Dùng tên dự án mới cho lệnh đầu tiên. Ba lệnh sau dùng lại dự án đó.

```bash
bash examples/wave.sh ada_wave 33
kae project sample ada_wave --clip wave --frame 33 --json
kae project preview ada_wave --clip wave --frame 33 --json < examples/portrait.json
kae project preview ada_wave --clip wave --json < examples/wave-camera.json
```

Khung hình 33 cho thấy tư thế vẫy tay. Thử khung 9 để kiểm tra chớp mắt hoặc 68 để xem pha bật nhảy. Mỗi lần dựng tạo một thư mục mới trong outputs/. Bản 720p sử dụng 32 mẫu mỗi điểm ảnh, bản chuyển động 640×360 sử dụng 10 mẫu. Xem [quy ước khớp và biểu cảm](docs/engine/rig.md).

## Xem chuyển động toàn thân của bản 0.4.0

Sau khi kích hoạt môi trường, kiểm tra Blender và tạo dự án mới với một ảnh thử. Lệnh thứ ba lấy mẫu chuyển động, lệnh cuối dựng 120 ảnh trong 5 giây nội dung ở tốc độ 24 FPS. Thời gian render thực tế phụ thuộc máy.

```bash
blender --version
bash examples/preview.sh ada_preview 19
kae project sample ada_preview --clip hosted_greeting --frame 19 --json
kae project preview ada_preview --clip hosted_greeting --json < examples/preview.json
```

Kết quả ở data.path trong thư mục outputs/. [Hướng dẫn Phase 3](docs/engine/phase-3.md) giải thích clip, camera, ánh sáng và cách chạy lại.

## Dựng cảnh mẫu bằng CLI

Sau khi kích hoạt môi trường, chạy từ thư mục kho mã. Script tạo dự án mới và gửi tiến độ tới stderr. Lệnh cuối đếm các lưới đã tạo.

```bash
bash examples/demo.sh ada_demo > ada-mesh.json
python -c 'import json; print(len(json.load(open("ada-mesh.json"))["data"]["meshes"]))'
```

Ví dụ tạo 15 lưới gồm 12 bộ phận của Ada, bàn, khối trụ và bóng. Để xuất lại dữ liệu, dùng `kae project mesh ada_demo --scene hosted --json`. Có thể đặt tên dự án khác khi chạy lại script. [Hướng dẫn Phase 2](docs/engine/phase-2.md) mô tả quy ước hình học và lệnh nhập từng loại dữ liệu.

## Chạy thử Core

Mỗi lệnh lấy thư mục hiện hành làm workspace. Trong thư mục mới chưa có config/, chạy `kae workspace init --json` một lần. Nếu đã có config/, lệnh trả mã 4 và giữ nguyên dữ liệu. Chỉ chạy create cho tên mới. Để tiếp tục dự án cũ, bắt đầu từ info.

```bash
kae config validate --json
kae schema show project --json
kae project create demo --json
kae project info demo --json
kae project validate demo --json
```

Ví dụ dưới đây giữ ID và revision từ cùng một lần đọc. Nếu có thay đổi trong lúc chuẩn bị bản sửa, lệnh dừng với mã 4. Đọc lại dự án và đối chiếu trước khi thử lại.

```bash
read -r id rev < <(kae project info demo --json | python -c 'import json,sys; d=json.load(sys.stdin)["data"]; print(d["project_id"],d["revision"])')
printf '%s\n' '{"title":"Chuyển động bánh răng","config":{"seed":42}}' |
  kae project update demo --id "$id" --revision "$rev" --json
python -m kae project validate demo --json
```

Dữ liệu nằm trong projects/demo/. Khi kiểm tra dự án, Core cập nhật chỉ mục projects/.catalog.sqlite3 và chạy vòng đời engine. Nhật ký gửi tới stderr và logs/kae.log. Đầu ra JSON trên stdout dành cho script. Lưu bản sao dự án riêng vì projects/ bị loại khỏi Git.

## Kiểm tra bản nháp trước khi lưu

```bash
kae schema show scene --json
printf '%s\n' '{"schema_version":1,"id":"gear","name":"Bánh răng"}' |
  kae schema validate scene --json
```

Thay scene bằng character, animation, config hoặc project để chọn loại dữ liệu. Lệnh kiểm tra một tài liệu hoàn chỉnh qua stdin, không tạo tệp. Dùng project validate để kiểm tra tham chiếu sau khi lưu.

## Kiểm thử

```bash
python -m pytest -q
ruff check kae tests
ruff format --check kae tests
```

Test dùng workspace tạm. Các test CLI gọi package đã cài từ ngoài thư mục mã nguồn.

## Tài liệu

- [Đặc tả và điều kiện nghiệm thu](writing-block.md)
- [Kiến trúc](docs/engine/architecture-decisions.md) và [quy trình phát triển](docs/engine/development-workflow.md)
- [Hợp đồng dữ liệu](docs/interfaces/data-contract.md) và [CLI](docs/interfaces/tool-contract.md)
- [Phân công sản xuất và giới hạn của Agent](docs/production/production-workflow.md)
- [Báo cáo nghiệm thu 0.2.1](docs/engine/acceptance-0.2.md)

## Gói runtime ngoại tuyến

Trên Debian 13 x86_64 với CPython 3.13 và pip cho python3, chạy `bash scripts/bundle-runtime.sh /path/to/wheels` từ kho mã. Thư mục wheel cần có setuptools tương thích với pyproject.toml, Pydantic 2.12.5 và các phụ thuộc runtime tương ứng. Script tạo cấu hình mặc định riêng, không sao chép tùy chỉnh từ workspace. Giải nén tệp .tar.gz trong dist/ vào thư mục mới rồi làm theo [hướng dẫn ngoại tuyến](docs/engine/offline.md).

## Dựng nhanh và xuất nhân vật

Cài tùy chọn bằng `.venv/bin/python -m pip install -e '.[opengl,geometry]'`. Thử [bộ chín con vật và lệnh dựng video](docs/engine/opengl.md) trong workspace riêng. Dùng [Character Builder](docs/engine/character-builder.md) cho GLB tĩnh và [Rigify](docs/engine/rigify.md) cho bộ xương mẫu. Core và backend Blender cũ vẫn hoạt động độc lập với các thư viện tùy chọn này.

Dùng [động tác và biểu cảm](docs/engine/presets.md) cho nhân vật ghép khối. Lệnh `character presets` liệt kê động tác phù hợp. Lệnh `character skin` xuất GLB có xương và clip. Thử với `examples/animals-acting.json`.

## Điều khiển nhân vật trong cảnh

[Điều khiển IK, giữ chân và hướng nhìn](docs/engine/contact.md) dùng chung cho Story và Script. Thử hai tỷ lệ cơ thể trong `examples/contact.json`.

## Dàn động tác và trao đạo cụ

Xem [hướng dẫn và lệnh chạy mẫu](docs/engine/acting-layers.md). Dùng kit `examples/workshop.json` với `examples/climb.json` để thử bước trên dốc và `examples/exchange.json` để thử chuyển tay. Bộ 23 skill cho agent nằm trong [thư mục skill của kho](.agents/skills). Các skill nằm ngoài gói cài đặt engine.

## Lập kế hoạch hành động và kiểm tra video

Chạy `kae story plan --asset workshop --json < examples/errand.json` sau khi đăng ký kit workshop mới. Đọc [quy trình từ Plan đến Story](docs/engine/planner.md) để dựng thử, kiểm tra video và nhập đạo cụ CC0. Dữ liệu agent và engine trao đổi qua CLI.

## Dựng thử Studio

[Xem quy trình tạo dàn vai, dựng hội thoại và kiểm tra va chạm](docs/engine/studio.md).

[Xem cảnh dã ngoại ba đoạn với dàn vai thú và hai bản thoại](docs/engine/picnic.md).

[Dựng lại bản Cinema, so sánh hiệu năng và kiểm tra hai bản lồng tiếng](docs/engine/cinema.md).

[Dựng tập phim 5 phút từ bản thu ngoài và cảnh ngắn](docs/engine/harvest.md).
