# Blender Cycles trên Debian

Core tiếp tục chạy trên CPU. Có thể chọn thiết bị Cycles trong `project preview`, `project movie`, và từng shot của `project timeline` hoặc của tập trong hàng đợi. `film build` ghép MP4 đã dựng. FFmpeg dùng libx264 trên CPU khi mã hóa.

## Kiểm tra trên máy dựng

Kích hoạt môi trường có KAE, Blender, FFmpeg và ffprobe trong PATH. Dùng `kae schema show movie --json` để kiểm tra có trường cycles. Với bộ cài ngoại tuyến đã giải nén, chạy từ thư mục chứa INSTALL.md.

```bash
source .venv/bin/activate
nvidia-smi -L
python3 examples/cycles_benchmark.py --samples 8 --repeats 3 > benchmark.json
```

Từ repo, thay đường dẫn script bằng `scripts/checks/cycles_benchmark.py`. Script tạo workspace tạm, dựng khung 19 của hosted_greeting tại 1280 × 720 và kiểm tra thiết bị Blender đã chọn. Thời gian bao gồm lệnh CLI, khởi động Blender, dựng và kiểm tra ảnh. Mã SHA-256 tính trên pixel RGB giải mã, không phụ thuộc metadata PNG. Tỷ lệ cuda_speedup lấy trung vị CPU chia cho trung vị CUDA khi đủ lượt CUDA thành công. Giá trị null nghĩa là chưa thể so sánh. Một lần thử CUDA thất bại được ghi trong results, không được tính vào thời gian GPU.

## Chọn thiết bị

Với preview, thêm trường device vào JSON bên cạnh samples và lights. Cấu hình cũ mặc định dùng CPU. Với movie, giữ camera và background ở ngoài, thêm khối cycles như sau.

```json
{
  "camera": {"position": [0,-6,2], "target": [0,0,1], "lens_mm": 48},
  "background": [0.4,0.5,0.7],
  "cycles": {
    "device": "auto",
    "samples": 8,
    "lights": [
      {"position": [-2,-4,5], "target": [0,0,1], "power": 450, "size": 3, "color": [1,0.95,0.9]}
    ]
  }
}
```

- `cpu` chọn CPU. Đây là mặc định của Cycles. Nếu bỏ cả khối cycles thì movie vẫn dùng Workbench.
- `auto` chọn thiết bị CUDA nếu Blender liệt kê được. Nếu không có, Cycles chọn CPU. Nếu Blender lỗi khi chạy CUDA, KAE thử lại toàn bộ đoạn trên CPU trong thư mục tạm khác. Không trộn khung hình từ hai lượt.
- `cuda` chỉ cho phép CUDA. Nếu không có thiết bị phù hợp, lệnh báo lỗi. Không dùng chế độ này để yêu cầu Intel UHD hay NVENC.

Kết quả JSON thành công có data.device.requested, selected, devices và reason. Đây là cấu hình thực tế mà trình điều khiển Blender đã chọn. Việc đo tải và bộ nhớ GPU cần công cụ trên máy chủ. Kiểm tra cả khả năng truy cập thiết bị của phiên chạy lẫn danh sách CUDA của Blender. PCI nhận diện card chưa đủ để khẳng định phiên có thể dựng bằng card.

## Dựng timeline và chạy tiếp hàng đợi

Đặt khối `cycles` ở `timeline.shots[i].movie.cycles` khi khai báo tập bằng `episode add`. Cùng cấu hình được dùng trong `shots[i].movie.cycles` khi gọi `project timeline` trực tiếp. Có thể dùng Workbench và Cycles ở các shot khác nhau trong cùng đoạn. Giới hạn mỗi timeline vẫn là 20 giây.

Kết quả `project timeline`, `queue run`, `queue info` và báo cáo job có trường `devices` dạng mảng khi có khung Cycles đã kiểm tra. Mỗi mục có số `shot` bắt đầu từ 1 và đối tượng `device` với các trường `requested`, `selected`, `devices`, `reason`. Khi mới đóng băng tập, dữ liệu tập chỉ ghi yêu cầu cấu hình. Thiết bị thực tế được xác nhận khi dựng.

Báo cáo `film build` chứa `source_devices` theo ID của các job Cycles đã được xác minh bằng SHA-256. Phim chỉ dùng job Workbench giữ cấu trúc báo cáo cũ.

- Với `device: "cuda"`, phiên không có GPU tương thích báo lỗi.
- Với `device: "auto"`, mỗi shot ưu tiên CUDA. Hàng đợi có thể thử lại trên CPU nếu lượt CUDA lỗi trước khi có khung nào của shot được xác thực.
- Sau khi có khung hợp lệ, hàng đợi cố định Blender build và thiết bị của shot. Khi thiết bị hoặc build thay đổi, tạo job mới để dựng lại, hoặc tiếp tục job trên môi trường ban đầu.
- Với `--reuse-from`, job mới phải dựng trước để xác định thiết bị cho shot Cycles. Lượt tiếp theo có thể dùng lại ảnh nếu cấu hình, lịch đến khung đó, backend, Blender build và thiết bị khớp. Workbench giữ cách dùng cache hiện có.

Có thể chạy thử một timeline ba khung có hình Workbench, hình CUDA và tiếng, rồi đóng băng tập và kiểm tra chạy tiếp trên GPU. Lệnh này yêu cầu Blender, CUDA và FFmpeg hoạt động trong cùng phiên.

```bash
KAE_CUDA_SMOKE=1 .venv/bin/pytest -q tests/test_production.py -k real_cuda
```

## Cảnh thử Full HD

Từ repo hoặc bộ cài sau khi kích hoạt môi trường, tạo một workspace mới. Đoạn thử dùng lại tạo hình Bunny và ngôi sao trong một cảnh mới, không có tiếng. Đầu ra là 1920 × 1080, 24 fps. Mỗi lần chạy script cần thư mục trống.

```bash
samples="$PWD/examples"
work=$(mktemp -d)
cd "$work"
kae workspace init --json
python3 "$samples/cycles_bunny.py" --device auto --frames 12 --samples 6
```

KAE ghi đường dẫn MP4 trong data.path của lệnh render. Script in trực tiếp phần data. Để xuất lại cùng cảnh với chất lượng cao hơn, chỉnh samples trong cycles.json (1–64) rồi chạy `kae project movie bunny --clip wave --json < cycles.json`. Tăng số mẫu có thể giảm nhiễu hạt, đổi lại thời gian dựng tăng. Tắt khử nhiễu AI trong mọi chế độ.
