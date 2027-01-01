---
name: split-print-kit
description: Tách mô hình Blender, GLB hoặc STL thành bộ phận để in 3D và ráp lại. Dùng khi cần tư vấn nên chia khối ở đâu, soát một bộ đã tách, tách theo mép giáp cong, sửa lỗi cắt thừa sang bộ phận khác, giữ độ nét và vật liệu gốc trong Blender, xử lý bản in mất chi tiết hoặc sai màu, chọn đường cắt và kiểu ghép (chốt, nam châm, lõi kim loại), tạo chốt định vị và lỗ ghép, thử dung sai, kiểm tra đường lắp hoặc xuất bộ STL kèm sơ đồ ráp. Phù hợp với tượng, robot và mô hình trưng bày lắp cố định.
---

# Tách mô hình để in và lắp

Giữ nguyên nguồn. Làm việc trên bản sao trong thư mục đầu ra riêng. Nếu người dùng chỉ cần nghiên cứu đường cắt, trình bày phương án, trục lắp và rủi ro. Khi được yêu cầu triển khai, thực hiện đến bước xuất và kiểm tra file.

## Xác định bài toán

- Hỏi hoặc suy ra **mục đích** trước: in rồi lắp, chuyển động, ảnh tách rời hay đổi mô-đun. Mỗi mục đích chia khối khác nhau, xem [bảng chọn chỗ tách](references/cut-map.md). Quy trình bên dưới dành cho in rồi lắp.
- Quan sát trước khi đề xuất: liệt kê các cụm, khớp, khe, chỗ đổi màu, phần nhô xa, phần mỏng và phần chịu lực. Ghi riêng điều thấy được và điều suy đoán.
- Tìm bản mới nhất đúng với yêu cầu, kiểm tra biến đổi thế giới, tỉ lệ, trục đứng và tư thế chuẩn. Dùng hình mẫu để chọn đường ráp. Nếu chỉ có ảnh, phân biệt rõ phần ước lượng và hình học đã đo.
- Xác định chiều cao có gồm đế và phụ kiện hay không, loại máy, vật liệu, khổ in và kiểu khớp. Khi còn thiếu, có thể làm bản thử có thông số chỉnh được và nêu giả định. Chốt vát ở đây dành cho lắp định hướng rồi dán. Khớp chuyển động cần thiết kế riêng.
- Quy đổi sang mm trước khi tạo dung sai. Chọn kích thước chốt theo tiết diện, tải, số thành in và hướng lớp. Đổi kích thước tượng thì tính lại lỗ và kiểm tra thành quanh lỗ.

## Giữ bề mặt và vật liệu gốc

Khi có nguồn Blender hoặc GLB nhiều màu, đọc [quy trình giữ chi tiết](references/high-detail.md) **trước khi hợp khối**. Giữ tên vật liệu theo từng tam giác, dùng boolean trên lưới gốc và chỉ sửa vùng có lỗi. Tránh làm mịn hoặc voxel hóa cả mẫu. Với nguồn STL đơn sắc, cần thêm nguồn vật liệu hoặc bảng màu để dựng lại màu có căn cứ.

Khi cần bản Blender có màu, dùng `detail.Surfaces` xuyên suốt quá trình tạo phôi, khoét và xuất. Dựng lại từ chính STL đã xác minh và bảng vật liệu khớp với từng file. Lệnh CLI `split` và `mate` nhận STL thuần chỉ dành cho nhánh hình học.

## Chọn cách tách

- **Hai phôi đã phân theo bộ phận, có giáp chồng mép** — ưu tiên `printkit.py mate`. Xác định phôi cần giữ biên dạng, rồi khoét phôi còn lại theo hướng lắp. Chọn phía giữ độc lập với phía mang chốt.
- **Một khối liền** — xác định ranh giới trước. Dùng `split` khi mặt phẳng thực sự nằm trên đường ráp. Nếu mặt phẳng lấy sang một phần của bộ phận bên cạnh, quay lại tách phôi theo biên dạng. Không tự chuyển sang cắt phẳng khi khoét cong thất bại.
- **Một bộ phận nối nhiều khớp** — giữ cùng hệ tọa độ, truyền kết quả khớp trước sang khớp sau, xuất mỗi bộ phận một lần khi hoàn tất. Với hai giá đỡ, giữ phụ kiện ngang nguyên vẹn khi khổ in cho phép.
- Đọc [hướng dẫn chạy](references/workflow.md) trước khi chọn kích thước vùng khoét, tạo khớp hoặc kiểm định.

## Thiết kế đường tách

