---
name: kae-production
description: Điều phối workflow KAE nhiều bước từ yêu cầu làm phim hoặc minh họa đến bàn giao, tiếp tục công việc đang dở và phân chia trách nhiệm giữa agent và CLI.
---

# KAE · Điều phối sản xuất

Khi cảnh có đối đáp, dùng `$kae-dialogue` sau bước phân cảnh để thống nhất ý định và phản ứng giữa các vai trước khi chia việc hình và tiếng. Sau khi có WAV, kiểm tra lại nhịp trước khi stage.

Đọc AGENTS.md áp dụng, xác định phần việc được giao và xem biên bản gần nhất. Khi có repo, đọc docs/interfaces/tool-contract.md, docs/production/production-workflow.md và docs/engine/story.md. Trên máy phát triển có thể dùng `$HOME/projects/kae/.venv/bin/kae`. Kiểm tra `kae capabilities --json` trong môi trường đã kích hoạt. Dùng đúng schema của bản chạy.

| Công việc của agent ngoài KAE | Việc giao cho KAE qua CLI |
|---|---|
| Viết phân cảnh, chọn tài sản có quyền sử dụng, định nhịp và hướng dẫn diễn xuất | Công bố khả năng, kiểm tra schema và tham chiếu tài sản |
| Chuẩn bị JSON đầu vào, WAV PCM, ghi nguồn và ngôn ngữ | Quản lý workspace, ID, thư viện, revision và kiểm tra dữ liệu |
| Chọn đoạn duyệt, đánh giá hình, nghe thoại và sửa bản nháp | Tính chuyển động, khẩu hình, cắt WAV, xếp việc, dựng và ghép |

Agent chỉ thao tác dự án qua CLI. Không sửa SQLite, file dự án đã chốt, checkpoint hoặc hàng đợi bằng tay. Dùng thư mục riêng cho bản nháp và lần thử. KAE chạy cục bộ, Core dùng CPU. Tách Blender khỏi Core. Giữ AI, ML, dịch vụ AI và khử nhiễu AI bên ngoài sản phẩm cùng pipeline KAE.

## Trình tự theo đầu ra

- Dùng `$kae-screenplay` khi cần viết hoặc phân rã nội dung. Giữ mã tập, shot, vai, câu thoại qua các lần sửa.
- Với dàn vai mới hoặc các nhân vật dễ nhầm, dùng `$kae-character-design` sau khi phân vai. Kiểm tra đường bao, khuôn mặt và cử chỉ trước khi chốt kit. Có thể chuẩn bị giọng song song.
- Khi có phân cảnh, có thể chuẩn bị WAV với `$kae-voice` đồng thời bố trí hình với `$kae-scene`. Tách thư mục ghi. Nếu hai tác vụ tranh VRAM, chạy lần lượt hoặc chọn thiết bị khác. Sau khi đo WAV, cập nhật thời điểm thoại, cử chỉ, âm vị và phụ đề trước khi stage.
- Với công việc tiếp nối, kiểm tra ID, phiên bản, đường dẫn, tình trạng hàng đợi và những đầu vào đã đổi. Tránh tạo lại workspace đã có kết quả còn dùng được. Bản sửa dùng lần stage mới.
- Dùng `$kae-review` cho preview và nghiệm thu. Tôn trọng giới hạn hiện hành của dự án về render ngắn. Ghi biên bản gồm phiên bản, kit, ngôn ngữ, số câu, số khung, trạng thái stage, clip đã dựng, đường dẫn và phần chưa xác minh. Tách trạng thái chuẩn bị, xếp hàng, dựng, ghép và duyệt.
- Kiểm tra mã thoát và ok của từng lệnh JSON. Nếu lỗi, dùng thông báo và vị trí trường để sửa bản nháp rồi thử lại. Tránh ghi đè kết quả cũ. Chỉ công bố hoặc đẩy tệp ra ngoài khi đã được giao.

## Chọn chuyên môn theo rủi ro

Dùng các bước phù hợp với yêu cầu. Khi chỉ sửa một câu, truy những shot dùng câu đó và các điểm nối. Khi làm phim mới, dùng [phiếu duyệt](references/approval.md) cho từng phiên bản.

