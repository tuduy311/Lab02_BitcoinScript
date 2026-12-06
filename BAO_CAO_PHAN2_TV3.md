# Nháp Báo Cáo Phần 2 (TV3): P2SH Multisig 2-of-2

Tài liệu này tổng hợp nội dung thiết kế và phân tích cho **M07** (kiến thức nền tảng P2SH/Multisig) và **M29** (nháp báo cáo phần 2: multisig, P2SH, chữ ký và khác biệt với P2PKH).

---

## 1. Kiến trúc P2SH Multisig 2-of-2 (M07)

### 1.1 Sơ đồ luồng khóa và mở khóa (Locking & Unlocking)

```text
[Giao dịch nạp tiền (Funding TX)]
  Output scriptPubKey (P2SH):
    OP_HASH160 <20-byte HASH160(redeemScript)> OP_EQUAL
                          ▲
                          │ băm SHA-256 -> RIPEMD-160
                          │
  redeemScript (2-of-2):  │
    OP_2 <PK1> <PK2> OP_2 OP_CHECKMULTISIG

[Giao dịch chi tiêu (Spending TX)]
  Input scriptSig:
    OP_0 <sig1> <sig2> <serialized redeemScript>
      │
      ├─► Bước 1 (P2SH hash check):
      │     HASH160(redeemScript) == <scriptHash> ?  ──► Nếu sai: FAIL
      │
      └─► Bước 2 (Redeem script execution):
            Chạy redeemScript với stack còn lại [OP_0, sig1, sig2]:
            OP_2 <PK1> <PK2> OP_2 OP_CHECKMULTISIG  ──► Cần đủ 2 chữ ký hợp lệ
```

### 1.2 Phân biệt Public-Key Hash (P2PKH) và Script Hash (P2SH)

| Tiêu chí | P2PKH (Pay-to-Public-Key-Hash) | P2SH (Pay-to-Script-Hash) |
| --- | --- | --- |
| **Đối tượng được băm (`HASH160`)** | Public key đơn lẻ (`HASH160(PK)`). | Toàn bộ `redeemScript` (`HASH160(redeemScript)`). |
| **`scriptPubKey`** | `OP_DUP OP_HASH160 <pubKeyHash> OP_EQUALVERIFY OP_CHECKSIG` | `OP_HASH160 <scriptHash> OP_EQUAL` |
| **Tiền tố địa chỉ Testnet (Base58Check)** | `m` hoặc `n` (version byte `111` / `0x6f`). | `2` (version byte `196` / `0xc4`). |
| **Dữ liệu mở khóa (`scriptSig`)** | `<sig> <PK>` | `OP_0 <sig1> <sig2> <redeemScript>` |
| **Ai biết điều kiện chi tiêu khi nhận tiền?** | Người gửi chỉ biết hash của 1 public key. | Người gửi chỉ cần biết 20-byte hash của script; điều kiện chi tiêu thực sự (2-of-2, 2-of-3, timelock...) chỉ lộ ra khi người nhận chi tiêu. |

---

## 2. Cơ chế Multisig `m-of-n` và vai trò của `OP_0` (M29)

### 2.1 Mô hình `m-of-n` và cấu hình `2-of-2`

Trong Bitcoin Script, `OP_CHECKMULTISIG` cho phép thiết lập điều kiện **m-of-n**: cần ít nhất `m` chữ ký hợp lệ tương ứng với `m` khóa khác nhau trong danh sách `n` public key (`1 <= m <= n`).

Với cấu hình **2-of-2** trong Lab 02:
- `redeemScript`: `OP_2 <PK1> <PK2> OP_2 OP_CHECKMULTISIG`
- Cả hai khóa `PK1` và `PK2` đều bắt buộc phải ký vào cùng một `sighash` (tính theo `SignatureHash(redeemScript, tx, input_index, SIGHASH_ALL)`).
- **Thứ tự chữ ký:** `OP_CHECKMULTISIG` duyệt các chữ ký và public key theo đúng thứ tự xuất hiện trên stack. Nếu đảo ngược `<sig2> <sig1>` trong khi `redeemScript` là `<PK1> <PK2>`, quá trình xác minh sẽ thất bại.
- **Bảo mật & đánh đổi (trade-off):**
  - *Ưu điểm:* Không có điểm lỗi đơn lẻ về mặt lộ khóa (kẻ tấn công chiếm 1 khóa vẫn không thể chi tiêu).
  - *Nhược điểm:* Mất 1 trong 2 khóa sẽ làm kẹt UTXO vĩnh viễn (không có khóa dự phòng như `2-of-3`).

### 2.2 Tại sao `scriptSig` bắt buộc phải có `OP_0` ở đầu?

Trong cài đặt gốc của Bitcoin Core, `OP_CHECKMULTISIG` có một lỗi off-by-one lịch sử: sau khi lấy đủ `m` chữ ký và `n` public key ra khỏi stack, opcode này **lấy dư thêm 1 phần tử** trên stack rồi mới kiểm tra kết quả.

- Vì lỗi này là một phần của quy tắc đồng thuận (consensus rule) không thể sửa trực tiếp mà không gây hard fork, mọi `scriptSig` chi tiêu multisig truyền thống đều phải đẩy một giá trị giả (dummy element) là `OP_0` lên stack trước các chữ ký:
  `OP_0 <sig1> <sig2> <redeemScript>`
- Nếu bỏ `OP_0`, `OP_CHECKMULTISIG` sẽ báo thiếu phần tử dummy (`missing dummy value`) và giao dịch bị từ chối ngay khi kiểm tra cục bộ (`VerifyScript`) lẫn trên mạng.
- Quy tắc chuẩn `SCRIPT_VERIFY_NULLDUMMY` (BIP 147) còn yêu cầu phần tử dummy này bắt buộc phải là mảng rỗng (`OP_0`) để tránh transaction malleability.

---

## 3. Tóm tắt kiểm thử cục bộ 2-of-2 (T07–T12)

Các kịch bản trong `tests/test_multisig.py` kiểm chứng bằng `VerifyScript` với cờ `SCRIPT_VERIFY_P2SH | SCRIPT_VERIFY_SIGPUSHONLY | SCRIPT_VERIFY_CLEANSTACK`:

1. **T07:** `redeemScript` tạo tái lập từ `(PK1, PK2)`, `HASH160(redeemScript)` khớp địa chỉ P2SH testnet (`2...`, version `196`) và `scriptPubKey`.
2. **T08 (Pass):** `OP_0 <sig1> <sig2> <redeemScript>` hợp lệ, đúng thứ tự.
3. **T09 (Fail):** Chỉ cung cấp 1 chữ ký (`sig1` hoặc `sig2`).
4. **T10 (Fail):** Thay 1 chữ ký bằng chữ ký từ khóa thứ ba (key lạ).
5. **T11 (Fail):** Đổi thứ tự chữ ký thành `OP_0 <sig2> <sig1> <redeemScript>`.
6. **T12 (Fail):** Bỏ `OP_0` khỏi `scriptSig`.
