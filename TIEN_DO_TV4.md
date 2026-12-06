# Tiến độ TV4 · Chi tiêu P2SH multisig 2-of-2

TV4 phụ trách chính **M08, M18, M19, M22**. M08 đã có ghi chú kỹ thuật, M18 và M19 đã có mã và test. M22 đã có lệnh gửi giao dịch trên Testnet4 và kiểm tra explorer. Luồng M22 đã được kiểm thử với phản hồi HTTP giả lập. Nghiệm thu trên mạng (**T13, S06**) còn chờ UTXO nạp của M21 và hai khóa tương ứng với địa chỉ P2SH của nhóm.

## Đối chiếu đề PDF với Excel

Nguồn tại thư mục cha của repo gồm `Lab02.pdf` và `lab02_blockchain.xlsx`. Mã công việc lấy từ sheet `Cong viec`, vai trò từ `Phan cong`, ca test từ `Kiem thu` và minh chứng từ `Nop bai`.

| Đề bài | Đầu việc trong Excel | Vai trò của TV4 |
|---|---|---|
| Mục 1–3, trang 1–2. Nắm Bitcoin Script, giao dịch, UTXO và chuẩn bị môi trường testnet/faucet. | M01–M08 | Phối hợp M01, M07 và phụ trách M08. TV1 phụ trách lựa chọn mạng, explorer và faucet ở M04. |
| Mục 4.3–4.4, trang 3–4. Tạo P2PKH, nạp coin, chi tiêu và broadcast. | M09–M15 | Phần P2PKH do TV1, TV2 và TV5 phụ trách. TV4 dùng lại helper đọc WIF, cấu hình mạng và ngưỡng dust. |
| Mục 5.2–5.4, trang 4–5. Dùng hai public key được cung cấp để tạo P2SH, nạp qua faucet, ký chi tiêu và broadcast, rồi giải thích lợi ích bảo mật. | M16–M17 tạo địa chỉ, M21 nạp, M18–M19 dựng/ký, M20 kiểm thử và M22 broadcast. T08/T11/T12 kiểm tra script. T13 và S06 kiểm tra trên Testnet và lưu hai TXID. | Phụ trách M18, M19, M22, T08, T11, T12, T13 và S06. Phối hợp M16, M17 và M20. Lệnh tạo script dùng `--pubkeys` khi đề cung cấp khóa công khai. Việc chi tiêu cần hai private key tương ứng. |
| Mục 6, trang 5–6. Phân tích ưu nhược điểm, ứng dụng, khó khăn và bài học. | M28–M31 | Phối hợp M29–M30. Phần ghi chú bên dưới có thể dùng để tổng hợp báo cáo. |
| Mục 7, trang 6. Nộp ZIP theo mã nhóm với `Code/` và `Report.pdf`. Báo cáo tối đa 15 trang, trình bày một trang, cỡ chữ 12, ghi nguồn và không chèn mã nguồn. | M31–M33, S01–S15. M34 là buổi tập demo trong kế hoạch nhóm. | Phối hợp review M32 và demo M34. Phần của TV4 trong hồ sơ nộp là S06. |

Excel bổ sung kiểm thử dự kiến thất bại, QA trên máy khác (M25–M26), logging/tích hợp (M23–M24) và cách thu minh chứng (M27). Đề đánh giá khả năng khóa rồi chi tiêu thật. Vì vậy kết quả local phục vụ M20 và R04, còn T13 cần kết quả explorer trên Testnet4.

## M08 · ECDSA, sighash và thứ tự khóa

