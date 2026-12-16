# Quy trình sản xuất với Kinetic Animation Engine (KAE)

Quy trình này áp dụng cho Core 0.2 đến Phase 3. Khi bàn giao, lưu kết quả thực tế của từng lệnh và mã thoát.

Đích của 0.2 là bàn giao một dự án cục bộ có thể tạo, tải và kiểm tra, cùng cấu hình hợp lệ và kết quả kiểm tra có thể tái hiện. Dự án hợp lệ là đầu vào cho các giai đoạn sản xuất sau. Đặc tả gốc quy định phạm vi và tiêu chí nghiệm thu của Core. [Đặc tả kỹ thuật KAE](../../writing-block.md#4-core-foundation--version-02)

## Một Core cho nhiều thể loại hoạt hình

Mục 1.1 của đặc tả gốc chọn hoạt hình cho trẻ 3–6 tuổi làm ứng dụng đầu tiên. Mỗi dự án tự xác định khán giả, thể loại, mục tiêu, phong cách và thời lượng. Ví dụ, với phim thiếu nhi, người duyệt xem xét độ phù hợp theo tuổi. Với phim minh họa quy trình kỹ thuật, người duyệt đối chiếu trình tự thao tác với tài liệu chuyên môn. Cả hai dùng chung quy trình tạo, nạp và kiểm tra dự án. Core chỉ xác nhận tính hợp lệ kỹ thuật.

## Ai làm việc gì

| Bên thực hiện | Trách nhiệm |
| --- | --- |
| Agent làm trực tiếp (Agent Direct) | Đọc đặc tả, lập danh sách công việc, xem khác biệt dữ liệu, giải thích lỗi và đề xuất bản sửa để người dùng xem xét. Ghi rõ bằng chứng đã có và việc còn thiếu. |
| Agent gọi công cụ (Agent via Tool) | Bắt buộc dùng CLI để kiểm tra khả năng và schema, tạo dự án, đọc trạng thái thực tế, xác thực cấu hình và cấu trúc dự án. KAE cấp ID và kiểm soát đường dẫn. Kết luận hợp lệ phải dựa trên kết quả công cụ. |
| Người phụ trách (Human) | Chốt mục tiêu, đối tượng, ngôn ngữ và tiêu chí duyệt riêng của dự án. Duyệt kịch bản, nguồn gốc và quyền sử dụng tài sản, bản xem trước và bản phát hành. |

Agent là bên gọi công cụ từ bên ngoài. KAE và các thành phần sản xuất của KAE phải hoạt động cục bộ với dữ liệu được soạn rõ ràng và thuật toán xác định. Cấm AI, ML, mạng nơ-ron, mô hình sinh và dịch vụ AI đám mây trong sản phẩm.

## Cách vận hành

- **Tương tác** Người vận hành đọc kết quả CLI trực tiếp và xử lý theo lỗi hiển thị.
- **Tự động hóa cục bộ** Agent hoặc script gọi CLI với `--json`, kiểm tra mã thoát và kết quả có cấu trúc. Các bước ghi dữ liệu chỉ chạy trong phạm vi được người dùng giao. Khi lỗi hoặc mất tín hiệu xác nhận sau thao tác ghi, đọc lại trạng thái trước khi quyết định chạy lại. [Hợp đồng công cụ KAE](../interfaces/tool-contract.md)
- **Xem trước và sản xuất** Đây là hai chế độ render theo lộ trình. 0.2 chỉ kiểm tra dữ liệu. Từ giai đoạn có backend, dùng đoạn ngắn và cấu hình độ phân giải thấp để duyệt. Render bản sản xuất sau khi bản xem trước và tài sản đã được người phụ trách duyệt.

## Luồng Core Foundation 0.2

| Bước | Thao tác | Điều kiện qua bước |
| --- | --- | --- |
| 1. Xác lập mục tiêu | Người phụ trách chốt phạm vi ví dụ `demo`. Chạy `kae capabilities --json` và `kae schema show project --json`. | Phiên bản đang chạy công bố khả năng và schema cần dùng. Nếu thiếu, ghi nhận chức năng chưa sẵn sàng và dừng luồng. |
| 2. Kiểm tra cấu hình nền | Trong thư mục mới được giao chưa có config/, chạy `kae workspace init --json`. Kiểm tra bằng `kae config validate --json`. | Cấu hình cấp workspace hợp lệ. Nếu lỗi, sửa giá trị được chỉ rõ rồi kiểm tra lại. |
| 3. Tạo hoặc tiếp tục dự án | Dự án mới dùng `kae project create demo --json`. Dùng `kae project info demo --json` để đọc lại thông tin dự án mới hoặc mở dự án đã có. | Đọc được ID ổn định và thông tin dự án trong workspace. Khi tên đã tồn tại, xem dự án hiện có hoặc chọn tên khác theo quyết định của người phụ trách. |
| 4. Kiểm tra dữ liệu dự án | Agent soạn bản nháp theo schema. Với tài liệu đầy đủ, dùng `kae schema validate TYPE --json` qua stdin trước khi bàn giao. Bản sửa từng trường đi thẳng qua project update. Gửi bản sửa JSON qua stdin của `kae project update demo --id UUID --revision 1 --json`, thay UUID và revision bằng giá trị vừa đọc. Khi xung đột, đọc lại và đối chiếu trước khi sửa. Chạy `kae project validate demo --json` để kiểm tra cấu trúc, metadata và cấu hình có tính đến ghi đè của dự án. | Kết quả cho biết dữ liệu hợp lệ. Khi lỗi, sửa đúng trường hoặc tệp được báo và chạy lại. Đường dẫn tham chiếu phải nằm trong thư mục dự án. |
| 5. Bàn giao | Lưu tên và ID dự án, phiên bản KAE và biên bản kết quả kiểm tra. Người phụ trách duyệt dữ liệu đã chuẩn bị. | Đủ bằng chứng tạo, đọc và kiểm tra dự án. Nghiệm thu toàn bộ Core còn yêu cầu đạt các tiêu chí kỹ thuật trong đặc tả, gồm vòng đời engine, nhật ký, mô-đun, sự kiện và kiểm thử trên Debian 13. |

Ví dụ trong dự án `demo`, nếu trường `name` chứa số, lệnh kiểm tra dự án trả mã thoát `2`, mã lỗi `VALIDATION_FAILED` và vị trí `/name` trong `episode.json`. Tên thư mục là bất biến. Sau khi người quản lý khôi phục tệp hợp lệ, chạy lại `kae project validate demo --json`. Giữ nguyên ID của dự án khi sửa dữ liệu.

## Phân công sản xuất theo lộ trình

Các bước dưới đây mô tả cách phối hợp khi từng công cụ đã có trong [lộ trình](../../writing-block.md#7-development-roadmap). Core 0.2 kết thúc ở bước bàn giao dữ liệu.

| Công đoạn | Agent tự làm | Agent phải dùng KAE | Người phụ trách duyệt |
| --- | --- | --- | --- |
| Tiền kỳ | Viết kịch bản, chia cảnh, mô tả bố cục và lời thoại nếu có | Tra cứu khả năng và schema trước khi lập kế hoạch thực thi | Kịch bản và tiêu chí nội dung |
| Cảnh và tài sản | Chọn bối cảnh, đạo cụ và nhân vật nếu cần | Tra cứu thư viện, nhập dữ liệu, dựng hình và kiểm tra tham chiếu | Thiết kế, nguồn gốc và quyền sử dụng |
| Chuyển động | Chọn hành động, nhịp và góc máy | Tính chuyển động, đặt camera, ánh sáng và render thử | Bản xem trước, ví dụ 5–20 giây ở 640×360, 24 FPS |
| Âm thanh nếu có | Soạn lời, chọn bản thu và đề xuất thời điểm phát | Đồng bộ bản thu hoặc giọng tổng hợp phi nơ-ron theo quy tắc | Lời thoại và bản phối |
| Hoàn thiện | Xem lại tính liên tục, đối chiếu mục tiêu, đề xuất sửa | Sau khi duyệt preview, render, ghép phim, kiểm tra thời lượng và đóng gói | Nghiệm thu bản cuối trước khi phát hành |

## Khi thiếu chức năng

Agent sản xuất không sửa mã nguồn, ghi trực tiếp vào SQLite, thay đổi dự án ngoài CLI, gọi thẳng Blender hay FFmpeg hoặc tự viết chương trình thay cho KAE. Agent không dùng AI để tạo hình ảnh, giọng nói, chuyển động hay video.

Ví dụ, nếu cần nhập nguyên dự án từ nguồn ngoài mà danh sách lệnh thiếu `project import`, Agent giữ bản nháp riêng và dừng bước nhập. Ghi vào biên bản bàn giao tên dự án, thao tác cần có, phiên bản Core, kết quả tra cứu và bước cuối đã xác nhận. Kết quả kiểm tra dự án hiện có không chứng minh bản nháp hợp lệ. Người phụ trách có thể điều chỉnh kế hoạch hoặc chuyển yêu cầu cho nhóm phát triển. Khi có phiên bản hỗ trợ, tra cứu lại khả năng và kiểm tra dữ liệu sau khi nhập.

Khi tái sử dụng nhân vật và diễn xuất, thực hiện [quy trình thư viện cục bộ](../engine/library.md).

Với MP4 ngắn, Agent chọn camera, kiểm tra schema movie và gọi [project movie](../engine/offline.md#xuất-mp4-full-hd-từ-06). Kiểm tra số khung hình, fps, độ phân giải và tệp tại data.path trước khi bàn giao.

Đối với mô hình có sẵn, Agent kiểm tra quyền sử dụng và dùng [quy trình nhập tài nguyên 0.7](../engine/models.md). Phải đọc cảnh báo về vật liệu và tư thế trước khi chọn mô hình cho một cảnh.

Với mô hình nhập có xương, Agent chọn clip và ánh xạ, KAE thực hiện [project animate](../engine/skeletal.md) và kiểm tra tệp nguồn. Agent xem lại tư thế trước khi xuất phim.

### Dùng lại chuyển động xương từ 0.9

Agent tra giấy phép và action cho từng mô hình, chọn chuỗi, nhịp, đường đi và duyệt video. KAE kiểm tra dữ liệu, nội suy, tính IK khi được yêu cầu và dựng phim ngoại tuyến. Xem [quy trình CLI](../engine/sequence.md).

### Duyệt cảnh từ 0.10

Agent chọn cảnh bằng library search scene, kiểm tra quyền sử dụng, chuẩn bị diễn viên và dùng project use-scene. Agent đặt nhịp biểu cảm, góc máy, điểm cắt và duyệt các khung trước và sau điểm cắt. KAE tính tư thế, ánh sáng và hình ảnh theo [dữ liệu khai báo](../engine/direction.md). Lưu tệp cài đặt máy quay cùng dự án khi bàn giao.

### Ghép cảnh và lời thoại 0.11

Agent chọn cảnh, ghi lời thoại, chuẩn bị WAV hợp lệ và khai báo các mốc tương tác. Gọi schema validate timeline, project inspect-timeline rồi project timeline. KAE thực hiện phép tính khẩu hình, trộn và dựng. Agent kiểm tra nội dung nghe được, độ khớp hình và tiếng, vị trí đặt vật và điểm cắt. Bàn giao cả WAV và tệp timeline theo [quy trình 0.11](../engine/timeline.md).

### Chốt tập và dựng tiếp 0.12

Agent duyệt chuyển động và lịch âm thanh, tạo ID tập mới, ghi lại project_id và revision trả về. Dùng queue add và lưu ID việc. Dùng queue info khi cần xem tiến độ, queue run với cùng ID khi tiếp tục. KAE kiểm tra khung và đầu ra theo [quy trình hàng đợi](../engine/queue.md). Agent duyệt chuyển động, tiếng và điểm cắt trước khi bàn giao.

### Bàn giao 0.13

Agent chọn bản thu, kiểm tra mốc thoại, thứ tự đoạn và quyền chia sẻ. KAE đóng gói khi chốt tập, kiểm tra đầu ra, ghép các việc đã hoàn thành và ghi báo cáo. Agent so sánh mã băm khi mở lại, nghe và xem điểm nối trước khi quyết định dọn cache. Xem [các lệnh bàn giao](../engine/delivery.md).

### Chuẩn bị giọng bên ngoài từ 0.14

| Bên thực hiện | Công việc |
| --- | --- |
| Agent bên ngoài | Chọn diễn viên, lời, giọng và nhịp. Giữ giọng đã duyệt theo vai. Khi thử vai mới, ưu tiên Kokoro và Qwen3-TTS cho tiếng Anh, VieNeu cho tiếng Việt trong môi trường độc lập ngoài KAE và pipeline. Dùng bản thu khi cần đầu vào phi AI. eSpeak NG dành cho bản nháp. Ghi nguồn và quyền sử dụng. |
| Agent qua CLI KAE | Dùng audio intake xác minh WAV. Tìm cấu hình bằng library search voice, nghe WAV của audio preview, thay cue và kiểm tra đoạn thoại trước điểm cắt. Đóng gói sau khi duyệt. |
| KAE | Kiểm tra dữ liệu, xử lý WAV, điều khiển miệng và trộn âm. Không khởi chạy hay gọi dịch vụ tổng hợp giọng. |
| Người duyệt | Nghe chất giọng, dấu tiếng Việt, độ rõ, sự nhất quán nhân vật và kiểm tra quyền phát hành. |

Chỉ chuyển WAV và JSON đã kiểm tra. Giữ SDK, môi trường ảo và trọng số ngoài KAE. Khi công cụ ngoài gặp lỗi, báo vai còn thiếu và giữ nhãn nháp. Khi đổi WAV, cập nhật mốc thoại, khẩu hình, cử chỉ và phụ đề trước khi duyệt lại. [Quy trình mẫu](../engine/voice.md).

### Duyệt và xuất bản 0.16

Agent có thể chọn fast khi duyệt nhịp cảnh. Khi xuất bản chính, kiểm tra studio của từng cảnh và bỏ fast trước khi chốt tập mới. Nếu thay nhạc, chọn việc nguồn đã duyệt và dùng --reuse-from. Đọc số khung dùng lại trong queue report. Kiểm tra điểm nối, khẩu hình và tiếng trước khi dọn cache. Xem [cách chạy](../engine/performance.md).
