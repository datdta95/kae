# Dữ liệu dự án và phiên bản định nghĩa

KAE 0.4.1 hỗ trợ thêm poses trên clip v2 và attachment trên phụ kiện nhân vật v2. Xem [hợp đồng khớp](../engine/rig.md). Hai trường này là tùy chọn khi đọc dự án cũ. Bản 0.4.0 có schema nghiêm ngặt nên không dùng để đọc lại dữ liệu mới có các trường này.

KAE 0.4 bổ sung animation v2 và accessories tùy chọn cho character v2. Xem [hợp đồng clip](../engine/phase-3.md). Dùng project add-animation sau khi đã có cảnh tương ứng. Tệp cấu hình preview là đầu vào của một lần dựng ảnh, độc lập với episode.json.

Từ KAE 0.3, episode.json vẫn dùng v1. Scene và character có thể dùng v1 hoặc [v2](../engine/phase-2.md). Agent nhập v2 qua project add-character và project add-scene. Mỗi lệnh tạo tệp JSON mới, không thay định nghĩa đã có. ID duy nhất trong cùng loại trên cả hai phiên bản.

## Dữ liệu Core 0.2 và định nghĩa v1

Mỗi thư mục projects/NAME chứa episode.json và các thư mục scenes, characters, dialogue, assets. Tên thư mục dùng chữ ASCII, số, dấu gạch ngang hoặc gạch dưới. Tiêu đề hỗ trợ Unicode.

- JSON UTF-8. Mỗi tài liệu dự án, cảnh, nhân vật hoặc hoạt ảnh có schema_version bằng số nguyên 1. Cấu hình và bản sửa là tập giá trị ghi đè trong hợp đồng này.
- Project Manager cấp project_id dạng UUID và revision bắt đầu từ 1. Không sửa ID, name, revision hay schema_version qua bản sửa. Chuyển dự án giữa các workspace bằng cách giữ nguyên thư mục và tên.
- Bản sửa là đối tượng JSON chứa một hoặc nhiều trường title, config, scenes, characters, animations. Mỗi trường được gửi thay thế nguyên giá trị cũ, kể cả danh sách và config. Các trường bỏ qua giữ nguyên. Đọc schema bằng lệnh trong [hợp đồng CLI](tool-contract.md).
- Các danh sách chứa đường dẫn tương đối tới tệp JSON trong dự án. Định nghĩa cần id, name và schema_version, id duy nhất trong từng loại. Core kiểm tra dữ liệu, chưa xử lý chuyển động. Không chạy mã từ JSON.
- Cấu hình áp dụng lần lượt defaults.json, engine.json và config của dự án. Các khóa log_level và seed quy định mức log và seed số nguyên.
- Khi xung đột revision, đọc lại metadata và đối chiếu thay đổi trước khi thử lại. Lỗi kiểm tra xảy ra trước khi thay tệp. SQLite chỉ lưu chỉ mục cục bộ. Có thể phục hồi từng mục bằng cách kiểm tra lại dự án.

## Bàn giao tệp tham chiếu

Trong 0.2, `kae schema show project --json` mô tả episode.json. Dùng `kae schema show scene --json`, `kae schema show character --json` hoặc `kae schema show animation --json` để đọc hợp đồng ba trường tương ứng. Ví dụ tệp scenes/gear.json do người quản lý chuẩn bị trong thư mục dự án đã tạo.

```json
{"schema_version":1,"id":"gear","name":"Bánh răng"}
```

Sau khi người quản lý đặt tệp vào đúng vị trí, Agent đọc ID và revision bằng project info, rồi gửi bản sửa bên dưới qua stdin của project update. Ví dụ này giả định danh sách cảnh trước đó trống.

```json
{"scenes":["scenes/gear.json"]}
```

Agent chạy project validate để kiểm tra lại. Nếu tệp bị thiếu hoặc sai, người quản lý khôi phục tệp hoặc cho phép điều chỉnh danh sách. Agent sản xuất không tự ghi tệp ngoài CLI. Core 0.2 chưa có chức năng nhập tệp.

## Điều khiển nhân vật trong cảnh

Story và Script v1 có thêm trường tùy chọn `shots[].objects.<vai>.controls` gồm limbs, plants và looks. Xem [hệ tọa độ, ràng buộc và tương thích](../engine/contact.md).

Xem [phối hợp chuyển động](../engine/acting-layers.md) cho floor, terrain, ground_anchor, grips, expressions và plays[].mix trong Story và Script.

## Plan v1

Tra `kae schema show plan --json` và [định nghĩa hành động](../engine/planner.md). Plan xuất Story v1 với grip tùy chọn drop_floor theo cao độ tâm đạo cụ và bounce từ 0 đến 1. Asset có thể khai báo soft cho GLB hai trọng số. Các trường mới mặc định không xuất trên dữ liệu cũ.

## Studio

[Cast](../../examples/cast.json) khai báo các biến thể của kit. [Plan](../../examples/studio.json) hỗ trợ `studio`, `camera`, `score`, dáng đi và ngữ điệu. Trong Story, vai có thể dùng `gestures` và shot có thể khai báo [physics](../../examples/studio-impact.json). Xem [giới hạn và cách duyệt](../engine/studio.md).

Cast hỗ trợ `face` bằng `visor` (mặc định) hoặc `animal` theo [ví dụ dã ngoại](../engine/picnic.md). Khi bật Studio, `say.listener` chỉ định [vai nghe](../engine/acting-studio.md).

[Cinema](../engine/cinema.md) bổ sung `cinema` cho Plan và Take, `camera="coverage"`, `voices`, `score.birds`, `score.foley` và `accessory` cho thiết kế nhân vật. Các tùy chọn mới mặc định tắt.

[Đầu vào bản thu và môi trường](../engine/harvest.md) gồm `say.wav` của Plan, `daylight` của Take, nhóm `hover` và `rain`, cùng cờ `layered` của Cast.
