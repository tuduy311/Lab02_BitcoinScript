# Tiến độ công việc TV3

**Vai trò:** P2SH / Multisig script / Tests  
**Cập nhật:** 05-12-2026

## Danh sách mã việc của TV3

| Mã | Công việc | Tình trạng hiện tại |
| --- | --- | --- |
| M07 | Tìm hiểu P2SH, redeem script, multisig 2-of-2 và `OP_0` | Đã hoàn thành sơ đồ P2SH multisig và bảng phân biệt script hash vs public-key hash trong `BAO_CAO_PHAN2_TV3.md`. |
| M16 | Tạo 2 cặp khóa và `redeemScript` `OP_2 PK1 PK2 OP_2 CHECKMULTISIG` | Đã cài đặt trong `task2_multisig/create_multisig.py` (`build_multisig_redeem_script`), hỗ trợ tạo khóa mới hoặc tái lập từ `--pubkeys`. |
| M17 | Sinh P2SH address từ redeem script; so khớp script hash | Đã cài đặt `derive_p2sh_multisig` trong `task2_multisig/create_multisig.py`, đối chiếu `HASH160(redeemScript)` với P2SH address (`2...`, version `196`) và `scriptPubKey`. |
| M20 | Viết kiểm thử 2-of-2: đủ 2, thiếu 1, key lạ, đổi thứ tự sig | Đã cài đặt 6 unit test trong `tests/test_multisig.py` (T07–T12: tái lập & hash khớp, đủ 2 sig pass, thiếu 1 sig fail, key lạ fail, đổi thứ tự sig fail, thiếu `OP_0` fail). |
| M21 | Nạp testnet BTC đến P2SH; tra cứu UTXO và confirmations | Chưa thực hiện on-chain vì chưa chốt faucet Testnet4; đã tích hợp tùy chọn `--check-utxo` gọi `common.utxo.fetch_utxos` trong `task2_multisig/create_multisig.py`. |
| M29 | Viết phần multisig, P2SH, chữ ký và khác biệt P2PKH | Đã viết nháp báo cáo phần 2 trong `BAO_CAO_PHAN2_TV3.md`, giải thích `OP_0`, `m-of-n`, thứ tự chữ ký và khác biệt P2PKH vs P2SH. |

## Kiểm thử

Chạy toàn bộ unit tests từ thư mục gốc repo:

```bash
.venv/bin/python -m unittest discover -s tests -v
```
