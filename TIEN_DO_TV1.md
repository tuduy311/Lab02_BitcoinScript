# Tiến độ công việc TV1

**Vai trò:** Leader / Network / Integration  
**Cập nhật:** 02-12-2026

Đây là bản tóm tắt tình trạng theo code đang có. File Excel phân công chưa được
cập nhật; trạng thái bên dưới không đồng nghĩa các ô trạng thái trong Excel đã
được đánh dấu.

## Danh sách mã việc

| Mã | Công việc | Tình trạng hiện tại |
| --- | --- | --- |
| M01 | Đọc đề, thống nhất phạm vi và tiêu chí chấm | Đã đọc đề, tóm tắt yêu cầu và pipeline trong README. |
| M02 | Tạo repo, cấu trúc source, README, quy ước nhánh | Đã tạo cấu trúc `Code`, README và Git local. Chưa tạo GitHub remote, commit/push hoặc kiểm tra clone cho cả nhóm. |
| M04 | Chọn mạng testnet, explorer và faucet | Đã chọn Testnet4 tạm thời và ghi chú tương thích. Còn chờ giảng viên xác nhận và chưa chọn faucet. |
| M10 | Viết parser UTXO từ explorer API | Đã có `common/utxo.py`: phân tích txid/vout/value, hỗ trợ ví không có UTXO và báo lỗi HTTP/JSON/dữ liệu. 6 unit tests đã pass; chưa kiểm tra truy vấn UTXO của địa chỉ có coin thật. |
| M14 | Tạo ví/địa chỉ nhận testnet BTC và nạp qua faucet | Chưa làm. Phụ thuộc phần tạo ví của TV2 và xác nhận Testnet4/faucet. Chưa có TXID nạp. |
| M15 | Broadcast giao dịch đã ký và lưu TXID | Chưa làm. Cần giao dịch ký được, M14 hoàn tất và broadcaster hỗ trợ đúng mạng. |
| M23 | Tích hợp module mạng, logging, validation và xử lý lỗi | Đã có cấu hình mạng và helper UTXO dùng chung với kiểm tra dữ liệu/lỗi. Chưa tích hợp vào luồng giao dịch Task 1/2; logging và kiểm thử tích hợp còn thiếu. |
| M32 | Review code, test cuối, kiểm tra secret/dependency | Chưa làm; là công việc giai đoạn gần nộp bài. |
| M34 | Tập thuyết trình và chia nội dung cho 5 thành viên | Chưa làm; là công việc giai đoạn gần nộp bài. |

## Những gì đã được tạo

- Khung project trong `Code/`, `.gitignore` và `.env.example`.
- Cấu hình Testnet4 tạm thời trong `common/network.py`.
- Helper tra cứu/phân tích UTXO trong `common/utxo.py`.
- 6 unit tests trong `tests/test_utxo.py`.
- Tài liệu README, quyết định mạng và file tiến độ TV1 này.

## Pipeline hiện tại

Đọc yêu cầu → dựng cấu trúc repo → chọn Testnet4 tạm thời → gọi API explorer
để lấy UTXO → kiểm tra cấu trúc và dữ liệu UTXO → chạy unit tests.

**Điểm dừng hiện tại:** helper UTXO và test cục bộ đã có. Chưa triển khai tạo
ví/ký giao dịch, chưa nạp test coin, chưa broadcast và chưa làm minh chứng
on-chain. Bước tiếp theo là xác nhận mạng/faucet và phối hợp với TV2 để hoàn
thành luồng Task 1; không đưa private key/WIF vào Git.

## Kiểm thử

Kích hoạt `.venv` ở `lab02`, sau đó chạy từ thư mục `lab02`:

```powershell
Push-Location .\Code
python -m unittest discover -s tests -p test_utxo.py -v
Pop-Location
```

Lần kiểm thử gần nhất: **6 test pass**. Các test giả lập phản hồi explorer,
không nạp coin hoặc gửi giao dịch lên mạng.
