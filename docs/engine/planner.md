# Từ chỉ dẫn hành động đến Story

Agent chọn ý đồ diễn, bố trí ban đầu, đường kính an toàn, vai nói và thứ tự hành động. KAE tính đường, thời điểm, bước chân, góc máy, chuyển đạo cụ và mốc âm vị bằng thuật toán cục bộ. Đầu vào là JSON có kiểu dữ liệu xác định. Không có trình hiểu ngôn ngữ tự nhiên, mô hình học máy hay dịch vụ mạng trong quá trình này.

## Thử trong workspace mới

Cài KAE với nhóm opengl để xem nhanh. Câu thoại cần libespeak-ng1 và espeak-ng-data trên Debian. Kiểm tra video cần FFmpeg và FFprobe. Chép hai tệp workshop.json và errand.json từ examples vào workspace mới rồi chạy các lệnh dưới đây. Nếu đã đăng ký workshop đời trước, dùng workspace thử khác để không ghi đè kit cũ.

```sh
kae workspace init --json
kae capabilities --json
kae schema show plan --json
kae library add kit --json < workshop.json
kae schema validate plan --json < errand.json
kae story plan --asset workshop --json < errand.json
story=outputs/plans/apple-errand/story.json
kae story preview --clip main --width 1920 --json < "$story"
kae story review --clip main --width 1920 --json < "$story"
kae story stage --json < "$story"
```

Tệp events.json ghi lại các đoạn thời gian và điểm đường đi. story.json chứa các asset và action đã dùng ở định dạng Story v1. Nếu có thoại, giữ đường dẫn WAV tương đối tính từ workspace. Có thể sửa bản sao Story trước khi dựng. Dùng ID mới khi thay đổi đầu vào. Mỗi kế hoạch tạo một shot tên main, tối đa 480 khung ở 24 hình/giây. Tách cảnh dài thành nhiều kế hoạch. Không tự ghi đè thư mục kết quả.

## Hợp đồng chỉ dẫn

Đọc examples/errand.json để xem đủ trường. Các vị trí dùng mét và trục Z hướng lên.

| Trường | Cách dùng |
|---|---|
| actor, objects | Đặt tên vai chính và ánh xạ từng vai sang asset, position, size. Dùng obstacle cho vật cản tĩnh. |
| environment | Mỗi dòng khai báo prefix, asset, position, step, count và tùy chọn size, obstacle. Tên kết quả bắt đầu từ 1. Kiểm tra trùng tên. |
| walk_to | target là tên vai đích. stop là khoảng cách dừng từ tâm đích. speed tính bằng mét mỗi giây. Có thể ghi frames để thay thời lượng. |
| pick_up | target là tên đạo cụ chưa dùng, trong tầm ngang của tay. Chọn bên tay từ vị trí tương đối. |
| look_at | target là vai trong cảnh. Nhóm eye trên vai chính là bắt buộc. |
| give | object phải ở tay vai chính. to là người nhận ở gần, có nhóm tay phù hợp. |
| drop | object đang cầm rơi thẳng đứng đến floor theo gia tốc 9,81 m/s². restitution từ 0 đến 1. Dành đủ frames cho pha nảy. |
| say | text tối đa 500 ký tự. speaker mặc định là vai chính. language hỗ trợ en, en-us, vi, vi-vn-x-south và vi-vn-x-central. speed từ 80 đến 350 từ/phút. |
| camera | follow đi theo vai chính và đổi tiêu cự khi nhặt hoặc nói. wide lấy khung rộng theo hộp bao toàn bộ bố trí, kể cả nền. |

### Điều khiển và giới hạn

- Bản đầu tính [đường đi](motion-math.md) trên XY bằng Dijkstra quanh các hộp tĩnh nới theo radius, mặc định 0,37 m. Chọn radius theo bề ngang lớn nhất của vai và đồ đang cầm. Nếu điểm dừng lọt vào hộp đã nới, tăng stop. Không tự xoay thân theo tiếp tuyến, tránh vai đang di chuyển hay tìm đường trên lưới 3D. Có thể thêm [địa hình](acting-layers.md) trong bản Story.
- Các chân cần tag legL và legR. Với hip và các ID thighL, shinL, shoeL cùng bộ bên R, planner tạo mốc IK xen kẽ. Kit khác dùng preset bước theo nhóm. Tay dùng armL và armR. Các đốt ngón mang thêm nhóm fingerL hoặc fingerR để gập theo lúc nắm. Đây là điều khiển theo nhóm. Chưa giải riêng từng đốt theo bề mặt vật.
- Một vai giữ một đạo cụ trong một lượt. Chỉ vai chính chủ động nhặt, trao và thả. Không tái nhặt cùng vật trong Plan. Dùng grips trực tiếp trong Story nếu cần chỉ đạo chi tiết. Giới hạn với kiểm tra theo XY. Chuyển vật bằng nội suy tới điểm cầm, không tự giải lực ma sát bàn tay. Drop dùng sàn ngang đã khai báo riêng, không tự va với mọi vật trên đường rơi. Xem thêm xử lý hình cầu và hộp trong kae/render/physics.py.
- `Asset.soft` là ánh xạ từ ID mesh tới một xương kề. Dùng `kae character skin walker --asset workshop --json` với nhóm geometry. Xem [trọng số da](skin.md). Story preview vẫn dùng khối rời. Da mềm có hiệu lực khi phát GLB trong phần mềm hỗ trợ skin.
- [eSpeak NG](https://github.com/espeak-ng/espeak-ng) xuất WAV và sự kiện âm vị cùng lúc. KAE áp khẩu hình cho phần mouth của vai nói. Đây là giọng thử theo quy tắc. Không tự nhận dạng âm vị từ bản thu bất kỳ. Khi thay giọng, cần thay cả mốc thời gian và kiểm tra lại thoại.
- `story review` chỉ đọc bản xem trước đủ chiều dài cùng clip và width, đối chiếu mã băm Story, âm thanh và MP4 trước khi phân tích. Trường ok báo lệnh đã chạy, data.passed báo kết quả. Đọc data.issues để định vị sai thời lượng, tốc độ hình, độ phân giải, khung gần đen/trắng, ảnh gần như đứng yên từ một giây, sai lệch XY của chân IK trên 1 cm hoặc nhóm chân trượt trên 1 mm. Phép dò ảnh xám thu nhỏ có thể bỏ sót chuyển động nhỏ hoặc báo nhầm đoạn giữ hình có chủ ý. Người duyệt vẫn kiểm tra âm thanh, đường nhìn, xuyên vật và nhịp diễn.

## Tài nguyên mở

Các bản GLB gốc đi kèm đến từ Microsoft trong thư viện glTF Sample Assets của Khronos. [Avocado](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/Avocado/README.md) và [WaterBottle](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/WaterBottle/README.md) dùng CC0 1.0. Xem tệp JSON tương ứng để đối chiếu nguồn và SHA-256. Trong workspace có thư mục examples cùng Blender, chạy từng lệnh sau.

```sh
kae library import model --json < examples/Avocado.json
kae library import model --json < examples/WaterBottle.json
kae library search model --category prop --license CC0-1.0 --json
```

Hai mô hình dùng đường nhập model. Chúng chưa thể thay trực tiếp cho asset solid trong Plan. Bộ nhập lấy mẫu màu tại tâm tam giác và không lưu các kênh texture khác. Giữ GLB gốc nếu cần chất lượng vật liệu ban đầu.
