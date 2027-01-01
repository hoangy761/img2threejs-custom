# Chọn chỗ tách

Đọc khi mô hình chưa có đường ráp rõ, khi cần tư vấn cách chia hoặc khi soát một bộ đã tách sẵn. Ưu tiên cắt ở chỗ vật thật sẽ được tháo ra: khớp, bu lông, mép giáp, nắp, đường may. Vật không có khớp thì cắt ở chỗ giấu được đường nối.

## Mục đích quyết định số khối

| Mục đích | Ưu tiên | Cần có | Không cần |
|---|---|---|---|
| In rồi lắp | ít support, dễ sơn, vừa khổ in | khối kín, chốt, khe hở, đường lắp thẳng | tâm xoay |
| Chuyển động | mỗi đoạn cứng là một khối | tâm và trục khớp, quan hệ cha con, giới hạn góc | chốt, khối kín |
| Ảnh tách rời | thấy thứ tự lắp | hướng dời, nhóm theo cụm | khe hở, độ bền |
| Đổi mô-đun | thay phần này bằng phần khác | mặt ghép và gốc tọa độ giống nhau | chia nhỏ theo màu |

Bộ kỹ năng này làm trọn mục đầu. Với các mục còn lại, chỉ dùng phần chọn ranh giới. Khi làm trong img2threejs, đọc `grimoire/readiness/part_separation.md` của kho đó. Một lưới tách để in thường nhiều mảnh hơn một bộ xương chuyển động cần. Không dùng chung bảng chia nếu chưa soát lại.

## Kiểm tra từng nhát cắt

Mỗi nhát cắt cần **ít nhất một lý do**:

- Vật thật có khớp hoặc mối tháo ở đó.
- Hai bên khác màu, khác vật liệu, hoặc có phần trong suốt.
- Khối vượt khổ in, hoặc tách ra thì bớt nhiều support.
- Để nguyên thì không sơn hay làm sạch được bên trong.

Và phải đạt **cả ba điều kiện**:

1. **Giấu được.** Đường nối nằm trong khe giáp, dưới gờ, sau tấm che hoặc trùng chỗ đổi màu.
2. **Lắp được.** Có một hướng tịnh tiến thẳng không vướng, tính cả những phần đã lắp trước.
3. **Đủ bền.** Hai bên còn đủ thịt cho chốt, lỗ và thành quanh lỗ.

Thiếu lý do thì gộp lại. Thiếu một điều kiện thì dời đường cắt trước khi nghĩ tới thêm chốt.

**Nên để liền:** ốc, đinh tán, gân nổi và dây nhỏ cùng màu với thân, chi tiết dưới khoảng 3 mm không có thịt để giữ. **Tránh cắt:** ngang mặt phẳng lớn dễ thấy, ngang thân ống, giữa một đoạn chi, qua mặt hoặc họa tiết liên tục.

Tách theo màu chỉ đáng khi phần đó tự đứng được thành một khối. Dải màu mỏng trên giáp nên sơn.

## Gợi ý theo loại mẫu

Dùng để dò ứng viên, sau đó vẫn phải qua bảng kiểm trên.

| Loại | Chỗ thường cắt | Chú ý |
|---|---|---|
| Robot, mecha | cổ, eo, vai, khuỷu, cổ tay, hông, gối, cổ chân, vành giáp, giá lưng | tấm giáp chồng mép cần khoét theo biên dạng, không cắt phẳng |
| Nhân vật, sinh vật | dưới tóc, cổ áo, thắt lưng, mép tay áo, cổ giày, chân cánh, gốc đuôi | da trần không có mép che: chọn nếp gập hoặc giữ liền |
| Xe | thân vỏ, khung gầm, bánh, kính, nội thất, đèn | cắt theo khe cửa và nắp có thật, kính để rời |
| Vũ khí, đạo cụ | nòng, thân, báng, băng đạn, ống ngắm; lưỡi, chắn tay, cán | phần dài và mảnh cần lõi kim loại |
| Nhà, sa bàn | theo tầng, mái, tường, bệ đất, cây, người | mái nhấc được để sơn bên trong, góc tường giấu mối nối |

## Trình bày khi chỉ tư vấn

1. Giả định: mục đích, chiều cao, máy, vật liệu. Phân biệt điều thấy được trong ảnh hoặc đo được trên file với điều suy đoán.
2. Lỗi của bản hiện tại, nếu có.
3. Bảng khối: mã, phần gồm những gì, cắt ở đâu, lý do, kiểu ghép, hướng lắp.
4. Một mối ghép mẫu có đủ kích thước.
5. Thứ tự lắp.
6. Thông tin còn thiếu và điều nó sẽ làm thay đổi.
