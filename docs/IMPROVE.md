# Hướng dẫn cải tiến img2threejs

Trạng thái: **đã triển khai mục 1–22, chưa commit**. Mục 23 (đo token thật) chưa làm: cần một ảnh thật và dev
duyệt model. Cách dùng: [`grimoire/review/dev_review.md`](../grimoire/review/dev_review.md). Phần 5 bên dưới là
cách làm tạm trước khi có code, không cần dùng nữa.

Khác với đề xuất ban đầu: tra bài học (mục 21) là lời nhắc `next.py` in ra trước khi viết spec và đầu mỗi pass,
chỉ khi kho đã có bài học; không phải bước bắt buộc trong checklist.

Phạm vi: nhánh procedural (`procedural-generic`), từ ảnh đến Three.js rồi `.blend`.

Các số token là ước lượng theo kích thước file (khoảng 4 byte/token), chưa đo từ một run hoàn chỉnh.

## 1. Workflow đã chốt

```text
Ảnh + hướng dẫn → phân tích → ĐỦ DỮ LIỆU? ──chưa──→ hỏi người dùng → phân tích lại
    → tra bài học → spec → build theo pass → gate + AI tự sửa (tối đa 2 lần cho cả run)
    → xuất GLB → .blend → DEV REVIEW ──duyệt──→ ghi bài học → bàn giao
                              │
                              └─ góp ý → ghi vào spec → sửa → xuất lại .blend → DEV REVIEW
```

| Bước | Ai làm | Cách làm |
|---|---|---|
| Phân tích ảnh | AI (cần vision) | Như hiện tại |
| Kiểm tra đủ dữ liệu | Script + AI | Thiếu thì hỏi người dùng trước khi viết spec (phần 2) |
| Viết spec | AI | Tra bài học trước khi viết (phần 3) |
| Build, chạy gate | Script | 3 pass cho vật đơn giản, tối đa 8 cho vật phức tạp |
| Tự review và sửa | AI (cần vision) | Mỗi pass một lượt review; tối đa 2 lần sửa cho cả run |
| Xuất GLB và `.blend` | Script | Tự động, không cần AI nhìn |
| Review và duyệt | **Dev** | Xem trực tiếp trong Blender |
| Sửa theo góp ý | AI | Chỉ sửa bộ phận được nêu |

### Quy tắc

1. **Spec là nguồn chính, Three.js được sinh từ spec.** Pass mới sinh lại file TypeScript và ghi đè
   phần sửa tay. Vì vậy mọi góp ý phải ghi vào spec. Phần spec không diễn tả được thì để trong module
   riêng, không bị sinh lại.
2. **Không sửa thẳng trong `.blend` khi chưa duyệt.** Lần xuất sau tạo file mới từ nguồn nên không mang
   theo phần chỉnh tay.
3. **Mỗi lần xuất là một phiên bản mới** (`model-v1.blend`, `model-v2.blend`), không ghi đè.
4. **Chỉ dev được duyệt.** Điểm AI tự chấm không thay cho duyệt.
5. **AI hết lượt sửa mà gate chưa đạt** thì xuất bản nháp của pass hiện tại cho dev, kèm danh sách lỗi
   còn lại. Bản nháp ở pass sớm có thể thiếu chi tiết nhỏ. Không ghi là đã đạt.
6. **`.blend` là mesh tam giác**, không giữ tham số procedural. Vật liệu có thể khác bản trên web.
7. Nếu cần in 3D, phải kiểm tra riêng mesh kín, độ dày và phần giao nhau. Dev duyệt hình dáng không
   có nghĩa là in được.

### Mẫu góp ý của dev

Gộp 3–5 lỗi mỗi lần, mỗi lỗi một dòng:

```text
[bộ phận] | [góc nhìn] | [sai gì] | [mong muốn]
vai trái  | chính diện | to hơn ảnh | giảm khoảng 10%
```

## 2. Khi đầu vào chưa đủ dữ liệu

Kiểm tra **sau khi phân tích ảnh và chạy admission, trước khi viết assessment và spec**. Đây là lúc
hỏi rẻ nhất: một lượt hỏi tốn khoảng 1k token, còn một vòng sửa vì đoán sai tốn khoảng 13–32k
(ước lượng).

