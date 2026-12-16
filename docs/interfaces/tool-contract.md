# Hợp đồng CLI cho Kinetic Animation Engine (KAE) — Animation, Blender và mô hình 1.0.0rc1

[Hợp đồng story stage, library add kit và film render](../engine/story.md).

[Chọn thiết bị Cycles cho project preview và project movie](../engine/cycles.md).

[Hợp đồng direction compile và ví dụ bảy hành động](../engine/direction-json.md)

Hợp đồng phiên bản 1. Phiên bản 0.4 bổ sung clip, lấy mẫu và preview bằng Blender. Core chạy cục bộ trên CPU. Workbench dùng môi trường đồ họa cục bộ. Yêu cầu loại trừ AI, ML, mạng nơ-ron, mô hình sinh và dịch vụ AI đám mây áp dụng cho toàn bộ sản phẩm. [Đặc tả kỹ thuật, mục 1.2, 4 và 11](../../writing-block.md)

## Phạm vi dữ liệu dùng chung

Hoạt hình thiếu nhi là ứng dụng đầu tiên theo mục 1.1 của đặc tả gốc. Các thể loại hoạt hình dùng chung hợp đồng Core. Khán giả, độ tuổi, mục tiêu giáo dục, phong cách và thời lượng thuộc về dự án. Schema chung không bắt buộc các trường này, không tự gán nhóm tuổi 3–6 và không đòi hỏi phải có nhân vật hoặc lời thoại. Quy tắc kiểm tra đường dẫn, ID, cấu hình và các định nghĩa được tham chiếu áp dụng cho mọi dự án.

**Kiểm thử nghiệm thu đề xuất.** Tạo và nạp lại hai dự án độc lập, một phim thiếu nhi và một phim mô tả chuyển động cơ học không có nhân vật, lời thoại hay độ tuổi. Cả hai phải qua cùng lệnh kiểm tra nếu dữ liệu hợp lệ. Thử một tham chiếu vượt thư mục gốc trong từng dự án và xác nhận cả hai đều bị từ chối.

## Ai thực hiện thao tác nào?

| Bên thực hiện | Phạm vi và ví dụ |
|---|---|
| Người dùng, script hoặc agent vận hành bên ngoài KAE | Đọc đặc tả và schema, soạn nháp dữ liệu JSON, so sánh thay đổi, giải thích lỗi. Ví dụ, sửa kiểu dữ liệu của một trường trong bản nháp theo schema đã công bố. |
| Công cụ KAE | Tạo cấu trúc dự án, cấp định danh, quản lý metadata, nạp cấu hình và kết luận dữ liệu có hợp lệ hay không. Bên gọi phải dùng công cụ cho các thao tác này. Ghi thẳng SQLite hoặc tự cấp ID làm mất các bảo đảm của Project Manager. |
| Người phụ trách nội dung | Chọn kịch bản, duyệt quyền sử dụng tài sản và quyết định chấp nhận bản sản xuất. Kết quả kiểm tra schema chỉ chứng minh dữ liệu đáp ứng các quy tắc kỹ thuật đã công bố. |

Một người hoặc shell script có thể thực hiện toàn bộ chuỗi lệnh. Agent bên ngoài cũng dùng chính giao diện này. KAE chạy độc lập và không nhúng agent vào sản phẩm.

## Gọi công cụ

Chạy từ thư mục gốc của workspace KAE. Trong ví dụ, `demo` là tên thư mục con trực tiếp trong `projects/`. Project Manager cấp ID ổn định khi tạo và trả lại cùng ID khi nạp. Tên dự án không được chứa thành phần đường dẫn. Khi mở tệp dự án, Core phải kiểm tra đường dẫn đã phân giải vẫn nằm trong thư mục gốc của dự án, kể cả khi có liên kết tượng trưng. JSON dự án luôn được xử lý như dữ liệu.