1. Mỗi nhát cắt cần ít nhất một lý do và phải giấu được, lắp được, đủ bền. Dùng [bảng kiểm và gợi ý theo loại mẫu](references/cut-map.md). Tách cụm lớn trước, rồi đến khớp, cuối cùng mới đến màu và vật liệu. Xem toàn thân và mặt khuất. Nhóm theo đường ráp tự nhiên, khả năng đỡ khi in, sơn và đóng gói. Ưu tiên khe giáp, cổ, eo, khớp, đế và điểm gắn phụ kiện. Giữ mặt, họa tiết liên tục và bề mặt cong dễ thấy nguyên vẹn khi có thể.
2. Xác định cho từng mối ghép hai chi tiết, tâm, pháp tuyến hướng từ chốt sang lỗ, tiết diện chốt, chiều sâu, khoảng hở và thứ tự đưa vào. Vẽ thử hướng rút từng cụm. Nhiều chốt cùng lắp một lúc cần trục song song cùng chiều chuyển động. Chọn kiểu ghép và số khởi đầu theo [bảng mối ghép](references/joints.md), tăng cường chỗ gánh tải bằng lõi kim loại khi cần.
3. Ưu tiên giữ trọn bộ phận gốc. Tạo từng phôi độc lập **trước** khi hợp nhất giáp vào lõi. Đối với các cụm gối, cổ chân, khuỷu và phụ kiện vắt qua hai giá, đặt đường ráp theo vành giáp. Dùng biên dạng cong, bậc hoặc phần khoét theo hướng rút chốt nếu cần. Chỉ làm phẳng chân chốt hoặc đường nối phẳng thực sự phù hợp. Nếu mô hình chỉ có một khối, xác định lại ranh giới chi tiết trên bề mặt trước khi cắt. Kiểm tra lại các mảnh nhỏ trước khi bỏ. Nối giáp rời vào lõi bằng gân kín ở phía khuất. Ưu tiên boolean trên lưới sạch. Nếu phải hợp nhất bằng voxel, chọn bước theo nét nhỏ nhất rồi so ảnh trước và sau.
4. Gia cố chỗ nhận chốt và chân chốt, kiểm tra cả đáy lỗ. Tránh đặt lỗ xuyên giáp mỏng. Dùng góc vát bất đối xứng để định hướng, vát đầu dẫn và chừa đáy. Với đế rộng hoặc tải lệch có thể dùng hai chốt cách nhau. Bảo đảm không tạo khoang giữ resin khi làm rỗng.
5. Với mô hình nhiều cụm, viết kế hoạch riêng theo hình học của mẫu. Tham khảo [trường hợp Kämpfer](references/kampfer.md) khi cần xử lý giáp mỏng, hai chân chung đế và phụ kiện cản đường lắp. Tham khảo [trường hợp XenoBuster](references/xenobuster.md) khi nguồn là lưới hiển thị có nhiều vỏ hở, vỏ chồng nhau hoặc mảnh rời.

## Xác minh và bàn giao

- So sánh từng phần khi tách rời với phôi đúng của nó ở cả hai phía, cùng góc nhìn. Ngoài chốt, ổ ghép và gân đã khai báo, kiểm tra hiệu thể tích phần xuất trừ phôi riêng. Không để vành đùi, gót, vòng khuỷu hoặc dây đai đi theo bộ phận lân cận. Khi phát hiện lỗi ở một bên, rà khớp đối xứng và các vị trí có cấu tạo tương tự. Khi sửa bản cũ, xuất ảnh trước và sau ở cùng góc nhìn, nêu rõ các chi tiết cần in lại.
- Đọc lại từng STL ở độ chính xác thực của file. Kiểm tra một khối kín cho từng chi tiết liền, pháp tuyến, tam giác suy biến, kích thước, mặt tiếp xúc và thành quanh lỗ. Chạy `audit.py --hd` để phát hiện tam giác tự giao sau khi làm tròn STL. Lưu biến đổi để ráp lại từ tọa độ cục bộ. Chạy `measure.py --bed X Y Z` để tìm khối vượt khổ in, thành mỏng và trọng tâm. Trọng tâm phải nằm trong chân đế, nếu không thì mở rộng đế hoặc thêm lõi kim loại.
- Kiểm tra chồng lấn ở tư thế cuối và dọc **đường đưa từng cụm đã ráp** vào đúng thứ tự. Nếu vướng, thử đổi thứ tự, hướng cắm, vị trí hoặc đường cắt. Kiểm tra lại sau mọi chỉnh sửa. Nêu rõ khoảng lấy mẫu và giới hạn kiểm tra.
- Tạo mẫu thử theo tiết diện đại diện. Nếu cả chốt và lỗ thử đều hướng lên khi in, phản chiếu tiết diện một phía theo trục lật rồi mô phỏng úp chốt 180° sau khi đọc lại STL. Cặp mẫu có sẵn trong assets/fit-024 dùng ba khe hở mỗi bên 0,16 / 0,24 / 0,32 mm theo số vạch 1 / 2 / 3.
- Khi giao bộ hoàn chỉnh, đánh mã `SoThuTu_Cum_Ben` thống nhất trên STL, ảnh tách và hướng dẫn, số theo thứ tự lắp. Ghi rõ quy ước trái/phải (tính theo nhân vật, không theo người xem), kích thước, hướng cắm, thứ tự ráp khô, loại khớp và các chi tiết dễ gãy. Nếu làm Blender, lưu cảnh đã lắp, tách rời và cận cảnh chốt, mở lại kiểm tra. So ảnh nguồn và bản in cùng góc, ánh sáng, tỉ lệ và chế độ màu. Ghi rõ khác biệt giữa chi tiết hình học và hiệu ứng vật liệu. Kiểm tra ZIP sau khi đóng gói.
- Phân biệt kết quả số với thử in và thử tải thực tế. Nêu những thay đổi so với mẫu gốc, thông số còn giả định và bước thử khớp trước khi in hàng loạt.
