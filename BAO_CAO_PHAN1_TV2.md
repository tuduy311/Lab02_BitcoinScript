# Task 1 · Khóa và chi tiêu một UTXO bằng P2PKH

## Mục tiêu và luồng giao dịch

Trong Lab 02, nhóm dùng Bitcoin Script để đặt và kiểm tra điều kiện chi tiêu trên Bitcoin Testnet4. Với P2PKH (Pay-to-Public-Key-Hash), người gửi khóa một output bằng hash của public key người nhận. Để dùng số tiền này, người nhận tạo một giao dịch mới và chứng minh mình có khóa bí mật tương ứng.

**Hình 1. Luồng P2PKH của nhóm**

Ví sinh cặp khóa → công bố địa chỉ P2PKH → giao dịch nạp tạo UTXO → ví chọn UTXO theo TXID và chỉ số output → dựng output thanh toán và tiền thừa → ký và kiểm tra script → gửi giao dịch lên Testnet4 → đối chiếu TXID trên explorer.

Ở bước nạp, địa chỉ giúp bên gửi dựng script khóa. Khi chi tiêu, ví dùng cặp TXID và chỉ số output (`vout`, đếm từ 0) để tìm lại đúng số tiền và script khóa của giao dịch trước. Mỗi input tiêu toàn bộ giá trị của UTXO mà nó tham chiếu. Vì vậy, nếu tổng đầu vào lớn hơn khoản thanh toán và phí, ví phải tạo thêm output trả tiền thừa. Phí bằng tổng đầu vào trừ tổng đầu ra.

## Bitcoin Script kiểm tra quyền chi tiêu như thế nào?

Trong giao dịch chi tiêu, `scriptSig` đẩy chữ ký và public key lên stack. Script khóa của output trước tiếp tục xử lý như sau.

| Bước | Tác dụng đối với giao dịch |
|---|---|
| `OP_DUP` | Sao chép public key trên đỉnh stack để giữ lại một bản cho bước kiểm chữ ký. |
| `OP_HASH160` | Băm bản sao bằng SHA-256 rồi RIPEMD-160. Script đẩy tiếp hash 20 byte đã ghi khi nạp tiền. |
| `OP_EQUALVERIFY` | So sánh hai hash. Nếu public key đưa vào không khớp điều kiện khóa, script dừng với lỗi. |
| `OP_CHECKSIG` | Dùng public key còn lại để kiểm chữ ký ECDSA. Với `SIGHASH_ALL` trong bài, chữ ký ràng buộc tất cả các output, gồm địa chỉ nhận, số tiền và tiền thừa. Thay đổi một output sau khi ký làm chữ ký mất hiệu lực. |

Ba thành phần chính của Task 1 là ví tạo khóa và địa chỉ, bộ dựng giao dịch tính phí và tiền thừa, và bộ ký đối chiếu giao dịch nạp rồi xác minh script. Trước khi broadcast, chương trình còn tra cứu UTXO trên explorer cùng mạng. Hai bước kiểm tra giải quyết hai câu hỏi riêng biệt: chữ ký có thỏa điều kiện khóa hay không, và output có còn khả dụng để chi tiêu hay không.

## Kết quả trên Testnet4

| Đại lượng | Kết quả đối chiếu |
|---|---|
| Output nạp được chi tiêu | `2124f743e5097f1e9bb9a9dce215df3de811de45f088e43e6401165707d687a7`, vout 1 |
| Đầu vào | 74.000 sat, script P2PKH |
| Thanh toán | 72.000 sat đến `n3DJeRm6QLEMnV4vD9jbXTwcY7oKBBfVye` |
| Tiền thừa | 1.546 sat |
| Phí | 454 sat cho 226 vB, xấp xỉ 2,01 sat/vB |
| Giao dịch chi tiêu | `8b8671a45057d385acf8acdb96c8e8ce5e6d4ac965948169787e4fba4c029a94`, đã xác nhận ở block 165102 |

Phép đối chiếu là **74.000 = 72.000 + 1.546 + 454** (sat). Ảnh explorer trong repo ghi một xác nhận, trong khi bản ghi API của nhóm từng ghi chưa xác nhận. Lần đối chiếu ngày 06/12/2026 với Blockstream cho thấy giao dịch đã vào block 165102. Nhóm có thể tái kiểm tra bằng TXID: đọc hai giao dịch đã tuần tự hóa, tính lại TXID, lấy output số 1 của giao dịch nạp và chạy `VerifyScript` với input chi tiêu. Kết quả đối chiếu cục bộ là thành công. [Giao dịch nạp](https://blockstream.info/testnet4/tx/2124f743e5097f1e9bb9a9dce215df3de811de45f088e43e6401165707d687a7) · [Giao dịch chi tiêu](https://blockstream.info/testnet4/tx/8b8671a45057d385acf8acdb96c8e8ce5e6d4ac965948169787e4fba4c029a94) · [Ảnh explorer của nhóm](evidence/TASK1_SPEND.png)

## Ứng dụng, giới hạn và bài học

P2PKH phù hợp với thanh toán do một người kiểm soát. Người nhận chỉ cần chia sẻ địa chỉ, còn khóa bí mật ở lại máy ký. Đánh đổi là người có khóa có thể tự chi tiêu và việc mất khóa có thể khiến tiền bị khóa vĩnh viễn. Trong Task 2, P2SH cho phép nhóm khóa tiền theo hash của một redeem script và yêu cầu hai chữ ký. Thiết kế này phù hợp với tài khoản đồng quản lý nhưng cả hai người giữ khóa phải sẵn sàng. [Phần phân tích multisig của TV3](BAO_CAO_PHAN2_TV3.md)

Bitcoin Script cho phép các node kiểm tra lại cùng điều kiện chi tiêu bằng chuỗi thao tác trên stack. Script kiểm tra chữ ký không cung cấp thông tin về số xác nhận hay trạng thái đã chi tiêu. Trong thực nghiệm, nhóm phải kết hợp kiểm thử script, kiểm tra số học theo satoshi và đối chiếu dữ liệu mạng. Ca thử dùng đúng public key nhưng ký bằng khóa khác đặc biệt hữu ích: hash của public key vẫn khớp ở bước so sánh, còn chữ ký bị từ chối ở bước cuối.

Nguồn kỹ thuật và yêu cầu của bài gồm đề Lab 02 mục 4, 6, 7 của giảng viên, tài liệu giao dịch Bitcoin và thư viện dùng để dựng, ký và xác minh. [Bitcoin Developer Guide về giao dịch](https://developer.bitcoin.org/devguide/transactions.html) · [python-bitcoinlib 0.12.2](https://pypi.org/project/python-bitcoinlib/0.12.2/)