1. Sau `$kae-screenplay`, dùng `$kae-storyboard` để dựng thử bằng tranh có thời lượng và tiếng nháp. Xem lại mục tiêu, trở ngại, khoảnh khắc đổi ý. Theo [quy trình Story của Disney](https://www.disneyanimation.com/process/story/), thử sửa nhịp ngay trên bảng phân cảnh trước khi đầu tư vào chi tiết.
2. Cho `$kae-art-direction` và `$kae-character-design` thống nhất hình khối, màu, nhận diện. Dùng `$kae-asset-management` ghi nguồn, quyền và phiên bản. Song song, dùng `$kae-dialogue` và `$kae-voice` thử một lượt trao đổi hoàn chỉnh từng ngôn ngữ.
3. Giao `$kae-scene` ráp cảnh. Dùng `$kae-cinematography` chọn góc theo điểm nhìn, `$kae-acting` chốt ý định và phản ứng, `$kae-animation` kiểm tra trọng lượng, `$kae-lighting` dẫn mắt. Chọn preview ngắn có rủi ro lớn nhất. Nếu chưa đọc được hành động, quay lại bố cục hoặc tư thế.
4. Dùng `$kae-editing` chọn điểm cắt và `$kae-continuity` so hai phía mỗi mối nối. Sau khi chốt thời gian hình, dùng `$kae-sound-design` phối tiếng, đối chiếu từng bản lồng tiếng. Đổi thời gian hình thì mở lại các mốc thoại, âm vị, hiệu ứng và phụ đề liên quan.
5. Dùng `$kae-review` ghi bằng chứng và phần chờ duyệt, `$kae-delivery` kiểm tra bản xuất có sẵn trên đích phát. Không tự suy ra phê duyệt nghệ thuật từ kết quả máy.

## Khi đích phát là YouTube

- Từ kịch bản, dùng `$kae-originality` so với các tập trước. Nếu hướng tới trẻ em hoặc gia đình, dùng `$kae-kids-quality` duyệt hành động và mức dễ hiểu theo tuổi. Giữ luồng phim cho đối tượng khác độc lập.
- Khi có bản dựng thử, dùng `$kae-retention` kiểm tra nhịp. Tách giả thuyết trước phát hành khỏi số liệu Studio sau khi đăng.
- Khi hỏi kiếm tiền, gọi `$kae-youtube-compliance` để tách tình trạng kênh, quyền tài sản, nội dung kênh và từng video. Chỉ kết luận theo bằng chứng có sẵn.
- Khi cần gói đăng, chuyển bản đã kiểm tra cùng cảnh báo sang `$kae-youtube-publishing`. Mặc định chỉ tạo bản nháp cục bộ. Không tự tải lên hoặc công bố.

## Công cụ dựng KAE tùy chọn

Khi dùng kit hình khối, tra `kae capabilities --json` và đọc docs/engine/opengl.md nếu có. Chọn `story preview` cho shot solid cần duyệt nhanh. Dùng `story stage` cho Cycles hoặc quy trình hàng đợi Blender. Dùng `project animate` cho mô hình đã có xương. Giữ riêng bản nguồn của kit, kịch bản, WAV và ID phiên bản. Mỗi lần chỉ dựng một cửa sổ tối đa 480 khung, ghép các đoạn đã hoàn tất khi được giao. Nếu thiếu lệnh, báo khả năng bản cài và dùng đường dựng tương thích.

## Diễn hoạt nhân vật ghép khối

Kiểm tra khả năng bằng CLI. Với kit ghép khối, dùng `kae character presets duck --asset animals-nine --json` theo đúng vai và kit. Đặt các action vào plays của vai trong Script. Xem examples/animals-acting.json và docs/engine/presets.md. Chỉ cần `character skin` khi bàn giao GLB có xương hoặc cần nhập lại dạng model. Ghi tên kit, preset, khoảng frame và mã băm tệp vào biên bản bàn giao.

## Phối hợp chuyển động và tương tác

Tra `kae schema show story --json` trước khi dùng floor, terrain, grips, expressions hoặc plays[].mix. Xem docs/engine/acting-layers.md. Đăng ký examples/workshop.json bằng library add kit trong workspace thử. Chạy examples/climb.json và examples/exchange.json qua story preview rồi story stage. Agent chọn đường bước và mốc trao vật. KAE tính tư thế và nội suy. Không sửa kit đã đăng ký.

## Lập kế hoạch hành động và kiểm tra cảnh

Đọc docs/engine/planner.md và kiểm tra schema plan. Nếu có story plan, dùng examples/errand.json làm mẫu, đăng ký kit workshop mới trong workspace riêng. Agent chọn mục tiêu và thứ tự, KAE tính đường và mốc. Dùng path trong kết quả để preview, review và stage Story. Lưu cả events.json và mix.wav. Mỗi lượt tối đa 480 khung. Không ghi đè kết quả.

## Dựng thử Studio

Trong workspace thử riêng, đăng ký kit nguồn, tạo Cast, đăng ký kit mới rồi chạy story plan, preview và review cùng clip và width. Chỉ chuyển sang stage sau khi xem lại cảnh. Giữ JSON, WAV, SRT và báo cáo theo cùng phiên bản. Xem docs/engine/studio.md.

## Duyệt cảnh nhiều vai

Tạo Plan riêng cho từng ngôn ngữ. Đặt cử chỉ theo mốc câu trong Story tương ứng. Với phim nhiều đoạn, ghép WAV và căn phụ đề theo tổng số khung đã duyệt. Xem docs/engine/picnic.md.

## Cinema

Dùng studio và cinema cùng nhau cho preview OpenGL. Giữ một workspace thử riêng, kiểm tra từng data.passed trước khi ghép và so với bản cũ theo cùng mốc câu. Xem docs/engine/cinema.md.

## Phân biệt giọng nháp và giọng bàn giao

Trước khi dựng bản chính, dùng $kae-voice để kiểm tra bảng giọng theo vai và ngôn ngữ. Agent bên ngoài chuẩn bị WAV độc lập. Đầu vào KAE chỉ gồm WAV và dữ liệu khai báo đã kiểm tra. Nếu Plan còn dùng giọng thử eSpeak NG, ghi rõ bản nháp và liệt kê các câu cần thay. Sau khi chốt WAV, dựng thử đoạn đối đáp trước khi dựng lại toàn phim.

## Dựng tập từ cảnh ngắn

Với bản thu đã chốt, đặt say.wav cho từng câu. Đối chiếu số câu có WAV với kịch bản trước khi chạy story plan. Chỉ giao bản dài khi các bản ghép giữ đúng tổng số khung đã duyệt. Xem docs/engine/harvest.md.
