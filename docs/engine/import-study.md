# Khảo sát nhập tài nguyên 0.7

## Lựa chọn đề xuất

Dùng bộ nhập GLB và FBX có sẵn của Blender trong tiến trình riêng. Ưu tiên GLB tự chứa cho mẫu đầu tiên. Xem [triển khai 0.7](models.md) để biết các định dạng đã hỗ trợ.

| Công cụ | Căn cứ và quyết định |
|---|---|
| [glTF-Blender-IO](https://github.com/KhronosGroup/glTF-Blender-IO) | Apache-2.0. Có sẵn bản 4.5.51 trong Blender đang dùng. Đã thử GLB với armature và chuyển động. |
| [Blender FBX](https://github.com/blender/blender/tree/main/scripts/addons_core/io_scene_fbx) | GPL-2.0-or-later theo mã nguồn bản cài 5.13.1. Đã thử FBX nhị phân 7400. |
| [Assimp](https://github.com/assimp/assimp/blob/master/LICENSE) | BSD 3 điều khoản. Cân nhắc khi cần đọc nhiều định dạng bên ngoài Blender. Chưa cần thêm thư viện native. |
| [trimesh](https://github.com/mikedh/trimesh) | MIT. Có thể đánh giá cho kiểm tra hình học nếu cần. |
| [pygltflib](https://pypi.org/project/pygltflib/) | Có thể đọc cấu trúc glTF trước khi dựng. Chưa chọn hoặc phân phối, cần xác nhận giấy phép đúng phiên bản nếu đưa vào. |

## Phép thử lặp lại được

Chạy từ thư mục nguồn. Script tạo mô hình tổng hợp cục bộ trong phiên Blender mới, xuất và nhập lại qua từng định dạng rồi tự dọn tệp. Không chạy trong phiên đang chỉnh sửa cảnh.

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/checks/blender_import.py
```

Khối lập phương có một vật liệu, một xương xoay 45 độ và toàn bộ đỉnh có trọng số 1. Tại khung 1, 7 và 13 ở 24 fps, tâm lưới sau biến dạng khớp bản gốc trong 1 mm ở cả hai định dạng. Cả hai giữ liên kết armature và action. Với mẫu này, GLB có 24 đỉnh còn FBX có 8. Tránh dùng số đỉnh làm tiêu chí duy nhất. Dùng disable_bone_shape=True để bỏ Icosphere phụ của bộ nhập glTF. Mẫu FBX cần anim_offset=1 để khớp mốc khung đầu.

## Điều kiện trước khi triển khai

Agent bên ngoài chọn tài nguyên, xác minh quyền sử dụng và nguồn gốc, lưu phiên bản và giấy phép. Trình nhập cần kiểm kê đối tượng, vật liệu, ảnh, xương, trục và đơn vị, kiểm tra tham chiếu tệp cục bộ, rồi chuẩn hóa trước khi đăng ký. Cần kiểm chứng mô hình nhiều xương, nhiều clip, texture, tỉ lệ, root motion và chuyển động trên nhân vật đích. Kiểm thử trên đây chưa chứng minh được các trường hợp đó. Workbench của bản 0.6 chỉ dựng hình khối KAE, dùng màu vật liệu và ánh sáng studio.