### Hiện trạng

- Bước `reference-suitability` đã có ba kết quả `pass`, `conditional`, `reject`, và
  `grimoire/intake/validation_rubric.md` đã có mục "Ask For Better Input". Nhưng không có gì bắt AI hỏi.
- Khi AI ghi `request-input` lúc review, run vẫn `active` chứ không dừng chờ (đã chạy thử).
- Spec có `suitability: "reject"` vẫn qua `--strict-quality` và vẫn sinh được code (đã chạy thử).
- `new_sculpt_spec.py` luôn ghi sẵn `suitability: "conditional"`, dù kết quả đánh giá là gì.
- Khi `unknownsToResolveBeforeImplementation` còn nội dung, gate có chặn sinh code. Nhưng hướng dẫn
  kế tiếp là `refine-spec`, nên AI dễ tự đoán hoặc xóa danh sách thay vì hỏi.
- Luồng một ảnh trong `SKILL.md` không cho xin thêm ảnh.

### Dùng bước có sẵn

Không thêm bước mới. Dùng `reference-suitability`, chuyển xuống sau `reference-admission`:

| Kết quả | Ý nghĩa | Làm gì |
|---|---|---|
| `pass` | Đủ dữ liệu | Viết spec |
| `conditional` | Đủ kèm giả định | Hỏi phần nên hỏi, ghi giả định vào spec |
| `reject` | Thiếu phần bắt buộc | Hỏi và dừng chờ |

### Phân loại phần thiếu

**Bắt buộc hỏi và dừng chờ trả lời:**

| Thiếu | Yêu cầu người dùng cung cấp |
|---|---|
| Không mở được ảnh, ảnh quá nhỏ hoặc quá mờ | Ảnh gốc, độ phân giải cao hơn |
| Có nhiều vật thể, không rõ dựng cái nào | Chỉ rõ vật thể, hoặc ảnh đã cắt |
| Phần quyết định hình dáng bị che hoặc bị cắt | Ảnh thấy trọn vật thể |
| Admission `REJECTED` và không tách được nền | Ảnh nền trơn, hoặc PNG đã tách nền trong suốt |
| Cần in 3D hoặc kích thước chính xác nhưng không có số đo | Ít nhất một kích thước thật, kèm đơn vị |
| Hướng dẫn mâu thuẫn với ảnh | Chọn theo ảnh hay theo hướng dẫn |

**Nên hỏi, nhưng có thể làm tiếp bằng giả định:**

| Thiếu | Yêu cầu | Giả định nếu không có |
|---|---|---|
| Mặt sau, mặt bên | Ảnh sau, trái, phải | Suy từ mặt trước, ghi `inferred` |
| Chi tiết nhỏ, vật liệu | Ảnh cận cảnh | Làm đơn giản, ghi độ tin cậy thấp |
| Mục đích sử dụng | Game, render, in 3D, animation | Prop chạy trên trình duyệt |
| Phong cách | Thực tế, cách điệu, low-poly | Theo ảnh |
| Bộ phận cử động | Khớp nào, xoay thế nào | Model tĩnh |

### Quy tắc hỏi

1. **Gộp thành một lần hỏi, tối đa 5 ý**, xếp phần bắt buộc lên trước.
2. Mỗi ý nêu rõ **thiếu gì, ảnh hưởng gì, cần gửi gì**. Không hỏi chung chung như "gửi thêm ảnh".
3. **Không hỏi điều đã thấy rõ** trong ảnh hoặc đã có trong hướng dẫn.
4. Với phần nên hỏi, luôn cho phép trả lời **"tự suy đoán"**. AI ghi giả định đó vào spec và nhắc lại
   khi bàn giao.
5. Với phần bắt buộc, người dùng có thể gửi thêm, thu hẹp yêu cầu, chấp nhận bản cách điệu, hoặc dừng.
   Nếu ảnh không mở được hoặc chưa rõ vật thể thì không thể làm tiếp bằng giả định.
