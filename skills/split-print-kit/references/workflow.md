# Tạo và kiểm tra chốt

Các lệnh dưới đây chạy từ thư mục skill. Đặt thư mục đầu ra mới trong dự án người dùng. Dùng môi trường Python riêng, cài bằng `python3 -m pip install -r scripts/requirements.txt`. Đã thử với manifold3d 4.0 và trimesh 5.2. Dùng các đường dẫn tuyệt đối nếu làm việc từ nơi khác.

Nếu cần bảo toàn màu và độ nét, làm theo [quy trình giữ chi tiết](high-detail.md) từ bước đọc lưới. Dùng các hàm Python tạo khớp bên dưới với phôi đã gắn vật liệu. Xuất bằng `Surfaces.save` để lưu cả STL và bảng màu từng mặt. Lệnh `audit.py` nhận thêm `--hd` khi đã cài meshlib-core.

## Chọn biên dạng trước khi chạy công cụ

Khi có nhiều bộ phận chồng mép, dùng tên mesh hoặc collection để gán mỗi tấm giáp cho đúng phôi. Giữ chốt và vùng tựa trong lõi. Đặt trục Z cục bộ theo hướng rút phần cần bảo toàn. Chiếu bề mặt gần nhất của nó theo trục đó rồi khoét phía nhận theo biên dạng chiếu, cộng khoảng hở. Chỉ khoét vùng có thể va chạm. Kiểm tra lát cắt để phát hiện gờ mỏng, lỗ xuyên và mảnh rời. Nếu hai mặt quấn vào nhau, đổi trục, thứ tự hoặc tách thêm chi tiết.

## Tạo đường ráp theo mặt cong

Dùng hai STL kín **chưa tạo chốt**, đặt đúng tư thế lắp trong cùng hệ tọa độ mm. File đầu mang chốt, file sau nhận lỗ. Ví dụ dưới đây dùng hai phôi gối trái của Kämpfer 300 mm. Đo lại tâm và trục cho phôi khác. Các STL thành phẩm đã căn về gốc riêng nên không dùng trực tiếp làm phôi.

```sh
python3 scripts/printkit.py mate shinL.stl thighL.stl --keep female --center 43.160762 -6.974537 108.686541 --axis 0 0.403 1 --size 7.9161 6.73043 7.55575 --pad 7.5 --support 9.3 --reach 30 --out knee-kit
```

| Tham số | Cách chọn |
|---|---|
| keep | `female` giữ đường bao phía lỗ, `male` giữ phía chốt. Trục luôn hướng từ chốt sang lỗ. |
| pad | Bán kính bệ tròn, đủ bao cả góc lỗ và phần thành yêu cầu. Đo trên vùng khuất đủ dày. |
| support | Độ sâu gia cố mỗi phía từ mặt chuẩn. Đảm bảo trụ nối được vào lõi, không trồi ra ngoài. |
| reach | Nửa cạnh vùng xử lý theo hệ trục khớp. Đủ để bao hết phần chồng, tránh lan sang bộ phận khác. |
| pitch | Bước lấy mẫu mặt cong, mặc định 0,22 mm. Vùng tạo mặt tựa trên phôi được giữ có bán kính pad cộng 4 lần pitch. Kiểm tra vùng này trước khi chạy. |
| relief | Khoảng lùi theo trục trên phần cong, mặc định 0,23 mm. Tách biệt với gap ở thành chốt và seam giữa hai mặt tựa. |

Lệnh tạo bệ cục bộ, chiếu mặt gần nhất theo trục, khoét phần có thể vướng khi trượt rồi đặt chốt. Trước khi xuất, công cụ so từng khối với phôi của chính nó bên ngoài vùng gá, kiểm tra cả mất vật liệu trên phía được giữ. Sau khi xuất, đọc lại STL và kiểm tra đường lắp với bước 0,5 mm. Nếu kiểm tra thất bại, xem lại mặt cắt, hướng rút, phần giao và kích thước vùng gá. Không sử dụng bộ xuất dở. Bảo toàn đúng phôi phụ thuộc việc phân nhóm nguồn ban đầu. Kiểm tra trực quan thêm các mép mỏng và phần bị khoét.

Với cẳng chân có hai khớp, chạy trong cùng tiến trình Python sau khi thêm scripts vào đường dẫn import. Ví dụ dùng phôi nguồn đã quy đổi mm, cùng tư thế với ví dụ trên.

```python
from printkit import load
from contour import mate

shin, thigh, boot = map(load, ["shinL.stl", "thighL.stl", "bootL.stl"])
shin, thigh = mate(shin, thigh, [43.160762, -6.974537, 108.686541],
                   [0, .403, 1], [7.9161, 6.73043, 7.55575],
                   keep="female", pad=7.5, support=9.3, reach=30)
shin, boot = mate(shin, boot, [6.11*11.624229, .37*11.624229, 1.878*11.624229],
                  [.363, -.127, -1], [.487*11.624229, .414*11.624229, .473*11.624229],
                  keep="female", pad=5.85, support=7.9, reach=31)
```

Lưu ba kết quả bằng `save` và kiểm tra cả cụm theo mục Nhiều chi tiết. Với đường ráp tự dựng, có thể gọi `contour.check_source(result, source, allowed, label, preserve=True)` trên hình học cùng hệ tọa độ trước khi làm tròn STL. allowed là danh sách khối Manifold giới hạn chặt ở chốt, ổ và gân. Chỉ đặt preserve=True khi cần giữ cả hình dạng ban đầu ngoài vùng gá.

## Cắt một phôi STL kín

