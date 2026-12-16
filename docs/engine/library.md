# Dùng chung nhân vật, hành động và biểu cảm

Trong [cảnh mẫu](../../examples/trio.sh), Ada và Pip cùng vẫy tay, Pip bắt đầu muộn 11 khung hình. Rio giơ hai tay từ khung 6. Cả ba dùng biểu cảm delight. Để đổi diễn xuất, sửa dữ liệu đầu vào như [greeting.json](../../examples/greeting.json) và đặt ID clip mới khi thêm vào dự án đã có clip.

## Phân công

Agent bên ngoài chọn nội dung, kiểm tra quyền sử dụng, chọn nhân vật và thời điểm, lập JSON, đọc kết quả và đánh giá hình ảnh. KAE kiểm tra schema, quản lý kho cục bộ, tính góc khớp và biểu cảm, kiểm tra revision và dựng PNG. Mọi lệnh chạy trong workspace. Không cần kết nối mạng.

1. Dùng `kae capabilities --json`, sau đó `kae library list character --json` và `kae library info character --asset pip --json`. Thay character bằng action hoặc expression để tra cứu hai kho còn lại. Lệnh info trả nội dung ở trường definition.
2. Với mục mới, gọi `kae schema validate action --json < examples/greet.json` rồi `kae library add action --json < examples/greet.json`. Dùng character v2, action và expression v1. Kho tách ID theo loại. Nội dung khác cùng ID trả CONFLICT. ID thiếu trả NOT_FOUND. SHA-256 tính trên JSON đã chuẩn hóa. Lưu kết quả lệnh và kế hoạch gốc nếu cần tái biên tập.
3. Dùng `project use-character NAME --asset ID --id UUID --revision N` để thêm một bản sao, rồi `project add-scene`. Cập nhật revision sau mỗi lần ghi thành công. Nhiều đối tượng có thể tham chiếu một nhân vật.
4. Kiểm tra schema performance v1 và chạy `kae project perform NAME --id UUID --revision N --json < examples/greeting.json`. Đích là ID đối tượng trong cảnh. KAE lưu animation v2 đã tính vào dự án. Kết quả ghi trả danh sách sources. Dự án không phụ thuộc vào kho khi xem lại.
5. Dùng project validate, sample và preview để nghiệm thu. Khi xung đột, đọc lại project info trước khi quyết định ghi tiếp.

## Quy ước thời gian

Mỗi đối tượng nhận tối đa một cặp action và expression trong một kế hoạch. Hai nguồn bắt đầu ở khung 1 tại start_frame, cùng tốc độ khung hình của kế hoạch. Cửa sổ dài duration_frames, tính cả khung đầu. Nguồn dài bị cắt, nguồn ngắn giữ giá trị cuối. Ngoài cửa sổ, tư thế và nét mặt trở về trung tính. Tổng tối đa 24.000 khóa tư thế đầu ra, gồm khóa biên. Phụ kiện cần đặt theo tỉ lệ từng nhân vật. Chưa có tự động chỉnh tiếp xúc bàn chân hay bàn tay.

## Nguồn bên ngoài để thử sau

- [KayKit Character Animations](https://kaylousberg.itch.io/kaykit-character-animations) có chuyển động humanoid CC0 dạng glTF và FBX.
- [Quaternius](https://quaternius.com/packs/ultimatedanimatedcharacter.html) có nhân vật CC0. [Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) có nhiều mức tải, chỉ một phần miễn phí.
- [MPFB](https://static.makehumancommunity.org/mpfb.html) là công cụ mã nguồn mở tạo nhân vật trong Blender. Kiểm tra riêng giấy phép từng phụ kiện.

Gói KAE không kèm dữ liệu từ các kho này. Để thử chuyển động, lưu nguồn và giấy phép cùng bản tải, chọn một động tác đứng yên tại chỗ, đối chiếu tư thế nghỉ, trục và tên xương, chuyển góc xoay về 10 khớp cục bộ của [rig KAE](rig.md), rồi kiểm tra action v1 trên nhiều tỉ lệ cơ thể. Mô hình có lưới và trọng số xương cần hỗ trợ riêng. CLI 0.5 chỉ nhận JSON KAE.
