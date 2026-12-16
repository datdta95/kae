# Diễn xuất hội thoại trong Studio

Bật `studio` trong Plan rồi khai báo người nói và người nghe theo từng lượt. Ví dụ này dùng vai `pip` và `mia` từ cảnh tặng táo.

```json
{
  "type": "say",
  "speaker": "pip",
  "listener": "mia",
  "language": "en-us",
  "text": "Here, Mia. An apple for you!",
  "mood": "gentle",
  "pause": 10
}
```

`listener` là vai khác người nói và có nhóm mắt trong kit đã đăng ký. Khi bỏ trống, vai chính lắng nghe nếu một vai khác nói và vai chính có mắt. Trong các trường hợp còn lại, engine chọn vai có mắt gần người nói nhất trên mặt phẳng XY tại thời điểm bắt đầu câu. Các vai ở cùng khoảng cách được sắp theo tên. Vai đứng ngoài cuộc giữ nguyên cử chỉ được biên đạo riêng.

Engine hướng đầu của hai vai về phía nhau và dùng đồng tử khi kit có nhóm tương ứng. Vai nói nghiêng thân theo sắc thái câu. Vai nghe phản ứng muộn hơn và thay đổi nhịp nghiêng thân, nhướn mày, chớp mắt giữa các lượt. Đoạn thoại ngắn ưu tiên giữ hướng nhìn. Nhịp nhìn có thể kéo qua khoảng nghỉ `pause`, còn cử chỉ nhấn của người nói kết thúc cùng câu thoại. Các động tác tay khi nhặt và trao đạo cụ tiếp tục dùng cue riêng.

Dựng thử bằng `kae story preview` rồi xem cảnh có tiếng và tắt tiếng. Kiểm tra hai vai nhìn đúng nhau, cử chỉ khớp câu và mắt đọc được ở góc máy đã chọn. Với cảnh đông nhân vật, khai báo `listener` từng lượt để giữ ý đồ diễn xuất. Quy tắc chọn phản ứng dựa vào dữ liệu Plan và vị trí vai. Nó áp dụng cho thoại thử bằng eSpeak NG và không đánh giá ngữ nghĩa câu.
