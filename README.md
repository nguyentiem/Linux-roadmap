# Linux Roadmap

[Học theo mục tiêu](ROADMAP.md) · [Tra cứu 59 bài theo mã cũ](DOI-CHIEU.md) · [Thuật ngữ](GLOSSARY.md) · [Tài liệu bổ sung](references/README.md)

Bắt đầu với [01.01 · Nền tảng máy tính và hệ điều hành](01-computer-os-fundamentals/01-nen-tang-may-tinh/README.md). Nếu đã lập trình MCU, hãy dùng [lộ trình Embedded](ROADMAP.md) để chọn phần cần ôn. Học chung phần 01–05, chọn một nhánh trong 06–08 rồi làm đồ án và phân tích sự cố.

Thực hành trên VM Debian hoặc Ubuntu dùng Bash và systemd. Tạo snapshot trước khi thay đổi cấu hình. Kiểm tra lại PID, tên thiết bị và địa chỉ mạng trong ví dụ trước khi chạy lệnh.

| Phần | Mục tiêu | Số bài |
|---|---|---:|
| [01 · Máy tính và hệ điều hành](01-computer-os-fundamentals/README.md) | Giải thích đường đi từ lệnh CPU đến kernel và so sánh Linux với FreeRTOS. | 4 |
| [02 · Sử dụng Linux](02-linux-fundamentals/README.md) | Dựng VM, thao tác tệp, viết script và điều tra một dịch vụ lỗi. | 12 |
| [03 · Lập trình hệ thống](03-system-programming/README.md) | Biên dịch chương trình C, quản lý tài nguyên và phối hợp các luồng. | 9 |
| [04 · Cơ chế bên trong kernel](04-kernel-internals/README.md) | Giải thích cách kernel cấp trang nhớ, chọn luồng và xử lý I/O. | 8 |
| [05 · Gỡ lỗi và hiệu năng](05-debugging-performance/README.md) | Đo đường cơ sở, kiểm chứng giả thuyết và phân tích sự cố. | 5 |
| [06 · Embedded Linux và BSP](06-embedded-linux/README.md) | Boot kernel trong QEMU, ghép driver với thiết bị và đưa bo mạch vào hoạt động. | 4 |
| [07 · Lập trình và vận hành mạng](07-linux-networking/README.md) | Theo dấu gói tin từ giao diện mạng đến ứng dụng socket. | 4 |
| [08 · Quản trị hệ thống và SRE](08-system-administration/README.md) | Quản lý lưu trữ, bảo mật, triển khai, giám sát và phục hồi dịch vụ. | 10 |
| [09 · Đồ án](09-projects/README.md) | Chọn dự án theo nhánh và bàn giao bằng chứng chạy thử. | 2 |
| [10 · Phân tích sự cố](10-case-studies/README.md) | Dùng dữ liệu để loại trừ giả thuyết và bảo vệ quyết định kỹ thuật. | 1 |

## Thử ngay

[Lab C · Khi nào pipe báo EOF?](03-system-programming/05-ipc/labs/README.md) có mã nguồn, lệnh biên dịch, kết quả dự kiến và bài tập có lời giải.

## Dùng giáo trình

Mỗi bài có README.md và thư mục diagrams chứa SVG chỉnh sửa được bằng draw.io. Các phần ôn tập có thể thu gọn để đi thẳng vào thực hành. Dùng [hướng dẫn biên soạn](tools/README.md) để xây dựng bản HTML đọc offline từ Markdown.
