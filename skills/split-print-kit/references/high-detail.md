# Giữ chi tiết và màu khi tách bộ in

## Chuẩn bị nguồn

1. Giữ bản gốc, ghi lại kích thước, camera và ánh sáng. Chụp toàn thân và cận cảnh các nét nhỏ trước khi xử lý. Dùng cùng thiết lập khi đối chiếu sau cùng.
2. Lấy lưới đã áp dụng modifier và biến đổi thế giới. Với Blender, dùng `calc_loop_triangles()` trên mesh đã đánh giá. Với mỗi tam giác, tra `material_index` qua các slot của đối tượng. Với GLB, giữ vật liệu theo primitive. Đổi tọa độ sang mm. Nếu biến đổi phản chiếu, đảo thứ tự đỉnh của từng tam giác. Giữ tên vật liệu cùng thứ tự với các mặt.
3. Phân nhóm theo bộ phận. Kiểm tra từng vỏ, hàn đúng các đỉnh trùng trên biên, bịt lỗ thực sự cần kín và nối chi tiết rời bằng gân khuất. Khi lọc hay sắp xếp mặt, áp dụng đúng phép lọc hoặc hoán vị cho nhãn vật liệu. Kiểm tra rãnh thoát và chiều dày theo máy in.
4. Hợp khối bằng boolean trên từng phôi. Tránh voxel hóa toàn mẫu vì có thể lấp rãnh và bo cùn mép giáp. Khi buộc phải dựng lại một vùng, đo nét nhỏ nhất, lưu tham số và đối chiếu trước sau. Gán lại vật liệu cho vùng thay đổi.

## Giữ nhãn qua các phép cắt

Dùng môi trường Python trong [hướng dẫn chạy](workflow.md), thêm `meshlib-core` cho kiểm tra tự giao. Đã thử với meshlib-core 3.2.0.75. Thêm thư mục `scripts` vào PYTHONPATH. Ví dụ dưới đây tạo một cặp phôi thử có nhiều màu. Thay tên bằng vật liệu có thật trong file Blender nguồn.

```python
from pathlib import Path
import json
import trimesh as tr
from detail import Surfaces
from printkit import M, split

kit = Path("kit-test")
surface = Surfaces("graphite")
box = tr.creation.box((20, 20, 24))
body = surface.source(box.vertices, box.faces, ["blue", "steel"] * 6)
trim = surface.tag(M.cube([4, 5, 12], center=True).translate([10, 0, 0]), "orange")
axis = [0, 0, 1]
center = [0, 0, 0]
a, b = split(body + trim, center, axis, [5, 4, 5])
rows = [surface.save(a, kit, "A"), surface.save(b, kit, "B")]
link = dict(male="A", female="B", axis=axis, center=center, w=5, h=4, depth=5)
data = dict(parts=rows, joints=[link], steps=[["A", "B"]])
(kit / "parts.json").write_text(json.dumps(data, indent=2))
```

- Dùng một đối tượng `Surfaces` cho cả bộ. `source` nhận một khối kín với một tên vật liệu cho từng tam giác. `tag` gắn một vật liệu cho cả phôi đơn sắc. Gắn nhãn mọi phôi gốc trước khi hợp nhất. Mặt do dụng cụ cắt, bệ và chốt tạo ra sẽ nhận vật liệu mặc định khi chưa có nhãn.
- Với hai mép giáp cong, dùng `contour.mate` theo [tham số vùng khoét](workflow.md) thay cho `split`. Giữ các Manifold trong bộ nhớ qua mọi khớp. Gọi lại `as_original()`, xuất qua `printkit.save` hoặc đọc lại STL giữa chừng sẽ làm mất liên kết vật liệu.
- `surface.save` nhận thư mục gốc của bộ in. Mỗi file `STL/A.stl` đi cùng `Paint/A.paint.npz` gồm tên vật liệu, chỉ số theo thứ tự tam giác và SHA-256 của STL. Lưu cả thư mục Paint và parts.json để dựng lại. Xuất lại cả cặp khi thay đổi STL.
- Giữ dung sai đơn giản hóa nhỏ so với nét cần in. Mặc định là 0,0001 mm, đặt `tolerance=0` để bỏ bước này. Sau khi làm tròn về float32, công cụ chỉ thử dịch đỉnh của các tam giác tự giao trong giới hạn 0,018 mm. Xem `max_stl_adjustment_mm` của từng phần và đo lại chỗ ghép. Khi lỗi, sửa phôi và xuất sang thư mục mới. Kiểm tra lại các lỗ, rãnh và mép dù thể tích tổng gần như giữ nguyên.

## Kiểm tra và dựng cảnh từ STL đã xuất

Chạy từ thư mục chứa SKILL.md. Dùng Blender ở chế độ nền, chỉ định một đường dẫn đầu ra mới.

```sh
python3 scripts/audit.py kit-test --hd --step 0.5
blender --disable-autoexec -b --factory-startup --python-exit-code 1 --python scripts/blender_hd.py -- Source.blend kit-test Print.blend
```

`--hd` kiểm tra thêm tam giác tự giao ở từng file STL. Lấy mẫu đường ráp theo bước phù hợp với độ mỏng chi tiết. Sau khi sửa vị trí hoặc kích thước chốt, kiểm tra lại cả bộ và in mẫu thử.

`blender_hd.py` đọc trực tiếp tam giác STL nhị phân, xác minh mã băm và đặt lại từng chi tiết theo origin. Dùng `--paint /path/to/maps` nếu bảng màu nằm ngoài thư mục Paint. Script lấy vật liệu theo tên từ file Blender nguồn, dựng một cảnh đã ráp với đèn và camera tự căn, lưu rồi mở lại kiểm tra đối tượng, vị trí và vật liệu từng mặt. Nếu chỉ có GLB, nhập vào Blender và lưu bản nguồn với tên vật liệu thống nhất trước. Tạo thêm cảnh tách rời và cận cảnh bằng bản sao dùng chung mesh. Không phủ lưới gốc lên lưới in để che chi tiết đã mất.

STL chỉ mang hình học trong quy trình này. Màu nằm trong bản Blender. Bảng nhãn không phục hồi UV, màu đỉnh, pháp tuyến tùy chỉnh hay ảnh ngoài. Với vật liệu phụ thuộc các dữ liệu đó, chuyển thuộc tính từ nguồn, đóng gói ảnh và kiểm tra riêng. So cảnh nguồn và cảnh in với cùng camera, đèn và quản lý màu trước khi kết luận. Đường nét do shader hoặc Cavity tạo ra sẽ không nổi trên vật in nếu chưa được tạo thành hình học.
