# Ví dụ Kämpfer V2.9

Bản trưng bày cao 300 mm gồm cả đế và trang bị. Bộ này dùng 24 khối, 30 cặp chốt và 23 thao tác lắp ở Rev 3. Chọn lại số khối và thông số khi đổi mẫu.

- Tách ở cổ, eo, vai, khuỷu, hông, gối và cổ chân. Giữ bàn tay cùng cẳng tay. Tạo đùi, gối kèm cẳng chân và bàn chân từ ba nhóm nguồn riêng. Giữ vành đùi và gót trên phôi tương ứng, khoét mặt tiếp nhận cục bộ theo trục xiên. Tách phụ kiện dài khỏi tay và hai bên chân.
- Đặt mặt ghép ở phần lõi chịu lực. Gia cố riêng bàn tay và thanh ngang sau lưng. Tách đế làm ba, mỗi cánh ghép vào giữa bằng hai chốt. Lắp hai chân vào hông trước rồi hạ cả cụm lên bốn chốt đế cùng lúc.
- Lắp trang bị hai bên chân trước vai. Ghép hai giá lưng, cắm phụ kiện ngang số 15 nguyên khối lên cả hai giá rồi đưa cụm lưng vào thân từ phía sau. Bên L tính theo robot, vai có gai.
- Chọn khe hở mỗi bên 0,24 mm, khe hai mặt 0,13 mm và sâu thêm 0,46 mm. Mẫu thử trong assets/fit-024 dùng tiết diện khuỷu khoảng 4,94 × 4,28 mm, chốt dài 5,07 mm. Mặt có vạch hướng lên. Úp chốt xuống, xoay góc vát đúng hướng.
- Nếu có dự án gốc, xem kampfer/full-body/print/src/kit.py cho vị trí cắt và hd.py cho phôi giữ chi tiết, export.py cho bước xuất và studio.py cho cảnh Blender. Các tọa độ này phụ thuộc V2.9. Khi tái tạo mẫu thử, dùng printkit.py coupons trong skill để phản chiếu góc vát cho tư thế úp.

## Kiểm tra Rev 3

Giữ tam giác giáp, nắp, rãnh và viền từ từng phôi. Những ống hở cần được bịt đúng đầu. Nối chi tiết rời vào lõi tại mặt khuất. Kiểm tra riêng hai bên đùi, khuỷu, gối và cổ chân sau khi khoét. So với bản trước ở cùng góc, đặc biệt các mép mảnh và gót chân.

Bản này dùng 29 vật liệu khi dựng từ STL và bảng màu theo mặt. Đối chiếu tên vật liệu trong Kampfer-Full.blend, kiểm tra mắt, viền vòi đẩy, giáp xanh và chi tiết cơ khí. Thêm màu đánh dấu chốt ở cảnh hướng dẫn nếu cần. Khi dựng lại cần giữ bảng .paint.npz cùng phiên bản với STL hoặc tái xuất đồng thời cả hai từ nguồn. Xem [cách dựng và kiểm tra](high-detail.md).

Rev 2 và Rev 3 lưu thứ tự trong parts.json. Từ thư mục skill, thay đường dẫn nếu cần. Chỉ dùng [thứ tự lắp cũ](kampfer-order.json) qua --order cho bộ 23 chi tiết đời đầu.

```sh
python3 scripts/audit.py /path/to/kampfer/full-body/print/Kampfer-Kit --hd --step 0.5
```