6. **Hỏi lại tối đa một lần** nếu vẫn thiếu phần bắt buộc. Sau đó dừng và báo lý do.
7. Không coi việc người dùng im lặng là đồng ý với giả định.
8. Ảnh bổ sung phải qua phân tích và admission. Chỉ phân tích ảnh mới, không làm lại từ đầu.
   Ghi ảnh và góc nhìn vào `viewEvidence` của spec; loại ảnh trùng bằng `--against` có sẵn của
   `check_reference_admission.py`.
9. AI **không tự tìm ảnh trên mạng** để bù phần thiếu. Chỉ dùng ảnh người dùng gửi.

### Mẫu câu hỏi

```text
Chưa đủ dữ liệu để dựng [tên vật thể].

Cần có để làm tiếp:
1. [Thiếu gì] - vì [ảnh hưởng gì]. Vui lòng gửi: [ảnh/thông tin cụ thể].

Nên có, hoặc trả lời "tự suy đoán":
2. [Thiếu gì] - nếu không có, tôi sẽ [giả định].

Phần đã đủ: [liệt kê ngắn].
```

Ví dụ:

```text
Chưa đủ dữ liệu để dựng ghế gỗ.

Cần có để làm tiếp:
1. Hai chân sau bị bàn che - không biết hình dáng và cách nối. Vui lòng gửi ảnh thấy cả 4 chân.

Nên có, hoặc trả lời "tự suy đoán":
2. Mặt sau tựa lưng - nếu không có, tôi sẽ làm phẳng và cùng vật liệu mặt trước.

Phần đã đủ: mặt ngồi, chân trước, màu và vân gỗ.
```

## 3. Tự cải thiện từ lỗi đã gặp

Mục tiêu: lỗi dev đã góp ý, hoặc lỗi AI phải sửa nhiều lần, được lưu lại để lần sau tránh trước.

### Hiện trạng

- `append_review.py` có trường `mismatches`, `spec-fixes`, `code-fixes`, nhưng không bắt buộc điền. Một
  run thực tế có 9 lượt review đều để trống cả ba, lỗi chỉ nằm trong `summary` nên không đếm được.
- Trong run đó, phần vai và phần mũ bị sửa lại ở nhiều lượt. Đây là loại lỗi nên thành bài học.
- `search_specs.py` đã có tìm kiếm cục bộ theo từng kho, hỗ trợ tiếng Việt. Có thể dùng lại cho kho bài
  học, không cần viết bộ tìm kiếm mới.

### Hai tầng

```text
Lỗi → ghi BÀI HỌC (tự động, vào file dữ liệu) → lần sau tra trước khi viết spec và trước mỗi pass
                    │
                    └─ lặp lại nhiều → AI soạn ĐỀ XUẤT SỬA SKILL → dev duyệt → sửa skill + test
```

| Tầng | Nội dung | Ai quyết định |
|---|---|---|
| 1. Bài học | Lỗi, nguyên nhân, cách sửa đã hiệu quả | AI tự ghi |
| 2. Sửa skill | Thêm quy tắc vào `grimoire/`, hoặc thêm gate vào `forge/` | **Dev duyệt từng thay đổi** |

AI **không tự sửa** `SKILL.md`, `grimoire/` hay `forge/`, và không bao giờ được đề xuất hạ ngưỡng gate
để model dễ qua hơn. Nếu tự sửa, một nhận định sai sẽ ảnh hưởng mọi run sau.

### Khi nào ghi bài học

| Nguồn | Điều kiện | Trạng thái |
|---|---|---|
| Dev góp ý | Lỗi đã sửa xong và dev duyệt | `confirmed`, dùng ngay |
| AI tự review | Cùng một loại lỗi ở cùng bộ phận, từ 2 lần trong một run | `candidate`, chưa áp dụng |
| `candidate` gặp lại ở run khác, hoặc dev xác nhận | - | Chuyển thành `confirmed` |

Không ghi:

- Yêu cầu riêng của một model, như "ghế này sơn đỏ". Đó là sở thích, không phải lỗi. Không rõ thì hỏi dev.
- Lỗi chưa tìm ra cách sửa hiệu quả. Để trong báo cáo của run đó.
- Tên dự án, ảnh, đường dẫn máy cá nhân.

### Mẫu một bài học

