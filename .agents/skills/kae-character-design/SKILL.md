---
name: kae-character-design
description: Thiết kế hoặc phân biệt nhân vật 3D cho KAE, lập hồ sơ tạo hình và cử chỉ, phát hiện các vai trông giống nhau bằng bản màu và bản tối cùng góc nhìn. Dùng khi tạo dàn vai mới hoặc chỉnh nhận diện xuyên tập.
---

# KAE · Thiết kế nhân vật

Khi các vai trò chuyện, phối hợp với `$kae-dialogue` để chọn cách lắng nghe riêng cho từng vai. Ghi cử chỉ khi im lặng và dấu hiệu chuyển từ nghe sang nói.

Đọc brief và bản phân vai từ kịch bản. Khi có phim và kit của nhiều phiên bản, xác định bản nào sinh ra hình đang được nhận xét. Ghi rõ nguồn so sánh. Giữ ID nhân vật ổn định, làm việc trên bản nháp riêng. Đổi ID kit khi dữ liệu thay đổi. Dùng KAE CLI để quản lý thư viện và dựng thử. Giữ việc sáng tạo của agent bên ngoài engine.

## Phân biệt bằng hình và chuyển động

1. Lập [hồ sơ từng vai](references/profile.md). Đánh dấu đặc điểm chung có chủ ý như quan hệ gia đình, loài hoặc đồng phục. Với mỗi cặp dễ nhầm, ghi chính xác chỗ giống nhau và thay đổi nào vẫn đọc được khi bỏ màu, chữ và phụ kiện.
2. Chỉnh đường bao trước. Thử tỉ lệ đầu và thân, trọng tâm, độ dài chi, tai, cánh hoặc cách đứng. Tiếp đến chỉnh khoảng cách, hình mắt, lông mày, phần mõm, mỏ và biểu cảm nghỉ. Kiểm tra ở kích thước nhân vật thực sự xuất hiện trong phim. Giữ chi tiết có ích cho việc nhận ra vai.
3. Phân biệt cách diễn bằng mục đích và nhịp phản ứng. Chọn vai khởi xướng, vai nhìn theo và vai phản hồi. Giữ trọng lượng và điểm tựa. Dùng nhịp chuẩn bị, hành động, trở về hoặc giữ tư thế. Với chuyển động lặp, so hai đầu. Đừng dùng chung một nhịp chớp mắt cho cả nhóm nếu kịch bản không đòi hỏi.
4. Ghi lại nhóm bộ phận và tham chiếu mouth. Khi đổi hình học, kiểm tra điểm xoay, chạm đất, chồng lấn, khoảng cách giữa mắt và miệng khi nói, bàn tay hoặc cánh khi đưa lên. Giữ chiều cao tương đối nhất quán qua các shot. Tách phần đặc điểm lâu dài trong kit và phần diễn theo cảnh trong script.

## Bảng so sánh tái sử dụng

Với kit KAE v1 gồm các phần solid đặt chân gần Z = 0, dùng tiện ích Python bên cạnh skill. Thay đường dẫn, tên thư mục mới và ID theo kit. Tiện ích chỉ đọc JSON đầu vào và sinh hai story ngoài workspace, không tự render. Không đưa dữ liệu dự án nội bộ vào script.

```bash
skill="${CODEX_HOME:-$HOME/.codex}/skills/kae-character-design"
python3 "$skill/scripts/lineup.py" kit.json boards bunny pip mama teddy
cd boards
kae schema validate story --json < lineup.json
kae schema validate story --json < outline.json
kae story stage --json < lineup.json
kae story stage --json < outline.json
```

Kiểm tra mã thoát và ok từng bước. Khi được phép dựng preview ngắn, vào từng data.workspace và chạy `kae film render --json < film.json`. Mỗi bảng chỉ có hai khung tĩnh. Bản tối giữ đổ bóng Workbench. Tiện ích giữ tỷ lệ gốc của asset với size 1, chưa tính size của từng placement trong shot. Camera ước lượng cho vật thể đơn giản. Nếu biên bị cắt, chỉnh bản nháp và stage trong thư mục mới. Với mô hình phức tạp hoặc dàn vai đông, chia nhóm và dàn máy thủ công.

## Bàn giao

