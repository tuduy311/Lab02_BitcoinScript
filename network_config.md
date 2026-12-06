# Quyết định cấu hình mạng

## Lựa chọn hiện tại

Nhóm đã xác nhận với giảng viên chọn **Testnet4**. Cấu hình code và explorer
dùng mạng này:

- Bitcoin Core hỗ trợ Testnet4 từ phiên bản 28.0 với tùy chọn `-testnet4`.
- Helper tra cứu UTXO hiện dùng API Mempool Testnet4:
  `https://mempool.space/testnet4/api`.
- Cùng API hỗ trợ broadcast tại `POST /tx`.
- Địa chỉ P2PKH dùng tiền tố testnet; bản thân tiền tố không phân biệt
  Testnet3 với Testnet4.
- Faucet phù hợp với địa chỉ P2PKH hiện chưa được nhóm chốt; chưa nạp coin
  hoặc broadcast giao dịch.

## Tương thích và an toàn

Không xem `python-bitcoinlib.SelectParams("testnet")` là cấu hình node
Testnet4. Lựa chọn này chỉ đặt tham số testnet của thư viện; cần node/dịch vụ
hỗ trợ Testnet4 để xác thực và broadcast. Địa chỉ có tiền tố testnet giống
nhau không chứng minh UTXO thuộc đúng chain.

Trước khi gửi giao dịch lên mạng:

1. Chọn faucet xác nhận rõ ràng hỗ trợ Testnet4 và loại địa chỉ của ví.
2. Đảm bảo ví/tạo địa chỉ, tra cứu UTXO và broadcast đều dùng Testnet4.
3. Kiểm tra giao dịch cục bộ và rà soát đầu ra; chỉ dùng test coin không có
   giá trị thực.

## Tài liệu tham khảo

- [Ghi chú phát hành Bitcoin Core 28.0](https://bitcoincore.org/en/releases/28.0/)
- [BIP 94: Testnet 4](https://bitcoin.org/bip/94/)
- [REST API của Mempool Testnet4](https://mempool.space/testnet4/docs/api/rest)