Ví dụ cho phôi có tâm tại gốc, đủ vật liệu ở cả hai phía. Thay số sau khi đo tiết diện. Trục chỉ từ nửa mang chốt đến nửa có lỗ.

```sh
python3 scripts/printkit.py split /path/to/stock.stl --center 0 0 0 --axis 1 0 0 --size 6 5 7 --gap 0.24 --wall 1.0 --seam 0.13 --extra 0.46 --out /path/to/kit
python3 scripts/printkit.py coupons --size 6 5 7 --gap 0.24 --extra 0.46 --out /path/to/test
```

- size là rộng, cao và chiều dài tính từ mặt phẳng giữa. gap là độ hở mỗi bên, seam là tổng khe giữa hai mặt ghép, extra là phần sâu thêm ở đáy. wall là bề dày tối thiểu dùng để kiểm tra vật liệu cục bộ trước khi khoét. Mọi độ dài tính bằng mm.
- Mẫu thử dùng gap trừ 0,08, gap và gap cộng 0,08. Số vạch tăng theo độ hở. Cần gap lớn hơn 0,08 cho công cụ tạo mẫu. In cùng vật liệu, hướng lớp tương ứng và hậu xử lý dự kiến. Chọn kiểu trượt vừa tay trước khi dán.
- split thực hiện một nhát cắt phẳng xuyên toàn phôi, xuất hai STL và parts.json rồi tự kiểm tra. Khi đường cắt đi qua chi tiết khác, cô lập phôi trước hoặc dùng vùng boolean cục bộ. Không dùng mặt cắt xuyên toàn nhân vật nếu chỉ muốn tách vai.
- Với GLB hoặc Blender, lấy lưới đã áp dụng biến đổi thế giới và modifier, chuẩn hóa đơn vị và kiểm tra tính kín trước. Tránh nhập STL đã đưa về gốc làm phôi của lượt cắt tiếp theo mà quên cộng lại origin.

## Nhiều chi tiết

Thêm thư mục scripts vào đường dẫn import của mã dựng trong dự án. Giữ các phôi ở tọa độ lắp ráp chung đến khi hoàn tất.

- printkit.load(path) đọc một STL kín. printkit.split(stock, center, axis, size, gap, wall, seam, extra) trả về hai Manifold mang chốt và lỗ. Với hai mặt ghép phẳng đã tạo ở hai phía cách tâm seam/2, dùng printkit.joint(a, b, center, axis, size, ...) để thêm chốt khác. Kiểm tra thêm khoảng cách giữa các chốt và đến các lỗ lân cận sau mọi phép cắt.
- printkit.save(m, folder, name) ghi STL vào thư mục đã tạo, căn giữa XY và hạ Z tối thiểu về 0. Lưu dict trả về vào parts. Mỗi bản ghi chứa name không có đuôi và origin là vector cộng lại khi lắp. Không xoay STL sau khi xuất nếu chỉ lưu vector tịnh tiến.
- Trong thư mục bộ in đặt STL/ và parts.json. Với mỗi chốt lưu một joint, kể cả các chốt cùng mặt. Mỗi step chứa tên một thành viên của cụm di động và một thành viên của cụm đứng yên. Sau mỗi bước cả hai cụm trở thành một. Hướng rút suy ra từ toàn bộ joint qua biên giữa hai cụm.

Ví dụ cấu trúc tối thiểu với số giả định minh họa.

```json
{
  "parts": [{"name":"A","origin":[0,0,0]}, {"name":"B","origin":[0,0,20]}],
  "joints": [{"male":"A","female":"B","axis":[0,0,1],"center":[0,0,20],"w":6,"h":5,"depth":7}],
  "steps": [["A","B"]]
}
```

```sh
python3 scripts/audit.py /path/to/kit --step 1
```

Có thể truyền --order /path/to/order.json chứa riêng mảng steps. Trình kiểm tra phát hiện giao thể tích, hướng chốt mâu thuẫn và cụm chưa ghép. Nó lấy mẫu ở 0,05 / 0,2 / 0,5 / 1 mm và các bội số của step đến khi hình chiếu hai khối tách rời. Giảm bước ở chi tiết mỏng. Đây là kiểm tra tịnh tiến rời rạc theo trục đã khai báo. Cần kiểm tra riêng đường xoay, va chạm giữa hai mẫu liên tiếp, hình dạng chốt thực, độ bền, biến dạng vật liệu, support và giới hạn máy. Khi lỗi, sửa nguồn rồi xuất sang thư mục mới để tránh trộn kết quả.

Nếu có va chạm, công cụ liệt kê mọi cặp vướng ở mỗi giai đoạn trong một lần chạy, kèm vị trí đầu tiên và thể tích giao. Sửa cặp có thể tích lớn trước, vì các cặp nhỏ thường cùng một nguyên nhân.

## Đo độ sẵn sàng để in

```sh
python3 scripts/measure.py /path/to/kit --bed 218 123 220 --thin 0.8
```

Lệnh thử xoay từng độ quanh trục Z rồi in ra kích thước nhỏ nhất vừa khổ, kèm thể tích, tỉ lệ mẫu có thành mỏng và trọng tâm cả bộ. Lệnh trả mã lỗi khi có khối không vừa ở tư thế đứng hiện tại. Khối đó có thể vẫn vừa khi in nghiêng. Độ dày lấy mẫu dọc pháp tuyến nên cạnh sắc luôn bị tính là mỏng: dùng để tìm chỗ cần xem, không dùng làm mức đạt. Trọng tâm giả định các khối đặc và cùng khối lượng riêng.
