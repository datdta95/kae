# Khớp và biểu cảm trong KAE 0.4.1

KAE lấy mẫu các góc khớp trên CPU. Trình điều khiển Blender tạo một armature cho mỗi nhân vật có track tư thế. Đây là mô hình động học thuận với các bộ phận cứng. Chưa có biến dạng da theo trọng số, động học nghịch, tự bám chân xuống sàn hoặc phát hiện va chạm.

## Tác giả điều khiển gì?

Trong animation v2, thêm poses bên cạnh tracks và state_machines. Mỗi phần tử của poses điều khiển một object_id có kind là character trong cảnh. Hai đối tượng có thể dùng chung một nhân vật và có chuyển động riêng. Ví dụ một đoạn ngắn của track tư thế có dạng sau.

```json
{
  "object_id": "host",
  "keys": [
    {"frame": 1, "joints": {}},
    {"frame": 9, "joints": {"head": [0, -5, 0]}, "blink": 1},
    {"frame": 19, "joints": {"right_arm": [-8, -96, 0], "right_forearm": [-6, -63, 0]}, "smile": 1}
  ]
}
```

Mỗi nhân vật chỉ có một track tư thế. Keys phải tăng nghiêm ngặt từ frame 1 trở đi và nằm trong duration_frames. Mỗi key là một tư thế đầy đủ. Góc bị bỏ qua trở về 0, blink và smile mặc định bằng 0. Giữa hai key, mỗi kênh dùng trọng số 3t² − 2t³. Trước và sau các key, KAE giữ tư thế đầu hoặc cuối. Góc tính theo độ XYZ trong khoảng từ −180 đến 180 và nội suy trực tiếp. Không tự chọn đường ngắn qua biên ±180.

- Trục X âm là bên left của mô hình trung tính, trục X dương là right. Mặt nhìn về Y âm, Z hướng lên.
- torso xoay quanh hông. head và hai cánh tay đi theo torso. left_arm và right_arm xoay ở vai. left_forearm và right_forearm xoay ở khuỷu tay.
- left_leg và right_leg xoay ở hông, không nghiêng theo torso. left_shin và right_shin nối tiếp ở đầu gối. Toàn bộ xương nhận thêm biến đổi gốc từ tracks.
- Mỗi đoạn xương cần dài ít nhất 0,00001 m sau khi quy đổi sang số thực 32 bit của Blender. Một nhân vật tĩnh rất nhỏ có thể hợp lệ nhưng không tạo được bộ xương.
- blink và smile thuộc [0, 1]. Chớp mắt thu nhỏ chiều cao mắt và mống mắt. Khi cười, KAE kéo rộng miệng và nâng hai khóe bằng cách tính lại từ đỉnh gốc ở từng frame. Nếu mouth_width bằng null, nhân vật không có miệng để biến đổi.

## Phụ kiện và dữ liệu cũ

Thuộc tính attachment của một phụ kiện nhận một trong mười tên khớp hoặc left_eye, right_eye để chớp cùng mắt. Tọa độ phụ kiện vẫn tính bằng mét trong hệ của nhân vật ở tư thế gốc. Ví dụ tóc đi theo head, tay đi theo forearm, giày đi theo shin. Nếu bỏ qua attachment, phụ kiện đi theo gốc của nhân vật.

Việc gắn phụ kiện tham gia dấu nhận diện. Các tư thế và biểu cảm trong clip không thay đổi dấu này. Khi không có track tư thế, backend giữ nguyên cách dựng các bộ phận tĩnh của 0.4.0. Không dùng bản cũ để chỉnh sửa tệp chứa trường mới.

## Kiểm tra và bàn giao

- [Nhân vật](../../examples/wave-actor.json), [sân khấu](../../examples/wave-stage.json), [clip](../../examples/wave.json) và [camera](../../examples/wave-camera.json) được khai báo bằng JSON. Tất cả hình học dùng khối cơ bản. Không tải mô hình ngoài.
- Agent dùng [script](../../examples/wave.sh) hoặc các lệnh công khai add-character, add-scene, add-animation, sample và preview. KAE tính các khớp và dựng PNG. Người duyệt kiểm tra chuyển động ở các mốc nhắm mắt 9, vẫy tay 33, bật nhảy 68 và tiếp đất 81.
- Thử riêng trong kho bằng `blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/checks/blender_rig.py`. Phép thử dùng đối tượng cha tịnh tiến và thu phóng, kiểm tra vị trí tay sau hai phép xoay, rồi xác nhận khuôn mặt và bàn tay trở về trạng thái ban đầu.

## Nghiệm thu bản 0.4.1

Trên Debian 13, CPython 3.13 và Blender 4.5.15 LTS, cả hai lần chạy pytest đều đạt 191/191 trong kho mã và trong gói cài ngoại tuyến. Ruff kiểm tra 45 tệp. Kiểm tra SHA-256 đạt 24/24 tệp của gói. Mã nguồn Python trong wheel trùng với kho. Bài thử bằng Blender xác nhận góc xoay của xương cha và con được kết hợp đúng, mắt và miệng trở lại trạng thái gốc.

Khung hình 19 của clip hosted_greeting khi dựng lại bằng gói 0.4.1 có cùng giá trị RGB với kết quả 0.4.0. Khung hình 33 của clip wave từ lượt render cả chuỗi và từ bản cài độc lập ở cùng độ phân giải khác nhau tại 2 trong 230.400 điểm ảnh. Khi đối chiếu kết quả, dùng dữ liệu tư thế để kiểm tra tính xác định, không yêu cầu các tệp PNG trùng từng byte.

Gói cài chỉ xuất PNG bằng Cycles CPU. Để tái tạo bản xem MP4 từ thư mục khung hình đã kiểm tra, nhóm phát triển dùng FFmpeg riêng với các bộ lọc số thông thường. Lệnh dưới đây chạy trong thư mục có frame-0001.png đến frame-0120.png.

```bash
ffmpeg -framerate 24 -start_number 1 -i frame-%04d.png -frames:v 120 \
  -vf 'format=yuv444p,median=radius=1:radiusV=1,bilateral=sigmaS=2:sigmaR=0.125,hqdn3d=3:3:0.1:0.1,unsharp=5:5:0.65' \
  -c:v libx264 -pix_fmt yuv420p -crf 16 -movflags +faststart ada-wave.mp4
```

Lượt dựng demo bị ngắt sau ảnh 116. Đã kiểm tra các ảnh còn lại trong thư mục tạm và dựng riêng khung 117–120 bằng --frame. Cả 120 ảnh vượt qua kiểm tra PNG trước khi ghép. ffprobe xác nhận H.264, 640×360, 24 FPS và đúng 5 giây. Tư thế đầu và cuối giống nhau, giá trị RGB khác ở 3 điểm ảnh. Đây là lần khôi phục thủ công, chưa có chức năng tự tiếp tục render.