- Redeem script giữ thứ tự `PK1, PK2` trong `OP_2 <PK1> <PK2> OP_2 OP_CHECKMULTISIG`. Output P2SH khóa theo `HASH160(redeemScript)`. Khi ký, phần mềm đối chiếu cả hai WIF với redeem script và đối chiếu redeem script với output nạp.
- Với input duy nhất, hai khóa ký cùng một digest tính từ redeem script, giao dịch, chỉ số input 0 và `SIGHASH_ALL`. Mỗi phần tử chữ ký gồm chữ ký ECDSA mã hóa DER và một byte chỉ loại sighash. `SIGHASH_ALL` ràng buộc các output và dữ liệu giao dịch theo quy tắc ký legacy. Test đổi giá trị output sau khi ký cho thấy cách chữ ký bị vô hiệu.
- `scriptSig` đẩy `OP_0`, chữ ký của PK1, chữ ký của PK2 và redeem script theo thứ tự đó. `OP_CHECKMULTISIG` đối chiếu chữ ký theo thứ tự khóa. Trình thông dịch còn lấy thêm một phần tử dummy, và quy tắc NULLDUMMY yêu cầu phần tử đó rỗng. T08 kiểm tra ca hợp lệ, T11 đảo chữ ký, T12 bỏ dummy. Bộ test cũ còn kiểm tra thiếu chữ ký và khóa lạ.
- 2-of-2 phù hợp khi hai bên đều phải đồng ý chi tiền. Mất một khóa khiến giao dịch không thể ký đủ. Hai định dạng SEC của cùng một điểm secp256k1 vẫn đại diện cho cùng một khóa, nên mã tạo script từ chối cặp này. Để minh họa phân quyền trong thực tế, mỗi bên phải quản lý riêng khóa của mình.

