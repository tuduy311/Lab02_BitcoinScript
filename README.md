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
|-- TIEN_DO_TV1.md          Theo dõi công việc TV1, nằm ngoài Git repo
`-- Code/                   Thư mục Git repo
    |-- common/             Cấu hình mạng và helper dùng chung
    |-- task1_p2pkh/        Tạo ví, dựng, ký và xác minh giao dịch P2PKH cục bộ
    |-- task2_multisig/     Mã Task 2 (chưa triển khai)
    |-- tests/              Kiểm thử cục bộ
    |-- evidence/           Minh chứng không chứa thông tin bí mật
    |-- .env.example        Cấu hình mẫu, không chứa secret thật
    |-- requirements.txt
    |-- README.md
    `-- network_config.md   Quyết định và lưu ý về mạng
```


## Quyết định mạng

Đề chỉ yêu cầu Bitcoin testnet, không chỉ rõ Testnet3, Testnet4 hay Signet.
Nhóm đã xác nhận dùng **Testnet4** với giảng viên. API tra cứu UTXO đang cấu hình là
`https://mempool.space/testnet4/api`.

Không xem `python-bitcoinlib` với chain selector `testnet` là cấu hình cho
Testnet4. Khi tương tác mạng, cần dùng node/dịch vụ hỗ trợ Testnet4; tiền tố
địa chỉ hoặc kiểm thử script cục bộ không chứng minh UTXO thuộc đúng chain.
Cần chọn faucet hỗ trợ Testnet4 trước khi nạp coin. Xem
[network_config.md](./network_config.md) để biết giới hạn tương thích.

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

## Task 1 · Chạy cục bộ

Từ thư mục `lab2`, tạo môi trường và cài thư viện bằng PowerShell:

```powershell
python -m venv .venv
$env:Path = "$(Resolve-Path .venv/Scripts);$env:Path"
python -m pip install -r Code/requirements.txt
```

Trên Windows, nếu import `bitcoin.wallet` báo lỗi ở `ctypes.LoadLibrary` và
Python có DLL `DLLs/libcrypto-3.dll`, sao chép DLL đó vào môi trường ảo với tên
mà `python-bitcoinlib` tìm. Giữ thư mục `Scripts` ở đầu PATH:

```powershell
$crypto = python -c "import pathlib,sys; print(pathlib.Path(sys.base_prefix) / 'DLLs' / 'libcrypto-3.dll')"
Copy-Item -LiteralPath $crypto -Destination .venv/Scripts/ssl.dll
python -c "from bitcoin.wallet import CBitcoinSecret"
```

Từ `Code/`, tạo địa chỉ và lưu khóa mới vào `secrets/p2pkh.wif`:

```powershell
python -m task1_p2pkh.generate_wallet
```

Lệnh in public key và địa chỉ P2PKH. Giữ file WIF trên máy ký. Sau khi nạp testnet BTC, đối chiếu `txid`, `vout`, `value_sat` qua
`common.utxo`.
Lưu raw hex của giao dịch nạp vào `funding.hex` từ explorer cùng mạng. Với
Testnet4, endpoint explorer là `GET /testnet4/api/tx/<txid>/hex`.

```powershell
python -m task1_p2pkh.spend_p2pkh --prev-tx-file funding.hex `
  --txid $fundingTxid --vout $fundingVout --destination $recipient `
  --amount-sat 10000 --fee-sat 500
```

Đặt `$fundingTxid`, `$fundingVout` và `$recipient` theo giao dịch thực tế.
Lệnh hỗ trợ một UTXO P2PKH và địa chỉ đích testnet dạng P2PKH, P2SH hoặc
SegWit v0. Dùng `--fee-rate` thay cho `--fee-sat` để ước tính phí theo
kích thước tối đa dự kiến và số sat/vB nguyên. Các con số trên chỉ minh
họa cách gọi. Kết quả gồm phí, kích thước, TXID tính cục bộ và raw transaction
đã ký để TV1 kiểm tra trước. Khi dùng `--broadcast`, lệnh kiểm tra UTXO còn
chưa chi tiêu trên explorer và giá trị khớp với funding transaction, sau đó
mới gửi lên Testnet4. TXID phản hồi được lưu vào
`evidence/broadcast_txids.txt`. Chỉ broadcast sau khi kiểm tra kỹ số tiền, phí
và địa chỉ nhận.

Mỗi input dùng `txid:vout` để tham chiếu output trước. Ví dụ, input
20.000 sat gửi 10.000 sat với phí 500 sat thì output tiền thừa là 9.500 sat.
`scriptSig` đưa chữ ký và public key lên stack. `OP_DUP` sao chép public key,
`OP_HASH160` băm bản sao, `OP_EQUALVERIFY` so khớp hash với điều kiện khóa,
và `OP_CHECKSIG` xác minh chữ ký theo dữ liệu giao dịch được ràng buộc bởi
`SIGHASH_ALL`. Kết quả `VerifyScript` xác nhận điều kiện script tại máy.
TV1 kiểm tra UTXO còn chưa chi tiêu, phí relay và trạng thái trên mạng.

## Quy ước làm việc nhóm

- Tách nhánh theo từng task và gộp thay đổi đã review vào nhánh dùng chung.
- Ghi mã task/issue trong tên nhánh và pull request.
- Chạy test cục bộ trước khi gửi review.
- Chỉ lưu TXID và minh chứng không bí mật; không commit private key, WIF,
  file `.env` hoặc seed phrase.
