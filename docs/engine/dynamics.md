# Va chạm động giữa các hình cầu

`kae.story.dynamics.simulate` trả các tâm tuyệt đối theo tên vai. Khung đầu tiên giữ nguyên tâm khai báo và các khung tiếp theo cách nhau 1/24 giây. Tọa độ Z hướng lên. Bán kính và vị trí tính bằng mét, vận tốc tính bằng mét mỗi giây. Khối lượng tương đối quyết định lực truyền qua va chạm.

Mỗi cặp cầu truyền xung lực dọc pháp tuyến tiếp xúc. Hệ số nảy của cặp là giá trị nhỏ hơn trong hai vật. Sàn nằm ngang có hệ số nảy lấy từ từng vật. Bộ giải chạy trên CPU và xử lý cặp theo thứ tự tên vai để tái lập kết quả. Va chạm ở tốc độ cao cần nhiều bước thời gian hơn. Phép mô phỏng báo lỗi nếu tốc độ và tỷ lệ vượt ngân sách 128 bước trong một khung, hoặc nếu các tâm ban đầu làm vật chồng lên nhau hay xuyên sàn.

Mô hình áp dụng cho tối đa 32 hình cầu, có trọng lực đồng đều và sàn cố định. Nó xấp xỉ tiếp xúc bằng các bước rời rạc và các lượt sửa độ xuyên. Các chồng cầu dày đặc có thể còn độ xuyên nhỏ. Phép tính bỏ qua ma sát, mô-men và va chạm với hình học khác.
