---
name: kae-continuity
description: "Kiểm tra tính liên tục giữa shot KAE về trục, ánh mắt, khớp động tác, đạo cụ và trạng thái theo thời gian của câu chuyện."
---

# Continuity KAE

Trong workspace KAE, dùng `kae capabilities --json` để xác nhận lệnh của bản cài. Thay các ID và số frame minh họa bằng dữ liệu thực tế. Dùng CLI cho mọi thao tác dự án và chỉ render preview ngắn theo quy trình sản xuất. Giữ AI và ML ngoài sản phẩm và pipeline KAE.

## Rà tại điểm cắt

- Tách thứ tự thời gian trong truyện khỏi thứ tự timeline. Ghi trạng thái cần giữ ở đầu và cuối mỗi shot như tay cầm đạo cụ, vị trí, hướng nhìn, pha hành động và trạng thái biểu cảm. Ghi thay đổi có chủ ý cùng nhịp giải thích trên màn hình.
- So sánh frame cuối dùng của shot A và frame đầu dùng của shot B theo đoạn cắt thực tế. Kiểm tra thêm các frame lân cận để phát hiện lặp, hụt động tác và giật tốc độ. Đối chiếu tọa độ thế giới cho đạo cụ và hình chiếu trên màn hình cho trục, ánh mắt hoặc hướng thoát khung.
- Khi đổi trục có chủ đích, kiểm tra cảnh có tái lập được địa lý bằng góc rộng, góc trên trục hoặc chuyển động camera thấy được hay không. Ghi từng lỗi theo cặp shot, frame, trạng thái mong đợi và bộ phận xử lý.

## Kiểm chứng trong KAE

Truyền timeline JSON vào `kae project inspect-timeline demo --json` để kiểm tra tham chiếu clip và mẫu tương tác. Dùng `kae project sample demo --clip hosted_greeting --frame 19 --json` ở số frame cục bộ của từng clip. Lấy ảnh hai đầu cắt với `kae project preview demo --clip hosted_greeting --frame 19 --json`, truyền cấu hình preview qua stdin. Ghi project, revision, clip ID và phân biệt frame timeline với frame clip trong báo cáo.

## Bài tập và duyệt

Dựng thử hai góc cho hành động đặt cốc xuống bàn, cắt ngay khi cốc chạm bàn. Đạt khi cốc giữ đúng tay và vị trí, điểm chạm không lặp hoặc bị bỏ và hướng nhìn còn đọc đúng. Báo vị trí frame của từng sai khác, kể cả khi cặp ảnh tĩnh trông khớp.

[ScreenSkills — Script Supervisor Skills](https://www.screenskills.com/skills-checklists/scripted-film-and-tv/script-supervisor-department/script-supervisor-skills/)
