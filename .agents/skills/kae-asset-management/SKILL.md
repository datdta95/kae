---
name: kae-asset-management
description: Dùng khi nhập, tái sử dụng hoặc thay kit, mô hình, chất liệu, giọng, nhạc và dữ liệu nguồn KAE giữa nhiều shot hoặc tập.
---

# Quản lý tài sản KAE

## Chốt bản dùng cho từng shot

1. Từ bản dựng thử, liệt kê tài sản thực sự xuất hiện hoặc nghe thấy. Tách bản nháp, bản duyệt và bản dùng trong phim theo cách tổ chức quanh bản dựng của [Blender Studio](https://studio.blender.org/tools/pipeline/workflow). Dùng bảng ngoài dự án, mỗi dòng ghi ID, loại, tác giả, URL hoặc hợp đồng, quyền sửa và phát hành, yêu cầu ghi công, bằng chứng đồng ý dùng giọng nếu có, phiên bản, shot phụ thuộc và người duyệt. Nguồn thiếu quyền rõ ràng chỉ dùng khi phạm vi cho phép. Đánh dấu chặn phát hành nếu chưa xác minh.
2. Thử tài sản ở góc máy và tỷ lệ thật trong preview ngắn. Kiểm tra kích thước, hướng, điểm tựa, rig, vật liệu và liên kết thiếu. Với âm thanh, nghe đoạn chuyển từ bản cũ sang mới trong ngữ cảnh. Ghi ID và revision do CLI trả về. Chỉ làm việc với dự án qua CLI theo hợp đồng đang chạy. Giữ AI ngoài KAE và pipeline.
3. Với Python 3.11+, từ thư mục skill, lập danh sách cho các bản nguồn cục bộ được chỉ định. Thay đường dẫn ví dụ, lưu báo cáo mới ở thư mục làm việc ngoài dự án.

```sh
python3 scripts/inventory.py "$SRC" kit.json mix2.wav > "$WORK/sources-v1.json"
python3 scripts/inventory.py "$SRC" --check "$WORK/sources-v1.json"
```

Mã 0 xác nhận các tệp được liệt kê khớp, 1 báo thay đổi, 2 báo lỗi đọc hoặc tham số. Bổ sung texture, font, phụ thuộc và bản quyền riêng. Script không tự tìm tệp mới hoặc xác nhận giấy phép.

4. Khi đổi nguồn, tra bảng để mở lại đúng shot bị ảnh hưởng, kiểm tra cả điểm nối và các bản dịch. Bàn giao bảng, danh sách băm, bản duyệt cũ và phạm vi cần dựng lại cho `$kae-production`. Thử phục hồi từ bản sao sang thư mục riêng và so lại trước khi xóa bản nháp nếu đã được phép xóa. Tham khảo [Academy về lưu trữ phim](https://www.oscars.org/sites/oscars/files/long-term_management_and_storage_of_digital_motion_picture_materials.pdf).

## Công cụ dựng KAE tùy chọn

Xem thư viện ví dụ examples/animals-nine.json gồm cat, cow, rooster, fish, frog, duck, zebra, elephant, giraffe. Kiểm tra `kae schema validate kit --json`, nhập qua `kae library add kit --json`. Dùng `kae library info kit --asset animals-nine --json` đối chiếu trước khi tái sử dụng. Ghi SHA-256 của kit và GLB. Không gán giấy phép của mô hình mẫu Quaternius cho các tài sản tự dựng.

## Lập kế hoạch hành động và kiểm tra cảnh

Xem examples/Avocado.json và examples/WaterBottle.json. Nhập bằng library import model với đường dẫn workspace khớp tệp GLB. Giữ nguồn, giấy phép CC0 và SHA-256. Đường model chỉ lưu màu lấy mẫu, không tự chuyển thành asset solid cho Plan.

## Dựng tập từ cảnh ngắn

Có thể nhập BarramundiFish và Lantern qua library import model bằng manifest trong examples. Xác minh SHA-256 và giữ tên tác giả. Phân biệt kho model GLB với kit hình khối khi dàn cảnh. Xem docs/engine/harvest.md.
