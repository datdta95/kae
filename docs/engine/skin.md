# Xuất GLB có xương cho kit hình khối

`skin_glb(glb, tracks)` nhận GLB từ Character Builder ở chế độ giữ riêng từng phần. Dùng kết quả để chuyển sang công cụ hỗ trợ glTF 2.0 hoặc nhập lại chạy thử bằng Blender. Các thao tác diễn ra cục bộ. Phần thêm xương dùng phép biến đổi của KAE và thư viện chuẩn Python.

Mỗi phần nhận một xương đặt ở tâm khối bao của lưới gốc. Mặc định tất cả đỉnh của phần nhận trọng số 1 ở xương đó. Các xương phần có chung một xương gốc. Ma trận nghịch đảo tư thế gắn giữ nguyên vị trí ban đầu của từng khối. Các xương ngang cấp trong cấu trúc này có thể được điều khiển bằng các track độc lập.

Dùng `skin_glb(glb, tracks, rest=rest, soft={"forearm": "hand"})` để phần lưới `forearm` có thêm ảnh hưởng từ xương `hand`. Hình chiếu của từng đỉnh lên đoạn nối hai tâm ở tư thế nghỉ xác định trọng số của xương lân cận. Ở tâm của phần lưới, trọng số này bằng 0. Ở tâm lân cận, trọng số bằng 1. Ngoài hai tâm, trọng số giữ ở giá trị gần nhất. Trọng số xương của phần lưới là phần bù để tổng bằng 1. Chỉ phần có trong ánh xạ được biến dạng theo hai xương. Hai ID phải có trong GLB và hai tâm phải khác nhau.

Trọng số này phù hợp với phần lưới đủ đỉnh dọc theo khớp. Các phần ghép rời có thể lộ đường nối khi uốn. Giao diện hiện hỗ trợ tối đa hai xương trên mỗi đỉnh và giữ topology đã xuất từ Builder.

Tracks có dạng ánh xạ từ tên clip đến ID phần, rồi tới các key theo thứ tự tăng dần. Key bốn giá trị chứa thời điểm tính bằng giây và ba độ dịch chuyển theo trục KAE. Key mười giá trị thêm ba góc Euler cố định XYZ theo độ và ba hệ số kích thước dương. Lệnh character skin truyền bảng rest từ kit để khôi phục tâm và góc nghỉ. Ma trận gắn nghịch đảo loại bỏ góc đã áp vào đỉnh. Mỗi key cộng góc vào góc nghỉ theo XYZ và co giãn theo trục cục bộ của phần như Story. Nếu gọi hàm Python trực tiếp mà bỏ rest, tâm lấy từ hộp bao và trục nghỉ song song với trục KAE. Key bốn giá trị trong track trộn đặt quay và scale về giá trị nghỉ. Đầu ra chuyển từ Z-up của KAE sang Y-up của glTF, dùng quaternion cho quay và nội suy LINEAR.

Tên joint giữ ID phần. Mesh node có tiền tố `mesh/` để khi nhập dễ phân biệt với xương. Mỗi phần cần ID riêng và hình học chưa gộp theo vật liệu.

Tham khảo định dạng skin và animation trong đặc tả glTF 2.0. [Khronos glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)
