---
id: KAE-CHARACTER-BUILDER
title: Character Builder
version: 1.0
status: Draft
owner: KAE Development
based_on: KAE Technical Specification 0.2, §1.2, §3 và §7 Phase 2
---

# Character Builder

Builder xuất một mẫu nhân vật tĩnh từ một asset kit. Đầu vào JSON gồm `parts` theo schema asset và `materials` theo schema cảnh KAE. Trường `mouth` tùy chọn phải trỏ tới ID một phần có trong asset. Mỗi phần dùng `kind: "solid"` và một trong ba khối `box`, `sphere`, `cylinder`. ID của các phần và vật liệu phải duy nhất. Mỗi `material_id` phải trỏ tới một vật liệu khai báo.

Builder dùng các khối và phép biến đổi của KAE, rồi đổi tọa độ từ Z-up sang Y-up khi xuất GLB 2.0. Vật liệu giữ màu, độ nhám và hệ số kim loại đã khai báo. Mỗi phần mặc định có tên và mesh riêng trong GLB. Khi bật union, Manifold hợp các phần dùng cùng `material_id`. Dữ liệu `groups` và `mouth` phục vụ kiểm tra asset. Kết quả xuất là hình học tĩnh.

## Sử dụng

Cài nhóm phụ thuộc hình học trong môi trường ảo của KAE.

```sh
.venv/bin/pip install -e '.[geometry]'
```

Trong workspace đã đăng ký kit `kinetic` có asset `pointer`, chạy lệnh sau.

```sh
kae character build pointer --asset kinetic --json
kae character build pointer --asset kinetic --union --json
```

Hai lệnh lần lượt tạo `outputs/characters/kinetic-pointer.glb` và `outputs/characters/kinetic-pointer-union.glb` trong workspace. GLB có thể dùng làm tệp nguồn cho [lệnh nhập mô hình](models.md).

API [builder.py](../../kae/character/builder.py) nhận `build_character(data, union=False)` và trả về `bytes`. Builder xử lý cục bộ trên CPU. Trimesh xuất GLB. Chế độ union cần Manifold.

## Lịch sử sửa đổi

| Version | Ngày | Vai trò | Thay đổi |
|---|---|---|---|
| 1.0 | 2026-12-16 | Developer | Bản đầu |