| Lệnh | Dữ liệu đọc hoặc ghi | Kết quả chính trong `data` |
|---|---|---|
| `kae capabilities --json` | Đọc danh sách tính năng mà bản cài thực sự hỗ trợ | `core_version` và `commands` chứa tên lệnh, ví dụ `"project validate"`. Bên gọi kiểm tra danh sách này trước khi lập chuỗi thao tác. |
| `kae workspace init --json` | **Ghi.** Tạo config/defaults.json và config/engine.json trong thư mục hiện hành nếu config chưa tồn tại | `path` là `config`. Nếu đường dẫn đã tồn tại, trả mã 4 và giữ nguyên dữ liệu. |
| `kae schema validate TYPE --json` | Đọc tài liệu JSON hoàn chỉnh qua stdin, kiểm tra cấu trúc và kiểu dữ liệu | `schema_version` và `valid: true` khi hợp lệ. Lỗi chỉ rõ nguồn stdin và vị trí nếu có. |
| `kae schema show TYPE --json` | Đọc định nghĩa của bản cài | `schema_version` và `schema` là tài liệu JSON Schema dùng được để soạn và đối chiếu dữ liệu. |
| `kae config validate --json` | Đọc mặc định và `config/engine.json` của workspace | `valid: true` nếu cấu hình sau khi áp dụng thiết lập engine hợp lệ. |
| `kae project create demo --json` | **Ghi.** Tạo `projects/demo/`, `episode.json`, cấu trúc dự án và metadata qua Project Manager | `project_id`, `name`, `path`. Tên đã tồn tại gây lỗi xung đột và dữ liệu hiện có được giữ nguyên. |
| `kae project info demo --json` | Nạp metadata kể cả khi tệp tham chiếu bị thiếu. Dùng validate để kiểm tra toàn bộ dự án | `project_id`, `name`, `path` của dự án cùng toàn bộ metadata, gồm revision. Dùng để đối chiếu trước khi sửa. |
| `kae project validate demo --json` | Kiểm tra cấu trúc, metadata, đường dẫn, cấu hình có ghi đè của dự án và các định nghĩa cảnh, nhân vật, hoạt ảnh mà dự án tham chiếu | `project_id` và `valid: true` khi đạt. Khi lỗi, trả vị trí cần sửa. |
| `kae project update demo --id UUID --revision 1 --json` | **Ghi.** Đọc một đối tượng JSON từ stdin theo [hợp đồng dữ liệu](data-contract.md). Kiểm tra toàn bộ kết quả trước khi lưu. | Metadata mới và revision tăng một. ID hoặc revision khác dữ liệu trên đĩa gây lỗi CONFLICT. |
| `kae project add-character demo --id UUID --revision 1 --json` | **Ghi.** Nhận Character DNA v2 từ stdin | Metadata mới, đường dẫn mới trong characters và revision tăng một. |
| `kae project add-scene demo --id UUID --revision 2 --json` | **Ghi.** Nhận cảnh v2 qua stdin sau khi đăng ký các nhân vật được dùng | Metadata mới, đường dẫn mới trong scenes và revision tăng một. |
| `kae project mesh demo --scene hosted --json` | Đọc dự án và tạo lưới cho cảnh v2 trong bộ nhớ | project_id, revision, scene_id và meshes. Mỗi phần tử gồm object_id, vertices, faces, material. Bộ phận nhân vật có thêm character_id và part_id. |
| `kae project add-animation demo --id UUID --revision 3 --json` | **Ghi.** Nhận clip v2 qua stdin sau khi đã thêm cảnh | Metadata và revision mới, animations tham chiếu tệp trong assets/. |
| `kae project sample demo --clip hosted_greeting --frame 19 --json` | Đọc clip và lấy mẫu | number, transforms, states, poses, project_id, revision, clip và scene_id. |
| `kae project preview demo --clip hosted_greeting --json` | Nhận cấu hình preview qua stdin. Thêm `--frame 19` nếu chỉ cần một ảnh. | path, frames, fps, resolution và các định danh như lệnh sample. |
| `kae project movie demo --clip hosted_greeting --json` | Đọc schema movie từ stdin, xuất cả clip, không nhận --frame. | path trỏ tới tệp MP4, frames, fps, resolution và các định danh như lệnh sample. |

