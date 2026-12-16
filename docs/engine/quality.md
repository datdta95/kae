# Điều khiển hình ảnh và chuyển động 0.15

Kích hoạt môi trường KAE trong workspace mới có config và examples. Có thể chạy riêng từng mẫu. Nếu chạy cả hai, dùng ID trả về từ từng lệnh showcase thay cho số minh họa. Mỗi workspace có một tiến trình dựng tại một thời điểm.

```bash
python3 examples/showcase.py dialogue --install
kae queue run 1 --json
kae episode pack dialogue --json
python3 examples/showcase.py yoke
kae queue run 2 --limit 3 --json
kae queue run 2 --json
kae queue report 2 --json
kae episode pack yoke --json
```

Cờ --install thêm bộ cấu hình âm thanh của ví dụ 0.14 một lần. Bỏ cờ khi workspace đã có các mục này. Đoạn thoại dùng WAV eSpeak NG đã cung cấp, gồm hai góc máy với Ada và Rio, hai giọng Việt và tương tác với bóng. Đoạn yoke không cần thư viện nhân vật hoặc âm thanh. Ví dụ tạo một đĩa quay với chốt lệch tâm bán kính 0,7 m. Tọa độ ngang của khung trượt bằng 0,7 cos(θ), hành trình 1,4 m. Chốt chuyển động dọc trong rãnh. Sau 36 khung, góc tăng đúng một vòng. Mẫu bỏ khung cuối trùng khung đầu để phát lặp. Đây là minh họa động học theo tọa độ cho trước. Mẫu không tính tải, ma sát hoặc ứng suất.

## Ánh sáng và viền khối

Trong scene v2, studio nhận thêm các trường tùy chọn của Workbench. Các trường này áp dụng cho movie và timeline. Ảnh preview dùng Cycles và cấu hình lights riêng. Lệnh dưới đây cho biết schema tương ứng của bản cài.

```bash
kae schema show scene --schema-version 2 --json
```

| Trường | Giá trị và tác dụng |
| --- | --- |
| light | basic, outdoor, paint, rim hoặc studio trong Blender 4.5 |
| shadow_direction | Vector ba thành phần khác vector không. KAE chuẩn hóa hướng. Đặt shadow lớn hơn 0 để thấy bóng |
| cavity | off, screen, world hoặc both để làm rõ vùng lõm và đường gờ |
| cavity_ridge và cavity_valley | Cường độ từ 0 đến 2 |
| anti_aliasing | 5, 8, 11, 16 hoặc 32 mẫu. Tăng số mẫu có thể làm chậm việc dựng |

Bắt đầu với 8 mẫu, xem điểm tiếp xúc của vật thể, độ rõ của mắt và các viền khi chuyển động. Các cảnh hiện có giữ mặc định khi bỏ các tùy chọn. Tệp PNG mới bỏ ngày giờ và thời gian dựng để có thể đối chiếu khi phục hồi. Thông tin thời gian của việc vẫn nằm trong queue report.

## Nhịp chuyển động

- Đặt interpolation thành smoother ở key bắt đầu của track vật thể hoặc transition thành smoother ở camera key đích. Đường cong bậc năm có vận tốc và gia tốc bằng 0 ở hai đầu. Dùng linear cho vật quay đều.
- Đặt curve và face_curve độc lập trên mỗi pose track. Với continuous, khớp hoặc biểu cảm đi qua các mốc cùng chiều mà không dừng ở mọi mốc. Các cực trị giữ tiếp tuyến ngang. Giá trị mặc định là smooth.
- Đặt smooth_levels thành true trong timeline.audio[].speech để lấy trung bình có trọng số 1, 2, 1 cho ba khung liên tiếp. Ngoài cửa sổ của người nói, mức âm bằng 0. Áp dụng âm vị và mốc miệng thủ công sau bước này. Âm thanh gốc giữ nguyên.

## Mở lại trên workspace mới

Giải nén một ZIP bằng python3 -m zipfile -e vào thư mục trống. Tại đó chạy các lệnh sau, thay yoke bằng dialogue cho tập thoại.

```bash
sha256sum -c SHA256SUMS
kae project validate yoke --json
kae episode add yoke --json < episode.json
kae queue add yoke --json
```

Đối chiếu sha256 trả về từ episode add với snapshot_sha256 trong manifest.json. Dùng đúng phiên bản KAE đã chốt tập khi chạy tiếp việc cũ.