Lưu ở `docs/lessons/lessons.jsonl`, mỗi dòng một bài học. Ví dụ (trình bày nhiều dòng cho dễ đọc):

```json
{
  "id": "attachment-shoulder-001",
  "status": "confirmed",
  "source": "dev",
  "tag": "attachment",
  "objectType": "mech",
  "part": "vai",
  "symptom": "Tấm giáp vai phẳng, nhô ra khỏi mặt cong bên dưới",
  "cause": "Đặt tấm phẳng lên bề mặt cong",
  "fix": "Uốn tấm theo đường cong của bộ phận cha",
  "check": "Nhìn từ sau và góc 3/4, không thấy mép hở",
  "seenCount": 2,
  "runCount": 1
}
```

`tag` chọn từ danh sách cố định để đếm được: `proportion`, `silhouette`, `missing-part`, `attachment`,
`mirror`, `intersection`, `material`, `scale-axis`, `export`, `other`.

### Dùng bài học

1. Tra trước khi viết spec và khi bắt đầu mỗi pass, theo loại vật thể và bộ phận.
2. Lấy **tối đa 5 bài học** mỗi lần, không đọc cả file.
3. Bài học chỉ là gợi ý. **Ảnh tham chiếu và yêu cầu của dev luôn được ưu tiên hơn.**
4. Ghi trong review bài học nào đã áp dụng và lỗi có lặp lại không.

### Khi nào đề xuất sửa skill

Khi bài học `confirmed` đã gặp ở **ít nhất 3 run**, hoặc dev yêu cầu trực tiếp. Đề xuất gồm: lỗi, số lần
gặp, nội dung thay đổi, file bị sửa, và test. Ưu tiên theo thứ tự:

1. Đo được bằng script thì thêm gate. Cách này chắc nhất và gần như không tốn token.
2. Không đo được thì thêm một quy tắc ngắn vào file `grimoire/` đúng chủ đề.
3. Chỉ sửa `SKILL.md` khi quy tắc áp dụng cho mọi vật thể, vì file này được nạp ở mọi run.

Sau khi sửa skill, đổi bài học thành `promoted` để không nhắc trùng.

### Giữ kho bài học sạch

- Trùng thì tăng `seenCount`, không thêm dòng mới.
- Hai bài học mâu thuẫn thì hỏi dev, không tự chọn.
- Đã áp dụng mà lỗi vẫn lặp lại 2 lần thì chuyển `ineffective` và ngừng dùng.
- Dev xem lại, sửa hoặc xóa bài học bất cứ lúc nào.

### Token (ước lượng)

Tra bài học tốn khoảng 0,5–1k mỗi lần, ghi một bài học khoảng 0,3k. Tránh được một vòng sửa tiết kiệm
khoảng 13–32k. Lợi ích chỉ rõ sau nhiều run cùng loại vật thể; run đầu tiên chưa có gì để tra.

## 4. Các mục cần cập nhật

Xếp theo thứ tự triển khai. Các mục sửa `forge/` cần kèm test trong `forge/tests/`, theo `CLAUDE.md`.

### Nhóm A: giảm số pass

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 1 | Chọn số pass theo độ phức tạp: đơn giản 3 (`blockout`, `structural-pass`, `material-pass`), phức tạp tối đa 8 | `forge/stage2_spec/new_sculpt_spec.py` | Spec mới có đúng số pass; spec cũ vẫn chạy đúng |

Đây là mục giảm token nhiều nhất, vì mỗi pass cần ít nhất một lượt review. Validator và bộ điều phối
pass đã nhận spec 3 pass (đã chạy thử `--strict-quality`), nên chỉ cần đổi cách tạo spec.