Từ 0.4.1, project sample trả thêm poses. Mỗi khóa là ID đối tượng nhân vật trong cảnh. Giá trị gồm joints, blink và smile theo [quy ước tư thế](../engine/rig.md). Clip không có track tư thế trả đối tượng poses rỗng. Lệnh project mesh vẫn trả hình học ở tư thế tĩnh và không lấy mẫu theo thời gian.

Ba lệnh thêm dùng cùng cơ chế chống ghi đè như project update. UUID là ID dự án. Dùng revision vừa đọc, số trong ví dụ chỉ minh họa. Lỗi trùng ID nội dung hoặc thiếu nhân vật trả mã 2. Nếu ID yêu cầu không thuộc danh sách cảnh v2 của dự án, project mesh trả mã 2 với pointer /scenes. Thiếu clip v2 trong dự án trả mã 2 với pointer /animations. Thiếu dự án hoặc lệnh blender trả mã 3.

Với scene, character và animation, schema show mặc định trả v1 để giữ tương thích. Thêm `--schema-version 2` để lấy schema v2. Schema validate tự phát hiện phiên bản trong dữ liệu hoặc kiểm tra phiên bản được chỉ định. Khi kiểm tra Character DNA v2 thành công, data có identity_signature. Xem [hướng dẫn Phase 2](../engine/phase-2.md).

Thay TYPE bằng `config`, `project`, `scene`, `character`, `animation`, `action`, `expression`, `performance`, `motion`, `model-import`, `model`, `movie`, `timeline`, `episode` hoặc `preview`. Ví dụ `kae schema show project --json`. Hai lệnh schema chạy trong thư mục trống. Với config, cung cấp đủ log_level và seed. Với project, cung cấp nội dung episode.json đầy đủ. Kiểm tra schema không mở tệp tham chiếu, kiểm tra quyền ghi hoặc thay thế project validate.

Các lệnh ngoài workspace init, project create, project update, project add-scene, project add-character và project add-animation giữ nguyên JSON của dự án và cấu hình. Lệnh project validate cập nhật chỉ mục SQLite và ghi nhật ký. Nếu chỉ mục không ghi được, kết quả có data.warnings. Không gửi lại bản sửa đã lưu. Cấu hình được áp dụng từ mặc định đến engine rồi đến ghi đè của dự án. Core phải báo lỗi khi tệp bắt buộc bị thiếu. Sau khi lệnh tạo bị gián đoạn, dùng `project info` và `project validate` để xác định trạng thái trước khi thử lại.

## Kết quả, lỗi và tương thích

Bỏ `--json` để đọc kết quả dạng văn bản trong terminal. Với `--json`, lệnh chạy không tương tác, ghi đúng một đối tượng JSON UTF-8 vào stdout và đưa nhật ký chẩn đoán sang stderr hoặc tệp log. Quy ước dùng `contract_version` cho phiên bản giao thức CLI, độc lập với phiên bản Core và phiên bản schema dữ liệu. Bên gọi chấp nhận trường bổ sung trong cùng phiên bản và xử lý theo `ok`, mã thoát và `error.code`.

Ví dụ kết quả của `project info demo`, mã thoát `0`

```json
{"contract_version":"1","ok":true,"data":{"project_id":"81e9cc36-a3dd-4e2f-9fe0-ce1151458589","name":"demo","path":"projects/demo","schema_version":1,"title":"demo","revision":1,"config":{},"scenes":[],"characters":[],"animations":[]}}
```

Ví dụ kết quả khi `project validate demo` gặp metadata sai kiểu, mã thoát `2`

```json
{"contract_version":"1","ok":false,"error":{"code":"VALIDATION_FAILED","message":"episode.json/name: name: Input should be a valid string","file":"episode.json","pointer":"/name"}}
```

`file` là đường dẫn tương đối trong phạm vi đang kiểm tra. `pointer` là JSON Pointer tới trường gây lỗi. Lỗi cú pháp JSON có thể dùng `line` và `column` thay cho `pointer`. Bên gọi hiển thị `message` cho người sửa. Mã thoát theo bảng dưới đây.

