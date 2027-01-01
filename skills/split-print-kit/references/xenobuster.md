# Ví dụ XenoBuster XB-07

Bản trưng bày 400 mm từ GLB có nhiều nghìn vỏ rời: 22 khối, 25 mối ghép, 21 thao tác lắp. `audit.py --hd --step 0.5` đạt. **Chưa in thử.** Nếu có dự án gốc, xem xenobuster/print/src: `stock.py` tạo phôi, `kit.py` cắt và lắp, `export.py` xuất. Các tâm chốt và nhóm chỉ đúng với mẫu này. Cách làm bên dưới dùng lại được khi nguồn là mô hình dựng để hiển thị, không phải để in.

## Biến lưới hiển thị thành phôi kín

1. Phân nhóm theo tên cụm. Bỏ decal, chúng là màu chứ không phải khối.
2. Lỗ hở phẳng thì bịt bằng mặt phẳng. Vỏ hở không phẳng thì tạo dày: mỗi tam giác thành một nêm lồi, rồi hợp lại. Cách này chậm hơn dịch mặt nhưng không sinh mặt tự cắt.
3. Lấp lõi: dựng lưới ô, coi mọi khe hẹp là kín, lấy phần bên ngoài không chạm tới và lùi vào dưới bề mặt. Lõi nối các vỏ mà không đụng chi tiết ngoài.
4. Nối mảnh rời vào khối gần nhất bằng thanh nhỏ ở mặt khuất. Mảnh ở xa thì in ra danh sách rồi xem từng mảnh, không bỏ lặng lẽ.
5. Lấp các **bong bóng kín bên trong trước khi cắt** và lần nữa trước khi xuất. Bỏ sót thì phần bên cạnh có thể lọt vào khoang, hoặc khoang giữ resin.

## Cắt nhiều mối ghép

- Tìm tâm chốt bằng cách thử nhiều điểm, chọn nơi chốt và thành lỗ nằm trọn trong hai phôi. Loại điểm chỉ có một bên đỡ.
- Thử nhiều hướng lắp và so thể tích phải khoét. Hướng ít mất vật liệu nhất thường cũng là hướng của mối ghép thật.
- Khoét theo **toàn bộ hình chiếu** của phần trượt ra. Khoét quanh chốt là chưa đủ khi giáp ở xa vẫn vướng.
- Mặt tựa tạo bằng lưới ô cần bán kính cắt lớn hơn vòng tựa ít nhất một ô. Nếu không, mép hai bên chồng nhau một lớp mỏng.
- Kiểm tra va chạm với cả cụm đã lắp. Ở mẫu này phải lắp tay trước đùi, đổi thứ tự thì vướng.

## Xuất và xem lại

- Số thực 32 bit làm vài đỉnh trùng nhau và sinh tam giác suy biến. Tách các đỉnh đó vài micromet, nới chỗ tự cắt, rồi đọc lại STL để kiểm tra. Ghi mức dịch lớn nhất của từng khối.
- STL không có UV và màu đỉnh. Ảnh xem trước dùng màu trung bình của vật liệu, nếu không nhiều phần sẽ thành đen.
- Dựng các ảnh Blender lần lượt. Dựng song song trên GPU từng làm hết bộ nhớ.
- Chạy `measure.py` để tìm thành mỏng, khối vượt khổ in và trọng tâm.