### Nhóm B: đầu vào và trạng thái run

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 2 | Chuyển `reference-suitability` xuống sau `reference-admission` và lưu kết quả `pass`, `conditional` hoặc `reject` | `SETUP_STEPS` trong `forge/_shared/workflow_state.py` | Chưa có kết quả thì không tới được bước viết assessment |
| 3 | Khi cần hỏi: lưu câu hỏi, dừng chờ, chạy tiếp khi có trả lời. Áp dụng cho cả đầu vào và `request-input` lúc review. Gate chặn vì còn điều chưa rõ cũng hướng sang hỏi, không phải `refine-spec` | `forge/_shared/workflow_state.py`, `forge/state.py`, `forge/next.py`, `forge/stage3_build/generate_threejs_factory.py` | `next.py` in câu hỏi và không đi tiếp; trả lời xong chạy tiếp mà không cần `init` lại |
| 4 | Chặn sinh code khi `suitability` là `reject`; lấy giá trị từ kết quả đánh giá thay vì ghi sẵn `conditional` | `forge/stage2_spec/validate_sculpt_spec.py`, `forge/stage2_spec/new_sculpt_spec.py` | Spec `reject` không qua `--strict-quality` |
| 5 | Cho luồng một ảnh nhận thêm ảnh **do người dùng gửi**; vẫn cấm tự tra cứu | `SKILL.md`, `grimoire/intake/validation_rubric.md` | Hai file ghi giống nhau |
| 6 | Kiểm tra evidence: file phải tồn tại, báo cáo của gate phải đạt. Gồm cả ảnh bị admission `REJECTED` | `forge/state.py`, `forge/_shared/workflow_state.py` | Không ghi được `done` khi sai đường dẫn hoặc báo cáo không đạt; muốn bỏ qua phải `skipped` kèm lý do |
| 7 | Thêm lệnh mở lại run đã dừng, bắt buộc có lý do và giới hạn mới | `forge/state.py`, `forge/_shared/workflow_state.py` | Run chạy tiếp từ pass đang dở; lịch sử review giữ nguyên |

- **Mục 5** đổi một quy định hiện có. Nếu người dùng nói rõ chỉ dùng một ảnh thì không xin thêm ảnh,
  chỉ ghi giả định hoặc dừng ở phần bắt buộc.
- **Mục 6:** trong một bộ 6 ảnh thực tế, 5 ảnh bị `REJECTED` vì không tách được nền, nhưng run dùng bộ
  ảnh đó vẫn ghi `done`. Thử một ảnh bị từ chối, silhouette IoU chỉ đạt 0,147 so với ngưỡng 0,85, một
  phần cũng do khung hình khác nhau. Một run khác có ảnh tách được nền đạt 0,82–0,89.
- **Mục 7:** hiện khi run đã dừng, nâng giới hạn trong state vẫn không chạy tiếp được (đã chạy thử).

### Nhóm C: xuất Blender và dev review

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 8 | Xuất Three.js → GLB → `.blend` qua cơ chế có sẵn `emit_target.py --target`, bằng một plugin xuất. Không thêm đường xuất thứ hai | Plugin mới ngoài `forge/`; `docs/EMISSION_TARGET_SOCKET.md` | `.blend` mở được, đủ số mesh, giữ tên bộ phận, đúng trục và tỷ lệ |
| 9 | Cho phép xuất bản nháp khi AI hết lượt sửa, có nhãn `draft` và danh sách lỗi | `forge/stage3_build/emit_target.py`, `forge/_shared/workflow_state.py` | Dev nhận được bản nháp; bản nháp không được tính là đạt |
| 10 | Thêm bước `dev-review` sau bước xuất | `FINAL_STEPS` trong `forge/_shared/workflow_state.py`, `forge/state.py` | Không hoàn tất được run khi dev chưa duyệt |
| 11 | Vòng dev gọn: góp ý mở lại bước sửa, xuất và duyệt; chỉ sửa bộ phận được nêu, chụp góc liên quan, chạy gate bằng script | `forge/_shared/workflow_state.py`, `SKILL.md`, `grimoire/review/self_correction.md` | Không chấm lại toàn bộ model; bản xuất cũ không được tính cho lần duyệt mới |
| 12 | Ghi góp ý của dev vào spec trước khi sinh lại code | `SKILL.md`, `grimoire/review/self_correction.md` | Sinh lại file TypeScript không làm mất phần đã sửa theo góp ý |
| 13 | Đếm vòng dev riêng với vòng AI, và cho số ghi trong tài liệu bằng số lần sửa thật | `sync_from_spec` trong `forge/_shared/workflow_state.py`, `SKILL.md` | Góp ý của dev không làm run dừng; giới hạn 3 nghĩa là sửa được 3 lần |
| 14 | Ghi workflow mới vào tài liệu | `SKILL.md`, `README.md`, `CHANGELOG.md`, `ROADMAP.md` | Bốn file mô tả giống nhau |