| Mã thoát | Ý nghĩa |
|---|---|
| `0` | Thành công, có `data`. |
| `1` | Lỗi nội bộ hoặc I/O, có `INTERNAL_ERROR`, `IO_ERROR` hoặc `RENDER_FAILED`. |
| `2` | Lệnh hoặc dữ liệu sai, có `USAGE_ERROR` hoặc `VALIDATION_FAILED`. |
| `3` | Thiếu dự án hoặc tài nguyên được yêu cầu, có `NOT_FOUND`. |
| `4` | Đã có config trả `WORKSPACE_EXISTS`. Tên dự án đã tồn tại trả `PROJECT_EXISTS`. Sai ID hoặc revision trả `CONFLICT`. |
| `5` | Phiên bản cài đặt chưa hỗ trợ thao tác được yêu cầu, có `UNSUPPORTED_OPERATION`. |

## Điều kiện bàn giao

1. **Trước khi tạo**, đọc capabilities và schema, sau đó kiểm tra cấu hình workspace. Nếu thiếu lệnh cần dùng hoặc phiên bản hợp đồng chưa tương thích, bên gọi báo rõ chỗ thiếu và dừng tại bước đó.
2. **Sau khi tạo**, đọc lại dự án để đối chiếu ID và đường dẫn. Chỉ bàn giao dữ liệu đã qua `project validate`. Nếu lỗi, Agent giữ kết quả và đề xuất bản sửa. Ví dụ, người quản lý dự án sửa trường `name` thành chuỗi rồi chạy lại. Dùng project update cho metadata còn đọc được. Nếu JSON trên đĩa đã hỏng, chuyển người quản lý khôi phục bản hợp lệ trước khi cập nhật.
3. **Khi nghiệm thu CLI**, chạy chuỗi trên trong workspace thử nghiệm cục bộ, thử tạo trùng tên và xác nhận ID, nội dung cũ còn nguyên. Thử thêm dữ liệu sai schema và đường dẫn vượt gốc. Đối chiếu stdout, stderr và mã thoát trên cả nhánh thành công và thất bại. Nghiệm thu toàn bộ Core vẫn theo mục 11 của đặc tả.

Giao diện nhập dự án (`project import`), âm thanh và xuất phim sản xuất đều ngoài hợp đồng 0.8. Khi một bước sản xuất cần các khả năng đó, ghi nhận phần thiếu và giữ bản bàn giao tại cổng đã đạt. Các bước duyệt nội dung, lựa chọn chế độ sản xuất và bàn giao về sau được mô tả trong [quy trình sản xuất](../production/production-workflow.md).

## Thư viện 0.5

Xem [hợp đồng thư viện và performance](../engine/library.md). Các lệnh mới dùng cùng quy ước JSON và mã thoát. Lệnh project use-character chỉ cần tham số dòng lệnh, project perform đọc kế hoạch qua stdin.

## Mô hình 0.7

Lệnh library import model đọc model-import từ stdin. Dùng library list model và library info model --asset ID để lấy thông tin và cảnh báo. Hình học chi tiết được truy vấn qua project mesh sau khi thêm cảnh. Schema validate scene giải quyết model_id từ thư viện cục bộ nếu thiếu bản sao trong models. Xem [hợp đồng nhập mô hình](../engine/models.md).

## Chuyển động xương 0.8

Lệnh project animate ghi animation v2 từ kế hoạch motion v1. Cần --id và --revision. Kết quả sources cho biết ID đích, dấu kiểm tra hình học và tệp, action, xương tương ứng, nguồn chuyển và các cảnh báo. Xem [quy trình và giới hạn](../engine/skeletal.md).

## Tìm kiếm và chuỗi 0.9

`library search KIND --json` trả count và entries. KIND là loại thư viện hoặc motion (action nhúng trong model). Tùy chọn --query so khớp mọi từ theo chuỗi con, không phân biệt hoa thường. Model và motion nhận --category, --license. Riêng motion nhận --asset MODEL_ID. Kết quả motion có model_id, action, license và source_sha256.

