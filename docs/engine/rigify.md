---
id: KAE-RIGIFY
title: Mẫu bộ xương Rigify
version: 1.0
status: Draft
owner: KAE Development
based_on: KAE Technical Specification 0.2, §1.2, §3 và §7 Phase 3
---

# Mẫu bộ xương Rigify

Lệnh `character rig` dùng Rigify trong Blender để xuất bộ xương mẫu động vật sang tệp `.blend`. Các mẫu hỗ trợ gồm `cat`, `bird`, `horse`, `wolf` và `shark` từ nhóm Animals của Rigify. Tệp chỉ chứa một armature metarig. Chỉnh xương cho khớp hình học và gắn mesh là các bước riêng trong Blender.

Cần có Blender với add-on Rigify đi kèm trên `PATH`. KAE khởi chạy Blender ở chế độ nền, ngoại tuyến, với thiết lập khởi tạo mặc định. KAE bật Rigify cho tiến trình xuất mà không lưu lại tùy chọn Blender.

```sh
kae character rig cat --json
```

Kết quả JSON gồm `path`, `template` và `bone_count`. Ví dụ trên tạo `outputs/characters/cat-rig.blend` trong workspace. Tên đã tồn tại sẽ báo lỗi xung đột. Có thể mở tệp bằng Blender để xem armature mẫu.

## Lịch sử sửa đổi

| Version | Ngày | Vai trò | Thay đổi |
|---|---|---|---|
| 1.0 | 2026-12-16 | Developer | Bản đầu |
