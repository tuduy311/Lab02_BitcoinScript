# Quyết định cấu hình mạng

## Lựa chọn hiện tại

Đề bài yêu cầu Bitcoin testnet nhưng không nêu rõ Testnet3, Testnet4 hay
Signet. Project đang chọn **Testnet4 tạm thời**
- Bitcoin Core hỗ trợ Testnet4 từ phiên bản 28.0 với tùy chọn `-testnet4`.
- Helper tra cứu UTXO hiện dùng API Mempool Testnet4:
  `https://mempool.space/testnet4/api`.
- Endpoint tip của explorer đã truy cập được khi kiểm tra trước đó.
- Chưa chọn hoặc kiểm thử faucet; chưa nạp coin và chưa broadcast giao dịch.

## Tương thích và an toàn

Không xem `python-bitcoinlib.SelectParams("testnet")` là cấu hình node
Testnet4. Lựa chọn này chỉ đặt tham số testnet của thư viện; cần node/dịch vụ
hỗ trợ Testnet4 để xác thực và broadcast. Địa chỉ có tiền tố testnet giống
nhau không chứng minh UTXO thuộc đúng chain.

Trước khi gửi giao dịch lên mạng:

1. Xác nhận với giảng viên rằng Testnet4 đáp ứng yêu cầu môn học.
2. Chọn faucet hỗ trợ rõ ràng Testnet4.
3. Đảm bảo ví/tạo địa chỉ, tra cứu UTXO và broadcast đều dùng Testnet4.
4. Kiểm tra giao dịch cục bộ và rà soát đầu ra; chỉ dùng test coin không có
   giá trị thực.

## Tài liệu tham khảo

- [Ghi chú phát hành Bitcoin Core 28.0](https://bitcoincore.org/en/releases/28.0/)
- [BIP 94: Testnet 4](https://bitcoin.org/bip/94/)
- [REST API của Mempool Testnet4](https://mempool.space/testnet4/docs/api/rest)
