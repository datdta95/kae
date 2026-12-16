# Động tác và biểu cảm cho nhân vật ghép khối

Agent chọn ý định diễn, thứ tự phản ứng, hướng nhìn và thời điểm. KAE đọc nhóm bộ phận, tính tư thế tại 24 hình/giây trên CPU và tạo keyframe. Các đường cong dùng công thức cục bộ. Không cần mô hình AI, kết nối mạng hay Blender để tạo chuyển động cho Story.

## Dùng lại trong cảnh

Thử trong workspace mới. Đặt hai tệp JSON từ thư mục examples vào đó. Cài nhóm phụ thuộc opengl để xem nhanh và geometry để xuất GLB. Xem [cách cài](opengl.md).

```sh
kae workspace init --json
kae library add kit --json < animals-nine.json
kae character presets --json
kae character presets duck --asset animals-nine --json
for shot in jump wings steps friends; do
  kae story preview --clip "$shot" --asset animals-nine --width 1920 --json < animals-acting.json || exit 1
done
kae story assemble --asset animals-nine --json < animals-acting.json
kae character skin duck --asset animals-nine --json
```

Trong `shots[].objects`, một vai vịt có thể phản ứng với lời của vai khác như sau.

```json
{
  "asset": "duck",
  "plays": [
    {"action":"kae-listen","start":1,"end":37},
    {"action":"kae-blink","start":33,"end":39},
    {"action":"kae-happy","start":38,"end":74},
    {"action":"kae-flap","start":42,"end":74,"repeat":2}
  ]
}
```

Hai đầu chu kỳ đều ở tư thế nghỉ. Để giữ đúng nhịp gốc, dùng end = start + repeat × (frames − 1). Tránh rút chu kỳ xuống một khoảng hình vì sẽ chỉ thấy hai tư thế nghỉ. Cảnh có thể kéo dài hoặc rút ngắn động tác. Vị trí và góc cộng dồn, tỷ lệ nhân với nhau. KAE xử lý khẩu hình sau biểu cảm, trên phần được chỉ định bởi `mouth`. Kiểm tra mắt, miệng khi chồng nhiều lớp. Action khai báo trong kit hoặc Story được ưu tiên khi trùng tên. GLB do lệnh skin xuất chỉ chứa các preset tích hợp phù hợp.

| Tên | Nhóm cần có | Tác động |
|---|---|---|
| kae-idle | Có phần ngoài hai nhóm chân | Thở nhẹ, giữ chân |
| kae-hop | Mọi mẫu | Lấy đà, bật lên và tiếp đất |
| kae-walk, kae-run | legL và legR | Bước luân phiên tại chỗ |
| kae-flap | wingL và wingR | Vỗ hai cánh |
| kae-swish | tail | Lắc đuôi |
| kae-listen | head và eye | Nghiêng đầu cùng mắt, miệng và vòi |
| kae-blink, kae-think | eye | Chớp mắt hoặc chuyển hướng nhìn |
| kae-happy, kae-sad, kae-surprised | eye và mouth | Điều chỉnh mắt, miệng và độ cao đầu |

Gắn nhóm eye cho cả chấm sáng của mắt. Nhóm mouth có thể thay bằng ID miệng của asset. Gắn head cho các chi tiết cần đi theo đầu. Tên nhóm phân biệt hoa thường. Biên độ dựa trên chiều cao ước tính, vị trí các bộ phận và trục Z hướng lên. Duyệt riêng tư thế nghiêng, chân chạm nền, hướng quay và khoảng trống trên đầu. Đường đi trong cảnh cần thêm action dịch chuyển.

## Trao đổi với phần mềm 3D

`character skin` dùng [Builder](character-builder.md) và [skin glTF](skin.md) cho tối đa 256 phần rời, mỗi phần gắn cứng vào một xương dưới gốc chung. Không kết hợp với `--union`. Tệp xuất trong outputs/characters có hậu tố -skinned.glb. Đường dẫn đã tồn tại sẽ báo xung đột. Giữ JSON để chỉnh sửa. Mesh da liền cần rig và trọng số riêng. Các clip không có âm thanh hoặc khẩu hình theo câu thoại.

Khi nhập lại, dùng `library import model` với nguồn và giấy phép thực tế. Kiểm tra bones, actions và mã băm. Dùng [project animate](skeletal.md) với đúng GLB và tên clip, rồi dùng project sample ở đầu, giữa và cuối. Đối tượng model khi mới thêm vào cảnh ở tư thế tĩnh. Kiểm tra lại các phần nghiêng ở đúng khung hình. Giữa hai key, phần mềm đọc GLB nội suy quaternion nên hình ảnh có thể khác khi đổi tốc độ phát.