- **Mục 8:** `emit_target.py` chỉ kiểm tra được cấu trúc file GLB. Với `.blend` nó chỉ biết file có tồn
  tại, nên plugin phải tự mở lại file để kiểm tra. Máy không có Blender thì dừng ở GLB và báo rõ.
- **Mục 9:** hiện `emit_target.py` chỉ chạy sau khi có `action-ready`.
- Giữ nguyên quy định trong `SKILL.md`: Blender không thay factory hay gate, chỉ dùng để xuất và để dev
  xem.
- **Mục 13:** hiện run dừng ngay khi ghi yêu cầu sửa thứ 3 của một pass hoặc thứ 6 của cả run, nên chỉ
  sửa được 2 và 5 lần. Một run phức tạp đã phải nâng giới hạn lên 5 và 8.

### Nhóm D: giảm đọc lại

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 15 | Đọc tài liệu review một lần mỗi run; đọc lại khi file đổi hoặc ngữ cảnh bị tóm tắt | Bước `review-contract-read` trong `forge/_shared/workflow_state.py`, `SKILL.md` | Pass mới hoặc lần sửa mới không reset bước này |
| 16 | Không đọc nguyên `createObjectModel.ts` và `object-sculpt-spec.json`; thêm lệnh xem theo `component-id` | `SKILL.md`, script mới trong `forge/` | Sửa một bộ phận mà không nạp cả file |

- **Mục 15:** tài liệu review khoảng 4,4k token và bị yêu cầu đọc lại mỗi vòng. Với run 9 vòng, đọc một
  lần tiết kiệm khoảng 35k.
- **Mục 16:** một model phức tạp có file TypeScript 328 KB (~82k token) và spec 361 KB (~90k token). Một
  lần đọc nguyên cả hai tốn hơn 170k.

### Nhóm E: gate hình học

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 17 | Đưa `turntable_gate.py`, `self_intersection.py`, `attachment_anchor.py` vào checklist | `PASS_STEPS` trong `forge/_shared/workflow_state.py` | Không qua pass khi chưa chạy đủ; thiếu dữ liệu thì ghi "chưa đo", không ghi là đạt |

`SKILL.md` đã yêu cầu chạy ba gate này, nhưng checklist không có nên dễ bị bỏ qua.

### Nhóm F: tự cải thiện

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 18 | Bắt buộc ghi lỗi có cấu trúc (`tag`, bộ phận, cách sửa) khi chọn `refine-spec` hoặc `refine-code` | `forge/stage4_review/append_review.py` | Lượt sửa thiếu mô tả lỗi bị từ chối; spec cũ vẫn đọc được |
| 19 | Thêm script ghi, gộp trùng và đổi trạng thái bài học | Script mới trong `forge/`, dữ liệu ở `docs/lessons/lessons.jsonl` | Lỗi lặp 2 lần tạo `candidate`; góp ý được dev duyệt tạo `confirmed` |
| 20 | Đăng ký kho `lessons` cho tìm kiếm cục bộ | `forge/_shared/spec_search_profiles.json` | `search_specs.py --collection lessons` trả về bài học đúng loại vật thể |
| 21 | Tra bài học trước khi viết spec và đầu mỗi pass | `forge/_shared/workflow_state.py`, `SKILL.md` | `next.py` nhắc tra; chỉ nạp tối đa 5 bài học |
| 22 | Tạo báo cáo đề xuất sửa skill khi đủ điều kiện | Script của mục 19 | Có báo cáo cho dev; không file nào của skill bị sửa tự động |

### Nhóm G: đo lại

| # | Cập nhật | Nơi sửa | Xong khi |
|---|---|---|---|
| 23 | Ghi token thật theo từng bước | `docs/TOKEN_COST.md` | Có số đo của ít nhất một run hoàn chỉnh |

**Để sau, chưa làm:** tách `SKILL.md` (~9k token) thành router ngắn và file riêng. Chỉ tiết kiệm khoảng
6–7k mỗi lần nạp, trong khi nhiều test phụ thuộc file này. Quyết định sau khi có số đo của mục 23.