`schema show sequence`, `schema validate sequence` và `library add/list/info/search sequence` hỗ trợ sequence v1. Trong motion v1, binding chọn action hoặc sequence và có thể bật plant, ground. Với chuỗi, project sample trả thêm sequence và khi chồng đoạn có transition gồm from, weight. Xem [quy tắc và ví dụ](../engine/sequence.md).

## Thư viện cảnh và đạo diễn 0.10

`library add/list/info/search scene` nhận cảnh v2. `project use-scene NAME --asset ID --id UUID --revision N --json` sao chép cảnh đã lưu, yêu cầu mọi nhân vật đã có trong dự án. Kết quả sources có dấu SHA-256 của mục thư viện.

Preview và movie nhận camera_keys theo khung gốc. Scene v2 có studio tùy chọn. Pose và expression hỗ trợ mouth_open và mouth_round. Motion có thể kết hợp sequence với donor_id và donor_file. Đọc [hợp đồng chi tiết](../engine/direction.md) và dùng schema show cho từng loại JSON.

## Timeline 0.11

`schema show timeline` và `schema validate timeline` mô tả và xác thực timeline v1. Hai lệnh dưới đọc cùng JSON từ stdin, lấy một bản dữ liệu nhất quán theo revision của dự án, không sửa dự án.

- `project inspect-timeline NAME --json` kiểm tra clip, đạo cụ, tệp WAV và tính samples. Mỗi mẫu có frame, interactions và mouths theo ID đối tượng, với hai giá trị mở và tròn môi.
- `project timeline NAME --json` xuất MP4. Kết quả có project_id, revision, shots, frames, fps, resolution, dialogue, audio_tracks và path. Không tạo tệp đích nếu một cảnh hoặc bước trộn âm thanh thất bại.

Xem [đơn vị thời gian, giới hạn và ví dụ](../engine/timeline.md).

## Episode và Queue 0.12

Episode v1 có schema_version, id, name và timeline. Lệnh `episode add PROJECT` nhận JSON qua stdin, lưu phiên bản dựng độc lập với các tệp nguồn. Dùng `episode list` và `episode info ID` để tra cứu. ID đã dùng sẽ trả CONFLICT khi thêm lại.

`queue add EPISODE_ID` trả ID số. `queue list` trả entries và `queue info JOB_ID` trả lịch sử. `queue run [JOB_ID] [--limit N]` chạy một việc, N giới hạn số khung mới từ 1 đến 480. Đọc status trước khi dùng path. [Trạng thái, cách khôi phục và các giới hạn](../engine/queue.md).

## Bàn giao 0.13

`episode pack ID` xuất ZIP, trả path, sha256 và bytes. `queue report JOB` ghi JSON, `queue cache JOB` thống kê và `queue prune JOB` xóa checkpoint của việc đã xác minh. `queue run JOB --cache-mib N` nhận số nguyên dương. `film build` đọc JSON theo `schema show film` từ stdin, trả path, sha256, sources, frames, fps, duration_seconds và audio. Xem [hướng dẫn](../engine/delivery.md).

## Âm thanh 0.14

- Xem schema bằng `kae schema show audio-intake --json`, `kae schema show voice --json` và `kae schema show sound --json`. Các thao tác library add/list/info/search nhận voice và sound.
- `audio intake` nhận schema_version 1, file WAV tương đối, sha256 tùy chọn, start_frame, gain, loop và speech tùy chọn với actor, language, text, phonemes. Đầu ra có file, sha256, sample_rate, channels, duration_seconds, duration_frames, speech_window và cue dùng trong timeline.
- `audio preview voice --asset ID` và `audio preview sound --asset ID` nhận cùng dữ liệu, trả thêm profile và ghi WAV vào outputs. Dùng voice cho speech. Mỗi cấu hình nhận pitch_semitones từ -12 đến 12, tempo từ 0.5 đến 2, gain từ 0 đến 4 và processor thuộc ffmpeg, soundtouch hoặc rubberband. Tích hai gain không vượt 4. Không lặp hoặc tắt tiếng thoại.
- [Ví dụ và yêu cầu cài đặt](../engine/voice.md).

