# Lab 02: Bitcoin Script

Project Python cho Lab 02, gồm giao dịch P2PKH, giao dịch P2SH multisig 2-of-2
và báo cáo phân tích.

## Yêu cầu chính

| Phần | Kết quả cần đạt |
| --- | --- |
| Task 1 | Tạo địa chỉ P2PKH, nhận test coin, ký giao dịch chi tiêu, kiểm tra cục bộ và lưu minh chứng giao dịch. |
| Task 2 | Tạo redeem script và địa chỉ P2SH 2-of-2; chứng minh cần hai chữ ký hợp lệ để chi tiêu. |
| Task 3 | Trình bày thiết kế, kết quả, giới hạn, khó khăn và bài học trong báo cáo. |
| Nộp bài | Đặt source và báo cáo (tối đa 15 trang, cỡ chữ 12, không chèn source code) trong thư mục mã nhóm rồi nén thành `<GroupID>.zip`. |

Các hàm ví dụ trong đề (`create_txin`, `create_signed_transaction`,
`broadcast_tx`) chỉ mang tính minh họa, không phải API đã có sẵn trong project.
Cần dùng API thư viện thực tế hoặc tự viết helper và kiểm thử chúng.

## Cấu trúc hiện tại

```text
lab02/
|-- .venv/                  Môi trường Python cục bộ, nằm ngoài Git repo
`-- Code/                   Thư mục Git repo
    |-- common/             Cấu hình mạng và helper dùng chung
    |-- task1_p2pkh/        Mã Task 1 (chưa triển khai)
    |-- task2_multisig/     Mã Task 2 (chưa triển khai)
    |-- tests/              Kiểm thử cục bộ
    |-- evidence/           Minh chứng không chứa thông tin bí mật
    |-- .env.example        Cấu hình mẫu, không chứa secret thật
    |-- README.md
    |-- TIEN_DO_TV1.md      Trạng thái công việc riêng của TV1
    `-- network_config.md   Quyết định và lưu ý về mạng
```


## Quyết định mạng

Đề chỉ yêu cầu Bitcoin testnet, không chỉ rõ Testnet3, Testnet4 hay Signet.
Hiện project chọn **Testnet4 tạm thời**. API tra cứu UTXO đang cấu hình là
`https://mempool.space/testnet4/api`.

Không xem `python-bitcoinlib` với chain selector `testnet` là cấu hình cho
Testnet4. Khi tương tác mạng, cần dùng node/dịch vụ hỗ trợ Testnet4; tiền tố
địa chỉ hoặc kiểm thử script cục bộ không chứng minh UTXO thuộc đúng chain.
Cần xác nhận lựa chọn mạng với giảng viên và chọn faucet tương thích trước khi
nạp hoặc broadcast giao dịch. Xem [network_config.md](./network_config.md).

## Pipeline

1. Đọc đề, thống nhất phạm vi và tiêu chí nghiệm thu.
2. Dựng repo/cấu trúc project và quyết định mạng.
3. Tra cứu, phân tích và kiểm tra dữ liệu UTXO bằng `common.utxo`.
4. Tạo, ký và kiểm tra cục bộ giao dịch P2PKH và P2SH multisig.
5. Nạp test coin, broadcast trên đúng testnet và lưu TXID/minh chứng không bí mật.
6. Kiểm thử tích hợp, viết báo cáo và đóng gói bài nộp.

## Chạy kiểm thử

Kích hoạt môi trường ảo ở `lab02/.venv`. Từ thư mục `lab02`, chuyển vào repo
`Code` rồi chạy toàn bộ test:

```powershell
Push-Location .\Code
python -m unittest discover -s tests -v
Pop-Location
```

Chỉ chạy test UTXO:

```powershell
Push-Location .\Code
python -m unittest discover -s tests -p test_utxo.py -v
Pop-Location
```

Các test UTXO hiện dùng dữ liệu giả lập, không cần kết nối mạng. Tra cứu UTXO
thực tế mới gọi API explorer; không broadcast giao dịch trước khi xác nhận
faucet, ví và broadcaster đều dùng Testnet4.

## Quy ước làm việc nhóm

- Tách nhánh theo từng task và gộp thay đổi đã review vào nhánh dùng chung.
- Ghi mã task/issue trong tên nhánh và pull request.
- Chạy test cục bộ trước khi gửi review.
- Chỉ lưu TXID và minh chứng không bí mật; không commit private key, WIF,
  file `.env` hoặc seed phrase.
