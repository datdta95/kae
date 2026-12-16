# Điều khiển khớp, tiếp đất và hướng nhìn trong Story

Các điều khiển nằm trong `shots[].objects.<vai>.controls` của Story hoặc Script. Agent xác định cấu tạo, vị trí đích, nhịp và giới hạn góc. KAE dùng CPU tính tư thế tuyệt đối sau actions, preset và khẩu hình rồi ghi vào các track của Animation v2. Cả `story preview` và `story stage` dùng trình biên dịch này. Các tệp cũ không khai báo controls giữ cách tính cũ. Không đưa các trường mới vào bản KAE chưa hỗ trợ chúng.

## Kiểm tra qua CLI

Dùng workspace thử mới, đặt bản sao examples/contact.json vào đó. Bản mẫu có hai vai dùng chung một asset với tỷ lệ 1 và 0,73. Chân trái giữ cố định. Chân phải nhấc lên, đặt xuống rồi thu về. Hai vai nhìn nhau rồi nhìn xuống. Cảnh thử dài 96 khung, 24 hình/giây.

```sh
kae workspace init --json
kae schema show story --json
kae schema validate story --json <contact.json
kae story preview --clip balance --width 1920 --json <contact.json
kae story stage --json <contact.json
```

## Chân có hai đoạn

Mỗi mục `limbs` điều khiển một chuỗi trong suốt cảnh. Tên bộ phận lấy từ chính asset. Ví dụ bên dưới dành cho chân trái của vai left.

```json
{
  "limbs": [{
    "anchor": "hip", "offset": [-0.235, 0, 0],
    "upper": "thighL", "lower": "shinL", "foot": "shoeL",
    "pole": [-1.235, -2, 0.6],
    "goals": [{"frame": 1, "position": [-1.235, 0, 0]}]
  }],
  "looks": [{"target": "right", "start": 1, "end": 46, "ease": 10}]
}
```

- Offset là khoảng cách từ tâm anchor trong hệ trục của anchor, nhân với size của vai. Hai đoạn dùng trục Z cục bộ dọc thân xương. Chiều dài lấy từ scale Z sau biến đổi. Khi dùng IK, tránh thêm action thay đổi chiều dài này. KAE đặt lại vị trí và góc hai đoạn cùng vị trí bàn chân.
- Pole là điểm trong không gian cảnh chỉ phía gập đầu gối. Mỗi goal cho tọa độ X, Y của tâm chân và cao độ Z của đáy chân. KAE tính độ cao từ các đỉnh thật của khối sau khi xoay, co giãn. Dùng mét và trục Z hướng lên. Đặt góc bàn chân bằng action nếu cần.
- Khung của goals tăng dần. Trước và sau dãy mốc, đích giữ ở đầu gần nhất. Giữa hai mốc, KAE nội suy êm với vận tốc bằng 0 ở biên. Lặp lại cùng đích để giữ chân, thêm mốc cao ở giữa để nhấc chân. Khi vượt tầm, [bộ giải IK](ik.md) đưa chân đến biên với được. Lúc này chân có thể rời mặt đất. Điều chỉnh độ cao hông hoặc đích nếu cần.
- Mỗi phần chỉ thuộc một chuỗi điều khiển đầu ra. Các chuỗi có thể chung anchor. Không dùng đầu ra chuỗi khác làm anchor.

## Mẫu có chân đơn hoặc nhóm nhiều khối

```json
{
  "plants": [{"group":"legL","start":7,"end":24,"ground":0,"ease":2}],
  "looks": [{"target":[1,-3,1.4],"start":1,"end":32,"ease":6,"yaw":28,"pitch":12}]
}
```

`plants` chốt X và Y của từng phần ở khung bắt đầu. Cả nhóm dịch dọc Z để đỉnh thấp nhất chạm mặt phẳng ground. Tư thế chụp ở khung đầu vẫn được dùng khi chỉ dựng giữa cảnh. Chỉ gắn nhóm vào các phần muốn giữ. Nếu legL gồm nhiều chân, cả nhóm sẽ dừng cùng nhau. Khi cần từng chân riêng, khai báo nhóm riêng. Xoay khối vẫn có thể làm điểm chạm di chuyển quanh tâm.

Khoảng thời gian gồm cả hai đầu. ease mặc định bằng 0, áp dụng toàn lực ngay từ đầu đến hết. Giá trị dương dùng số khung đó để vào và ra dần. Muốn giữ hoàn toàn từ khung 9 đến 22 với ease bằng 2, dùng start 7 và end 24. Các lệnh chạm cùng phần không được chồng khoảng.

## Hướng nhìn

`target` là tên vai khác trong cùng cảnh hoặc một điểm XYZ cố định. KAE lấy tâm nhóm eye của vai đích, nếu thiếu thì lấy trung bình tâm các phần. Điểm đích lấy từ tư thế trước khi áp controls nên hai vai nhìn nhau không tạo vòng lặp. Vai nhìn phải có nhóm eye. Các phần head, eye, mouth, trunk và phần khẩu hình đi theo chuyển động đầu. Hướng mặc định là −Y. Giới hạn quay ngang mặc định 30°, dọc 15°. Mục tiêu phía sau chỉ gợi hướng trái hoặc phải, không tự xoay thân. Cần dàn lại tư thế khi nhân vật quay lưng.

Đây là điều khiển hình khối trong cảnh. Lệnh character skin vẫn xuất thư viện clip có sẵn của asset. Các điều khiển theo cảnh không tự xuất vào GLB. Phiên bản này chưa dò địa hình, tự chọn thời điểm tiếp đất hay điều khiển đồng tử độc lập.
