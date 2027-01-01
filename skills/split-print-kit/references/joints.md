# Chọn kiểu ghép và kích thước khởi đầu

Các số dưới đây là điểm khởi đầu theo kinh nghiệm chung, **chưa được thử in trong kho này**. In mẫu `printkit.py coupons` rồi lấy số từ mẫu. Đặt khe hở sau khi mô hình đã ở kích thước cuối. Phóng to hoặc thu nhỏ STL đã có chốt sẽ làm sai khe hở.

| Thông số | Resin | Nhựa sợi (FDM) |
|---|---|---|
| Khe hở mỗi bên thành chốt | 0,10–0,20 mm | 0,20–0,30 mm |
| Thành quanh lỗ | từ 0,8 mm | từ 2 vòng thành, thường 0,8–1,2 mm |
| Thêm ở đáy lỗ | 0,3–0,5 mm | 0,4–0,6 mm |

Chiều dài chốt nhắm khoảng 1,5–2 lần bề rộng khi có đủ thịt. Chốt ngắn hơn, khoảng 1 lần, chỉ hợp để định vị khi mặt tựa rộng và có dán keo. Bộ Kämpfer và XenoBuster dùng loại này, chưa thử tải.

## Kiểu ghép

| Kiểu | Dùng khi | Lưu ý |
|---|---|---|
| Chốt vát góc (mặc định của `printkit`) | lắp cố định, cần đúng một chiều | trục chốt trùng hướng lắp |
| Hai chốt lệch nhau | đế rộng, thanh dài, tải lệch | hai trục song song |
| Chốt tròn | cố ý cho xoay | không dùng để định hướng |
| Vai tựa, không chốt | vòm kính, nắp lọt lòng | khai báo `kind: "seat"` trong joints để kiểm định vẫn có hướng rút |
| Nam châm | nắp tháo, phụ kiện đổi, tay cầm | đánh dấu cực trước khi dán, chừa chỗ keo, đo nam châm thật rồi mới khoét |
| Lõi thép hoặc đồng | cổ chân gánh cả thân, đuôi, cánh, nòng súng | lỗ thông hai khối, thẳng hàng, tránh phần giáp mỏng |

`printkit` chỉ tự tạo chốt vát. Nam châm và lõi kim loại phải dựng thêm lỗ trụ bằng boolean rồi chạy lại toàn bộ kiểm định.

Lỗ làm yếu khối. Tiết diện quá nhỏ thì giữ chi tiết liền khối hoặc dời đường cắt vào phần dày hơn. Khối resin làm rỗng cần ít nhất hai lỗ thoát: một ở điểm thấp nhất, một ở phía đối diện. Đặt lỗ ở mặt khuất.