## Hình ảnh 0.15

Scene v2 nhận thêm thông số studio tùy chọn. Camera key và transform key nhận smoother. Pose track nhận face_curve. Speech trong timeline nhận smooth_levels. Các giá trị mặc định giữ cách lấy mẫu cũ. [Tham số và ví dụ](../engine/quality.md).

## Hiệu năng 0.16

Scene v2 có thể đặt studio.performance thành fast để duyệt phim Workbench. `queue run JOB --reuse-from SOURCE` cho phép lấy khung hình tương thích từ một việc khác đã hoàn thành. Khi có lịch sử dùng lại, trường reuse trong job là mảng các mục attempt, source, frames. Xem [giới hạn và ví dụ](../engine/performance.md).

## Kiểm tra AAC từ 1.0.0rc1

Film build kiểm tra chuỗi mốc AAC của MP4 do KAE xuất. Các gói dài 1.024 mẫu, trừ gói cuối có thể ngắn hơn. Khi gặp khoảng trống hoặc mốc không liên tục, lệnh trả RENDER_FAILED và không phát hành phim. Xem [bài nghiệm thu](../engine/acceptance-1.0.md).

## Lệnh bổ sung cho kit và bản xem thử

| Lệnh | Đầu vào | Kết quả |
|---|---|---|
| `character build NAME --asset KIT [--union]` | Một asset trong kit đã đăng ký | GLB tĩnh, mã băm, số byte, rigged bằng false |
| `character presets [NAME --asset KIT]` | Toàn bộ hoặc theo nhân vật | fps, tên preset, số khung, nhóm và cờ biểu cảm |
| `character skin NAME --asset KIT` | Nhân vật ghép khối, tối đa 256 phần | GLB có xương, số xương, clips, đường dẫn, mã băm và số byte. Xem [hướng dẫn](../engine/presets.md) |
| `character rig TEMPLATE` | cat, bird, horse, wolf hoặc shark | Tệp Blender metarig, tên mẫu và số xương |
| `story preview --clip SHOT [--asset KIT] [--frame N] [--limit COUNT] [--width W]` | Story hoặc Script trên stdin | MP4 EGL, tên thiết bị, kích thước, khung, âm thanh và số cue |
| `story assemble [--asset KIT]` | Cùng Story hoặc Script và toàn bộ preview Full HD | Phim đã ghép và phụ đề rời khi có thoại |

Xem [hợp đồng cửa sổ, cài đặt và giới hạn](../engine/opengl.md). Dùng `--json` như các lệnh khác. Không thay schema Core. Các phụ thuộc tùy chọn chỉ nạp khi gọi tính năng tương ứng.

## Điều khiển nhân vật trong cảnh

Kiểm tra trường controls với `kae schema show story --json`. Xem [IK, giữ chân và hướng nhìn](../engine/contact.md) cho story preview và story stage.

Xem [phối hợp chuyển động](../engine/acting-layers.md) cho floor, terrain, ground_anchor, grips, expressions và plays[].mix trong Story và Script.

## Lập kế hoạch và đánh giá cảnh

- `kae story plan --asset KIT --json` nhận Plan qua stdin và ghi Story vào outputs/plans/ID. Kết quả có path, shot, frames, soundtrack và events.
- `kae story review --clip SHOT --width 1920 --json` nhận Story đầy đủ qua stdin. Đọc data.passed và data.issues. Xem [Planner](../engine/planner.md) về các ngưỡng và giới hạn.

## Tạo dàn vai

Xem schema bằng `kae schema show cast --json`. Lệnh `kae character create --asset workshop --json <cast.json` đọc kit đã đăng ký và tạo `outputs/kits/<id>.json`. Đăng ký kết quả bằng `kae library add kit --json` qua stdin trước khi dùng cho Plan. Xem [quy trình Studio](../engine/studio.md).