Đối chiếu cùng góc máy trước và sau, bản tối, bản màu, rồi kiểm tra cử chỉ trong đúng cảnh cùng các vai khác. Nêu cặp nào còn khó phân biệt. Bàn giao ID kit, hồ sơ, JSON và đường dẫn minh chứng cho `$kae-scene` và `$kae-review`. Ghi rõ việc đã dựng thử và những tập chưa dùng tạo hình mới. Không coi kết quả validate là duyệt mỹ thuật.

## Thử nhận diện trong cảnh

Theo [Disney Visual Development](https://www.disneyanimation.com/process/visual-development/), lấy chủ đề làm căn cứ cho hình khối và màu. Cho hai vai cùng làm một việc, chẳng hạn nghe tiếng động. Một vai đứng khựng rồi nghiêng đầu, vai kia bước tới che cho bạn. Thử ở kích thước thật trong cảnh, cả khi ngược sáng và khi tắt tiếng. Ghi cặp vai bị nhận nhầm và sửa một đặc điểm mỗi lượt. Chuyển quy tắc phản ứng sang `$kae-acting`.

## Công cụ dựng KAE tùy chọn

Khi có `character build`, đăng ký kit bằng CLI trong workspace mới. Thử `kae character build cat --asset animals-nine --json` với examples/animals-nine.json đã đăng ký. GLB tĩnh giữ từng mesh theo bộ phận. Chỉ chọn `--union` nếu chủ ý gộp theo vật liệu và đã duyệt lại mắt, miệng, đường nối. Giữ JSON gốc để phục vụ diễn hoạt. Với loài khác, thay tên và ID đúng theo dữ liệu.

## Diễn hoạt nhân vật ghép khối

Đánh dấu các phần thuộc head, eye (gồm đốm sáng), mouth, legL/legR, wingL/wingR, trunk và tail đúng theo giải phẫu. Đặt mouth của asset trỏ tới phần dùng cho khẩu hình. Dùng `kae character presets duck --asset animals-nine --json` với ID thực để kiểm tra, sau đó thử `kae character skin duck --asset animals-nine --json`. Tối đa 256 phần rời, mỗi phần một xương, bỏ --union. Với da liền cần rig và trọng số riêng.

## Phối hợp chuyển động và tương tác

Gắn đúng nhóm armL, armR, legL, legR, tail cho nhịp thân. Đánh dấu nhóm pupil cùng eye, browL và browR cùng head, cheek và jaw cho các phần mặt tách được. Đặt gốc đạo cụ tại điểm cầm mong muốn. Dùng examples/workshop.json làm mẫu. Không gán vai nhận vật thành đạo cụ.

## Lập kế hoạch hành động và kiểm tra cảnh

Để planner tự dùng IK, chuẩn bị hip, thighL/R, shinL/R, shoeL/R và nhóm legL/R. Đánh dấu nhóm armL hoặc armR cho từng tay, thêm fingerL hoặc fingerR vào đốt ngón tương ứng để gập khi cầm. Với character skin có thể khai báo soft từ ID mesh tới một xương kề. Kiểm tra thật trên GLB vì Story vẫn dùng khối cứng.

## Dựng thử Studio

Dùng character create với Cast từ examples/cast.json. Kiểm tra dáng tai, tỷ lệ đầu, mắt và trang phục ở kích thước nhỏ. Xem lại cụm tóc khi quay đầu và thử character skin trên kit mới. Xem docs/engine/studio.md.

## Duyệt cảnh nhiều vai

Chọn face bằng animal cho mặt thú hoặc visor cho mặt máy trong Cast. Xem đầu gối khi đi, mí mắt khi chớp, ngón tay khi cầm và màu mõm ở cận cảnh. Thử examples/picnic.py.

## Cinema

Trong Cast, thử accessory bằng scarf hoặc overalls trên mẫu workshop. Xem điểm tiếp giáp với cổ, bàn tay và vai áo ở góc nghiêng. Xem docs/engine/cinema.md.

## Dựng tập từ cảnh ngắn

Thử layered trên recipe Cast ở examples/velvet.json. Đối chiếu vùng má, tóc mái và đường chỉ trang phục giữa các góc máy. Chốt cùng một biến thể cho các cảnh liên tục. Xem docs/engine/harvest.md.
