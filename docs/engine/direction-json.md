# Chỉ đạo chuyển động bằng JSON

Agent bên ngoài soạn lịch hành động, chọn nhân vật, đạo cụ và kiểm tra bản dựng. KAE xác thực lịch rồi tính vị trí, hướng nhìn và góc cánh theo từng khung bằng CPU. Không cần khởi tạo workspace, Blender hoặc kết nối mạng cho ba lệnh sau. Kiểm tra `kae capabilities --json` có `direction compile` trước khi dùng vì gói RC1 ban đầu chưa có tính năng này.

```bash
kae schema show direction --json
kae schema validate direction --json < examples/parcel.json
kae direction compile --json < examples/parcel.json > frames.json
```

## Kịch bản

Xem [Món quà đêm hội](../../examples/parcel.json). Phiên bản 1 nhận `schema_version` bằng 1, `duration_frames` từ 1 đến 480, `actors` ánh xạ tên sang vị trí X, `props` ánh xạ tên sang cặp [X, Z] tính bằng mét, và `actions` là danh sách lệnh. Tên nhân vật và đạo cụ phải phân biệt. Dùng `{}` cho cảnh không có vật. Trục X hướng sang phải, Z hướng lên.

Mỗi lệnh có `kind`, `actor`, `start`, `end`. Khung bắt đầu từ 1, tính cả hai đầu. Bảy lệnh dùng ba loại chuyển động. Một nhân vật có thể vừa đi vừa nhìn và cầm đồ. Hai lệnh cùng loại của cùng nhân vật không được chồng khung.

| Lệnh | Loại | Trường bổ sung | Kết quả |
| --- | --- | --- | --- |
| walk | Di chuyển | x | Đi đến X tuyệt đối, giữ vị trí sau khi dừng |
| run | Di chuyển | x | Chạy đến X, nhún cao hơn với nhịp nhanh hơn |
| jump | Di chuyển | height | Nhảy tại chỗ theo đường parabol, chiều cao dương |
| look_at | Hướng nhìn | target | Theo dõi một nhân vật khác hoặc đạo cụ đang di chuyển |
| pick_up | Cầm vật | prop | Đưa vật chưa có chủ từ vị trí ban đầu đến điểm cầm |
| give | Cầm vật | prop, partner | Chuyển vật đang giữ cho đối tác |
| receive | Cầm vật | prop, partner | Nhận cùng vật, cùng khoảng thời gian, đảo tên người trao và nhận |

Mỗi nhân vật giữ tối đa một vật. Khi trao xong, vật đi theo người nhận. Điểm cầm cách tâm 0,65 m theo chiều ngang và cao 1 m cộng độ nâng của nhân vật. Đây là chuyển động lập lịch trên mặt phẳng XZ. Khoảng cách không bị giới hạn theo tầm tay, chưa có giải động học ngược, va chạm hoặc đặt chân theo địa hình. Hãy đặt nhân vật cạnh vật trước khi nhặt và chọn đủ khung để nhìn rõ chuyển động.

## Dữ liệu xuất và dựng phim

Trong JSON trả về, `data.actors[id][f-1]` chứa X tuyệt đối (`x`), độ nâng (`z`), hướng nhìn chuẩn hóa (`look_x`, `look_z`) và góc cánh theo độ (`wing`). Khi không nhìn mục tiêu, hướng bằng [0, 0]. `data.props[id][f-1]` là tọa độ tuyệt đối [X, Z]. Lỗi dữ liệu trả mã thoát 2. Agent kiểm tra `ok` trước khi đọc `data`. Lệnh compile chỉ trả mẫu chuyển động, không ghi dự án.

Ví dụ [parcel.py](../../examples/parcel.py) ánh xạ nhân vật bên trái và bên phải lúc bắt đầu sang hai chim, một đạo cụ sang hộp quà. Bộ chuyển đổi này chỉ dùng cho hai nhân vật và một vật. Thay lịch trong JSON để thử động tác khác. Khi đổi loại mô hình, dùng các mẫu chuyển động trên với bộ chuyển đổi tương ứng. Hai WAV chuông có sẵn trong ví dụ KAE. Không có lời thoại trong cảnh.

Trong repo hoặc gói đã giải nén, kích hoạt môi trường có kae rồi chạy từ thư mục chứa examples.

```bash
work=$(mktemp -d)
cp examples/{parcel.json,parcel.py,moon_birds.py,voices.py,bells.wav,ding.wav} "$work/"
cd "$work"
kae workspace init --json
kae config validate --json
python3 parcel.py parcel.json
kae queue run 1 --json
kae queue report 1 --json
```

Kịch bản mẫu dùng workspace trống và công việc số 1. Muốn thử lại từ đầu, tạo workspace mới. KAE xuất gói đã chốt tại outputs/packages/parcel.zip. Người phụ trách duyệt hình ảnh, âm thanh và quyền sử dụng tài sản trước khi phát hành.
