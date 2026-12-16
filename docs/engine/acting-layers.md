# Phối hợp chuyển động và tương tác trong Story

Dùng các trường tùy chọn trong Story v1 hoặc Script v1 kết hợp Kit. KAE cũ kiểm tra schema nghiêm ngặt nên cần bản hỗ trợ các trường này để mở cảnh mới. Các cảnh cũ không cần đổi dữ liệu. Chỉ dẫn cho agent được quản lý trong `.agents/skills/kae-*` ở gốc kho. Engine tính chuyển động cục bộ bằng công thức hình học, không gọi agent hay dịch vụ mạng.

## Chạy mẫu

Trong một workspace mới có bản sao của workshop.json, climb.json và exchange.json từ examples, dùng bản cài có nhóm phụ thuộc opengl.

```sh
kae workspace init --json
kae capabilities --json
kae schema show story --json
kae library add kit --json <workshop.json
kae story preview --asset workshop --clip slope --width 1920 --json <climb.json
kae story preview --asset workshop --clip gift --width 1920 --json <exchange.json
kae story stage --asset workshop --json <exchange.json
```

Kit workshop có hai nhân vật walker và scout, quả táo ghép ba phần, cây và sàn nghiêng. Có thể dùng lại từng asset, vật liệu và action từ kit trong Script khác. Bản climb kiểm tra chân trụ và chuyển trọng tâm. Bản exchange kiểm tra mắt, má, tay, trao quả và thay đổi hướng nhìn. Các cảnh mẫu không kèm âm thanh.

## Chân trên mặt dốc

Chọn một trong hai cách ở cấp shot.

- `"floor":"deck"` lấy mặt trên của hộp duy nhất trong vai deck, gồm cả tỷ lệ và góc xoay. Hộp phải đứng yên, trục Z cục bộ hướng lên. Mặt toán học kéo dài vô hạn. Giữ nhân vật trong biên sàn nhìn thấy.
- `"terrain":{"origin":[0,0],"spacing":1,"heights":[[0,0.1],[0.1,0.2]]}` khai báo [lưới độ cao](terrain.md) độc lập với hình hiển thị. Dòng tăng theo Y, cột theo X. Ngoài biên dùng độ cao mép.

Đặt `ground_anchor` của vai thành ID phần hông. Tọa độ Z theo đường đi của thân cộng thêm độ cao nền tại phần này. Với [limbs và plants](contact.md), các mốc chân dùng XY thế giới. Z của goal là độ nhấc đế so với nền. Đặt về 0 để chạm đất. Bộ giải đặt hướng đế IK theo pháp tuyến thay cho góc chân tự đặt trên địa hình. Khi dùng plants, góc chân vẫn lấy từ chuyển động đã khai báo. KAE tính khoảng hở từ các đỉnh khối và các nút lưới nằm dưới các tam giác của khối. Đây là phép lấy mẫu, có thể bỏ sót cực trị giữa các điểm trên lưới cong. Khớp quá tầm có thể làm chân rời điểm mong muốn. Agent chọn mốc bước, trạng thái tiếp xúc, hướng gập và độ cao hông. KAE chưa tự lập đường đi hoặc phát hiện mọi vật cản.

## Lớp chuyển động

```json
{"action":"kae-walk","start":1,"end":97,"repeat":4,
 "mix":{"layer":"swing","weight":0.83,"mask":["armL","armR"],"fade_in":5,"fade_out":5}}
```

Các giá trị fade tính theo khung, tổng không vượt end trừ start. Các play có mix chỉ tác động trong khoảng đã khai báo. Dùng cùng layer cho hai động tác thay thế nhau, đặt fade_out của động tác trước và fade_in của động tác sau bằng số khoảng khung giao nhau. KAE chuyển êm theo đường cong bậc năm, chuẩn hóa khi tổng trọng số trên 1 và giữ phần còn lại của tư thế nghỉ khi dưới 1. Tên nhóm trong mask phân biệt hoa thường. Khớp ít nhất một nhóm, đồng thời phải phù hợp nhóm của action. Các lớp khác nhau cộng vị trí và góc Euler, nhân tỷ lệ. Giữ góc cùng nhánh khi đi qua ±180°. Các action cũ không có mix vẫn giữ tư thế biên.

Gắn armL, armR, legL, legR cho tay và chân tương ứng. Khi đi hoặc chạy, tay vung ngược chân cùng bên, đầu dịch nhẹ và đuôi lắc theo pha. Khi IK kiểm soát chân, dùng mask giới hạn preset vào tay như trong climb. Dùng plays riêng cho đường đi của hông.

## Biểu cảm và khẩu hình

```json
{"start":4,"end":34,"ease":6,"brow":0.6,"frown":0.2,"gaze_x":-0.5,
 "gaze_z":0.25,"smile":0.6,"open_jaw":0.3}
```

Thêm mục vào `expressions` của vai. Các giá trị từ −1 đến 1, riêng open_jaw từ 0 đến 1. Mày dùng browL và browR, đồng tử dùng pupil cùng eye, má dùng cheek, hàm dùng jaw. Đặt mouth của asset cho phần phát âm. Các tín hiệu chồng nhau theo thứ tự khai báo. Áp biểu cảm sau chuyển động cơ thể, trước khẩu hình và hướng nhìn. Kiểm tra hình khi chớp mắt và nói cùng lúc. Các điều khiển dịch, xoay hoặc co giãn từng khối riêng, không mô phỏng mô mềm.

## Nhặt, giữ, trao và thả

```json
{"grips": [
  {"actor":"left","part":"armR","prop":"gift","start":1,"end":42,"offset":[0.055,-0.27,0.21]},
  {"actor":"right","part":"armL","prop":"gift","start":43,"end":96,"offset":[-0.055,-0.27,0.21],"approach":11}
]}
```

Đặt mảng grips trên shot. Gốc của đạo cụ đi theo điểm offset trong hệ tọa độ phần cầm, nhân size của vai. Tính sau IK và hướng nhìn. Giá trị approach bằng 0 gắn ngay tại start. Giá trị dương nội suy từ vị trí ban đầu hoặc vị trí thả trước đến điểm cầm đang chuyển động. Khi nhặt, đặt tay sát đạo cụ trước khi gắn. Khi trao, hai khoảng không được chồng nhau, đặt tay người nhận ở gần tay người trao. Sau end gốc đạo cụ giữ tại điểm thả, kể cả khi dựng riêng đoạn sau. Hình dạng, hướng và các chuyển động cục bộ của đạo cụ được giữ nguyên. Tránh thêm dịch chuyển toàn đạo cụ khi đang cầm. Chưa hỗ trợ chuỗi đạo cụ cầm nhau, mô phỏng ngón tay, trọng lực hay va chạm tự do.

## Kiểm tra

Dùng `story preview --frame` với `--limit` để so đoạn cắt với bản đầy đủ. Đọc trường renderer để xác nhận thiết bị. [OpenGL](opengl.md) hỗ trợ độ nhám và độ kim loại gần đúng. Đường stage ghi track Animation v2. Các mốc gắn với cảnh không tự xuất thành clip độc lập trong GLB.

```sh
.venv/bin/python -m pytest -q tests/test_suite.py tests/test_gpu_material.py tests/test_terrain.py
```