## 5. Áp dụng ngay, chưa cần sửa code

- **Khởi tạo với giới hạn mặc định.** Không đặt `--max-total` thấp: run dừng rồi thì chưa có lệnh mở lại
  (mục 7).

  ```bash
  python3 "$SKILL/forge/state.py" init --state .img2threejs/state.json \
    --reference "$REFERENCE_IMAGE" --profile procedural-generic \
    --spec object-sculpt-spec.json
  ```

- **Dán yêu cầu này khi bắt đầu:**

  ```text
  Làm theo docs/IMPROVE.md của img2threejs:
  1. Sau khi phân tích ảnh và chạy admission, nếu thiếu dữ liệu thì dừng và hỏi tôi theo phần 2,
     trước khi viết spec. Tôi có thể gửi thêm ảnh.
  2. Nếu vật thể đơn giản, chỉ giữ 3 pass trong buildPasses của spec: blockout, structural-pass,
     material-pass. Làm trước khi build, rồi chạy orchestrate_passes.py sync.
  3. Tự sửa tối đa 2 lần cho cả run. Vẫn chưa đạt thì dừng và báo tôi các lỗi còn lại, không ghi
     thêm yêu cầu sửa.
  4. Ghi góp ý của tôi vào spec trước khi sinh lại code.
  5. Không đọc nguyên createObjectModel.ts và object-sculpt-spec.json. Chỉ đọc lại tài liệu review
     khi cần.
  6. Trước khi báo xong, chạy turntable_gate.py, self_intersection.py và attachment_anchor.py.
  ```

- **Dán yêu cầu này sau khi duyệt một model:**

  ```text
  Theo phần 3 của docs/IMPROVE.md, ghi các lỗi tôi đã góp ý vào docs/lessons/lessons.jsonl.
  Cho tôi xem trước khi lưu. Không sửa file nào khác của skill.
  ```

  Khi bắt đầu model mới, yêu cầu AI tìm trong file đó các bài học cùng loại vật thể, tối đa 5 mục.

- **Dùng ảnh tách được nền:** nền trơn, hoặc PNG nền trong suốt. Đọc kết quả admission trước khi đánh dấu
  `done`.
- **Xuất `.blend` và dev review đang nằm ngoài checklist**, phải yêu cầu AI làm riêng. Nếu run dừng cứng,
  AI phải báo lý do và chờ dev, không tự sửa state để đi tiếp.

## 6. Token dự kiến

Chỉ gồm phần review, sửa và xuất. Không gồm phân tích ảnh và viết spec.

| Phần | 8 pass | 3 pass |
|---|---|---|
| AI review (mỗi pass một lượt, thêm 2 lượt sau khi sửa) | ~80–120k (10 lượt) | ~40–60k (5 lượt) |
| AI tự sửa 2 lần | ~10–40k | ~10–40k |
| Sửa theo góp ý của dev, 4 vòng | ~20–50k | ~20–50k |
| Xuất `.blend`, 5 lần | ~5–10k | ~5–10k |
| **Tổng** | **~115–220k** | **~75–160k** |

Để so sánh, một run phức tạp theo cách cũ có 9 lượt review mà mới tới pass thứ 3 trong 8 pass, ước lượng
đã tốn ~120–290k cho phần này.

Bảng chưa tính phần tiết kiệm của mục 15 và 16. Mục 23 dùng để kiểm chứng các con số này.

## 7. Thứ tự triển khai

1. Nhóm A (mục 1): giảm số pass.
2. Nhóm B (mục 2–7): hỏi khi thiếu dữ liệu, chặn đầu vào không dùng được, mở lại run.
3. Nhóm C (mục 8–14): xuất Blender và dev review.
4. Nhóm D (mục 15–16): giảm đọc lại.
5. Nhóm E (mục 17): gate hình học.
6. Nhóm F (mục 18–22): tự cải thiện. Làm sau dev review vì cần góp ý của dev làm dữ liệu.
7. Nhóm G (mục 23): đo một run thật, rồi quyết định có tách `SKILL.md` hay không.