Nguồn kỹ thuật [BIP 16](https://github.com/bitcoin/bips/blob/master/bip-0016.mediawiki), [BIP 147](https://github.com/bitcoin/bips/blob/master/bip-0147.mediawiki) và [Mempool Testnet4 API](https://mempool.space/testnet4/docs/api/rest).

## M18–M22 · Luồng chi tiêu và cách chạy

M18 dựng một input tham chiếu `txid:vout`, một output thanh toán và một output tiền thừa P2SH nếu còn dư. Phí là số satoshi cố định do người dùng chọn. Ví dụ UTXO 50.000 sat, gửi 10.000 sat và phí 1.000 sat thì tiền thừa là 39.000 sat. Mã chặn thiếu tiền, phí không dương và output dưới ngưỡng dust.

M19 đọc hai WIF tại máy ký, kiểm tra địa chỉ đích, TXID và output được tham chiếu, ký, rồi gọi `VerifyScript`. M22 nhận file giao dịch đã ký, lấy giao dịch nạp từ explorer Testnet4, xác minh lại script trước khi gửi, kiểm tra trạng thái chi tiêu của UTXO rồi gửi raw hex. Nếu explorer đã thấy chính giao dịch đó, lệnh chỉ đọc trạng thái. Nếu UTXO đã bị giao dịch khác chi tiêu, lệnh dừng trước POST.

Chạy từ thư mục gốc repo trong môi trường Python đã cài `requirements.txt`. Để tái hiện local, chạy toàn bộ unit test. Bộ test dùng khóa và giao dịch giả lập, còn các lệnh HTTP được mô phỏng.

```powershell
python -B -m unittest discover -s tests -v
```

Khi thực hiện T13, dùng redeem script tạo từ hai public key của đề hoặc của nhóm. Lấy TXID/vout do TV3 bàn giao sau bước nạp và dùng đúng hai WIF theo thứ tự ban đầu. Chạy tra cứu UTXO từ hai public key, lấy raw hex của giao dịch nạp rồi ký. Các biến `$pk1`, `$pk2`, `$fundingTxid`, `$fundingVout`, `$redeemHex`, `$recipient`, `$amountSat`, `$feeSat`, `$key1Path` và `$key2Path` lấy từ giao dịch và máy ký của nhóm.

```powershell
$env:BITCOIN_NETWORK = 'testnet4'
python -m task2_multisig.create_multisig --pubkeys $pk1 $pk2 --check-utxo
Invoke-RestMethod "https://mempool.space/testnet4/api/tx/$fundingTxid/hex" |
    Set-Content -Encoding ascii funding.hex

python -m task2_multisig.spend_multisig `
    --key1-file $key1Path --key2-file $key2Path --redeem-script $redeemHex `
    --prev-tx-file funding.hex --txid $fundingTxid --vout $fundingVout `
    --destination $recipient --amount-sat $amountSat --fee-sat $feeSat --output signed.hex
```

Sau khi đối chiếu người nhận, số tiền, phí và TXID cục bộ, chạy lệnh M22. Lưu hai liên kết explorer và trạng thái xác nhận cho S06. Nếu POST bị timeout hoặc explorer chưa trả trạng thái, kiểm tra TXID đã in và dùng lại đúng file `signed.hex` khi thử lại. Giữ WIF trên máy ký. Lệnh gửi chỉ cần giao dịch đã ký.

```powershell
python -m task2_multisig.broadcast_multisig --signed-tx-file signed.hex |
    Tee-Object evidence/TV4_TESTNET4.log
```

## Kết quả kiểm thử và bàn giao

Lượt kiểm thử TV4 trước phần bổ sung TV3 ghi nhận **35/35 test đạt**, gồm 14 test có sẵn và 21 test mới. Xem [log cục bộ](evidence/TV4_LOCAL_TESTS.log). Các test mới kiểm tra dựng input/output, phí và tiền thừa, T08/T11/T12, sự ràng buộc của `SIGHASH_ALL`, WIF/CLI, tra UTXO, luồng broadcast giả lập, chống gửi lặp khi đã thấy giao dịch, và phản hồi explorer lỗi. T13 và S06 còn chờ UTXO thật của nhóm. Repo hiện chưa có giao dịch nạp Testnet4 và khóa tương ứng để thực hiện lượt đó.

- **M01, M07, M16, M17, M20, M23** có đối chiếu yêu cầu, kiểm tra redeem script/địa chỉ và kiểm thử qua mã ký thật, dùng chung cấu hình mạng và helper UTXO.
- **M27, M29, M30, M32, M34** có log local, phần phân tích chữ ký, giới hạn và trình tự demo để bàn giao. Minh chứng explorer của M27 còn phụ thuộc kết quả chi tiêu thật. **M26** cần kết quả M22 và lượt QA trên máy khác của TV5.

| Tình trạng | File | Nội dung |
|---|---|---|
| Mới | [`task2_multisig/transaction.py`](task2_multisig/transaction.py) | M18. Dựng giao dịch từ UTXO, phí và tiền thừa. |
| Mới | [`task2_multisig/spend_multisig.py`](task2_multisig/spend_multisig.py) | M19. Đọc WIF, ký và kiểm tra P2SH cục bộ, xuất raw transaction. |
| Mới | [`task2_multisig/broadcast_multisig.py`](task2_multisig/broadcast_multisig.py) | M22. Kiểm tra UTXO, gửi raw transaction và đọc trạng thái trên explorer Testnet4. |
| Sửa | [`task2_multisig/create_multisig.py`](task2_multisig/create_multisig.py) | Sửa tham số gọi `fetch_utxos`, xác thực điểm secp256k1 và từ chối hai biểu diễn của cùng một public key. |
| Mới | [`tests/test_multisig_spend.py`](tests/test_multisig_spend.py) | Thêm test luồng dựng, ký, gọi CLI và broadcast giả lập. |
| Mới | [`evidence/TV4_LOCAL_TESTS.log`](evidence/TV4_LOCAL_TESTS.log) | Log chạy lại toàn bộ bộ test. |
| Mới | `TIEN_DO_TV4.md` | Tài liệu đối chiếu, ghi chú M08, hướng dẫn chạy và danh sách thay đổi. |

## Rà soát và bổ sung công việc của TV3

| Mã | Tình trạng và đầu ra |
|---|---|
| **M07** | Đã có sơ đồ khóa/mở khóa và so sánh script hash của P2SH với public-key hash của P2PKH. Xem [nháp của TV3](BAO_CAO_PHAN2_TV3.md). |
| **M16–M17 / T07** | Đã có tạo cặp khóa hoặc nhập hai public key theo thứ tự, dựng redeem script và đối chiếu `HASH160` với địa chỉ và `scriptPubKey`. Ca T07 kiểm tra địa chỉ testnet, nội dung script và tính tái lập. |
| **M20 / T09–T10 / S07** | Bộ gốc có đủ T07–T12. Bổ sung T09 và T10 gọi trực tiếp `verify_spend` của luồng M19. T09 thử cả hai trường hợp chỉ còn một chữ ký. T10 thay từng chữ ký bằng chữ ký của khóa thứ ba. Lệnh bên dưới lưu log dùng cho S07. |
| **M21** | Bổ sung đối chiếu `txid:vout`, giá trị satoshi và `scriptPubKey` với giao dịch nạp, tùy chọn lọc theo TXID, số xác nhận, chiều cao block và link explorer. Phần nạp qua faucet và minh chứng TXID thật được thực hiện ở bước Testnet4 bên dưới. |
| **M29 / S14** | Nháp TV3 đã giải thích `OP_0`, `m-of-n`, đánh đổi khi mất khóa và khác biệt P2PKH/P2SH. Danh mục tham khảo bên dưới dùng để hợp nhất vào `Report.pdf`. |

M21 phụ thuộc **M17** (địa chỉ P2SH đã được đối chiếu) và **M04** (nhóm chốt mạng/faucet). Khi explorer trả về giao dịch đã vào block, số xác nhận là `tip_height - block_height + 1`. Giao dịch chưa vào block hiển thị `0`. M21 bàn giao TXID nạp và `vout` cho M22. Việc đối chiếu UTXO dựa trên dữ liệu explorer tại thời điểm tra cứu.

| File trong lượt bổ sung TV3 | Thay đổi |
|---|---|
| Mới · [`task2_multisig/funding.py`](task2_multisig/funding.py) | Dùng helper tra UTXO chung, đối chiếu output nạp và tính số xác nhận Testnet4. |
| Sửa · [`task2_multisig/create_multisig.py`](task2_multisig/create_multisig.py) | Mở rộng `--check-utxo` với `--funding-txid`, in thông tin xác nhận và liên kết explorer. |
| Mới · [`tests/test_multisig_funding.py`](tests/test_multisig_funding.py) | Kiểm thử phản hồi explorer giả lập cho UTXO rỗng, chưa/đã xác nhận, TXID lọc, output sai và dữ liệu block lỗi. |
| Sửa · [`tests/test_multisig_spend.py`](tests/test_multisig_spend.py) | Thêm T09/T10 cho luồng M19 và kiểm tra nội dung CLI tra UTXO. |
| Sửa · `TIEN_DO_TV4.md` | Bổ sung đối chiếu TV3, cách tự kiểm thử và danh mục nguồn. |

### 1. Chuẩn bị môi trường Windows

Mở PowerShell tại thư mục gốc `Lab02_BitcoinScript`. Dùng Python 3.10 trở lên. Nếu đã có `.venv` thì có thể dùng lại.

```powershell
if (-not (Test-Path .\.venv\Scripts\python.exe)) { python -m venv .venv }
$labPython = (Resolve-Path .\.venv\Scripts\python.exe).Path
$env:Path = "$(Split-Path -Parent $labPython);$env:Path"
& $labPython -m pip install -r requirements.txt
$env:BITCOIN_NETWORK = 'testnet4'
& $labPython -c "from bitcoin.wallet import CBitcoinSecret"
```

Nếu lệnh cuối lỗi tại `ctypes.LoadLibrary` khi dùng CPython trên Windows, dùng DLL libcrypto đi kèm chính bản Python của môi trường. Chạy tiếp khi lệnh import thành công.

```powershell
$labCrypto = & $labPython -c "from pathlib import Path; import sys; print(Path(sys.base_prefix) / 'DLLs' / 'libcrypto-3.dll')"
Copy-Item -LiteralPath $labCrypto -Destination .\.venv\Scripts\ssl.dll
& $labPython -c "from bitcoin.wallet import CBitcoinSecret"
```

### 2. Chạy test local và lưu log S07

```powershell
& $labPython -B -m unittest discover -s tests -p 'test_multisig*.py' -v 2>&1 |
    Tee-Object -FilePath evidence/TV3_MULTISIG_LOCAL.log
$LASTEXITCODE

& $labPython -B -m unittest discover -s tests -v 2>&1 |
    Tee-Object -FilePath evidence/LAB02_ALL_TESTS.log
$LASTEXITCODE
```

Mỗi lượt đạt khi cuối log có `OK` và mã thoát `0`. Dự kiến bộ đầy đủ tìm thấy **43 phương thức test**. Trong log multisig, các ca T09/T10 phải hiện `ok`: phép xác minh chữ ký đã bị từ chối đúng như test yêu cầu. Kiểm tra thêm T07 tái lập được địa chỉ, T08 đủ chữ ký thành công, T11 sai thứ tự và T12 thiếu `OP_0` đều bị từ chối. Dùng `evidence/TV3_MULTISIG_LOCAL.log` làm minh chứng S07. Các lệnh test này dùng dữ liệu giả lập và không cần coin.

### 3. Nạp test coin và nghiệm thu M21

1. Chạy một trong hai cách tạo địa chỉ. Khi có hai public key do đề hoặc nhóm giao, dùng chúng theo thứ tự gốc. Nếu nhóm được phép tự tạo, chạy lệnh tạo hai khóa đúng một lần tại máy ký. Lưu hai public key, địa chỉ `2...`, redeem script và `scriptPubKey` từ đầu ra. Các lần tra cứu sau dùng lại cặp public key.

   ```powershell
   $pk1 = Read-Host 'Public key 1 (hex)'
   $pk2 = Read-Host 'Public key 2 (hex)'
   & $labPython -m task2_multisig.create_multisig --pubkeys $pk1 $pk2
   ```

   Nếu tự tạo khóa, dùng lệnh sau trước rồi gán `$pk1`, `$pk2` từ đầu ra của nó. Hai WIF mặc định nằm trong `secrets/` và được giữ trên máy ký.

   ```powershell
   & $labPython -m task2_multisig.create_multisig
   ```

2. Sau khi TV1 xác nhận **Testnet4**, mở faucet của nhóm và nhập **địa chỉ P2SH** vừa tạo. Một lựa chọn có biểu mẫu ghi nhận địa chỉ `2...` là [Testnet Help · Bitcoin Testnet4 Faucet](https://www.testnet.help/en/btcfaucet/testnet). Dùng luồng nhận test coin miễn phí. Hoàn thành bước xác minh trên trang nếu faucet yêu cầu, rồi lưu TXID nạp. Nếu faucet hết coin hoặc từ chối địa chỉ, ghi lại lỗi và dùng nguồn Testnet4 khác do nhóm xác nhận.

3. Tra lại đúng TXID nạp, ưu tiên thực hiện trước khi M22 chi tiêu output. Thay biến bằng TXID faucet trả về hoặc tra trên explorer Testnet4 theo địa chỉ đã nạp.

   ```powershell
   $fundingTxid = Read-Host 'Funding TXID (64 hex)'
   & $labPython -m task2_multisig.create_multisig --pubkeys $pk1 $pk2 `
       --check-utxo --funding-txid $fundingTxid 2>&1 |
       Tee-Object -FilePath evidence/TV3_M21_TESTNET4.log
   $LASTEXITCODE
   ```

4. Kiểm tra log có `Network: testnet4`, đúng địa chỉ và `scriptPubKey`, dòng `txid:vout`, số satoshi và `Funding explorer`. Nếu `Confirmations: 0`, chạy lại sau khi explorer đưa giao dịch vào block. Khi có ít nhất một xác nhận, lưu log và ảnh explorer, bàn giao **TXID nạp, vout, giá trị, hai public key đúng thứ tự và redeem script** cho TV4. Nếu lệnh báo không còn output chưa chi tiêu, kiểm tra trang TXID để phân biệt địa chỉ/TXID nhập sai với output đã được chi tiêu. Giữ WIF ngoài log và ảnh minh chứng.

5. Để tiếp tục **T13/S06**, TV4 dùng UTXO vừa xác nhận và hai WIF tương ứng để làm theo phần **M18–M22** ở trên. Chọn số sat gửi và phí sao cho đủ số dư, kiểm tra `Local VerifyScript: passed`, lưu raw transaction rồi chạy lệnh broadcast. Mở cả hai link explorer trong output để lưu TXID nạp và TXID chi tiêu cho S06.

### Nguồn bàn giao S14

- Đề `Lab02.pdf`, mục 5–7, và bảng phân công `lab02_blockchain.xlsx`.
- Dạng địa chỉ và quy tắc thực thi P2SH. [BIP 13](https://github.com/bitcoin/bips/blob/master/bip-0013.mediawiki) · [BIP 16](https://github.com/bitcoin/bips/blob/master/bip-0016.mediawiki)
- Dummy rỗng trong `OP_CHECKMULTISIG`. [BIP 147](https://github.com/bitcoin/bips/blob/master/bip-0147.mediawiki)
- Định dạng UTXO, giao dịch và chiều cao tip. [Mempool Testnet4 REST API](https://mempool.space/testnet4/docs/api/rest) · [Esplora API](https://github.com/Blockstream/esplora/blob/master/API.md)
- Thư viện dùng để dựng, ký và xác minh giao dịch. [python-bitcoinlib 0.12.2](https://pypi.org/project/python-bitcoinlib/0.12.2/)
