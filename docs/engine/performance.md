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
