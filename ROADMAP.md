# Chọn lộ trình học

[Trang chính](README.md) · [Đối chiếu mã cũ](DOI-CHIEU.md)

## Năm phần chung

Đọc theo thứ tự 01 đến 05. Nếu đã có kinh nghiệm, thử các mốc sau để chọn điểm bắt đầu.

- **01** — Giải thích vì sao tác vụ chỉ tính toán 3 ms vẫn trễ hạn 10 ms.
- **02** — Dựng VM, chuyển hướng log, kiểm tra quyền và tìm nguyên nhân một dịch vụ dừng.
- **03** — Viết chương trình C tạo tiến trình con, truyền dữ liệu qua pipe, đóng đúng các FD và thu mã thoát.
- **04** — Theo dấu một lần đọc tệp, giải thích lúc nào luồng bị chặn và lúc nào cần đọc đĩa.
- **05** — Đo trước và sau một thay đổi, chỉ ra bằng chứng phân biệt nghẽn CPU với chờ I/O.

## Chọn nhánh và đồ án

- **Embedded và FreeRTOS** — Học 06, bổ sung [07.01 · Nền tảng mạng Linux](07-linux-networking/01-mang-linux/README.md) và [07.02 · Linux Networking](07-linux-networking/02-linux-networking/README.md) nếu bo có mạng. Kết thúc bằng [09.01 · Chuyển đổi từ MCU/FreeRTOS sang Linux, 5 Câu hỏi cốt lõi & Dự án kết hợp](09-projects/01-capstone-freertos-bridge/README.md).
- **Mạng** — Học 07, đối chiếu [05.04 · Phân tích hiệu năng I/O và mạng](05-debugging-performance/04-io-network-performance/README.md) khi đo độ trễ. Dùng [09.02 · Đồ án tổng hợp và bảo vệ quyết định kỹ thuật](09-projects/02-do-an-tong-hop/README.md) để kiểm tra dịch vụ từ máy khách.
- **Vận hành** — Học [07.01 · Nền tảng mạng Linux](07-linux-networking/01-mang-linux/README.md) và [07.03 · Dịch vụ mạng, reverse proxy và firewall](07-linux-networking/03-service-firewall/README.md), sau đó học 08 và làm [09.02 · Đồ án tổng hợp và bảo vệ quyết định kỹ thuật](09-projects/02-do-an-tong-hop/README.md).

Cả ba nhánh kết thúc ở [10.01 · Thiết kế và xử lý sự cố ở mức senior](10-case-studies/01-senior-troubleshooting/README.md). Nộp nhật ký, giả thuyết đã loại trừ, thay đổi và cách hoàn tác.

## Danh sách đầy đủ

### [01 · Máy tính và hệ điều hành](01-computer-os-fundamentals/README.md)

- [01.01 · Nền tảng máy tính và hệ điều hành](01-computer-os-fundamentals/01-nen-tang-may-tinh/README.md)
- [01.02 · Linux và RTOS: đúng kết quả, đúng thời điểm](01-computer-os-fundamentals/02-linux-va-rtos/README.md)
- [01.03 · Kiến trúc Linux và vai trò các thành phần](01-computer-os-fundamentals/03-kien-truc-linux/README.md)
- [01.04 · Linux, GNU/Linux và bản phân phối](01-computer-os-fundamentals/04-linux-va-distro/README.md)

### [02 · Sử dụng Linux](02-linux-fundamentals/README.md)

- [02.01 · Yêu cầu phần cứng, cài đặt và môi trường lab](02-linux-fundamentals/01-cai-dat-va-lab/README.md)
- [02.02 · Linux Fundamentals](02-linux-fundamentals/02-linux-fundamentals/README.md)
- [02.03 · Terminal, shell và cách tự tra cứu](02-linux-fundamentals/03-terminal-va-shell/README.md)
- [02.04 · Cây thư mục và các loại file](02-linux-fundamentals/04-thu-muc-va-file/README.md)
- [02.05 · Thao tác file, pipe và redirect](02-linux-fundamentals/05-file-va-luong-du-lieu/README.md)
- [02.06 · Tìm kiếm, regex và xử lý văn bản](02-linux-fundamentals/06-xu-ly-van-ban/README.md)
- [02.07 · User, group và quyền truy cập](02-linux-fundamentals/07-user-va-phan-quyen/README.md)
- [02.08 · Package, repository và thư viện](02-linux-fundamentals/08-package-va-thu-vien/README.md)
- [02.09 · Shell scripting có kiểm soát lỗi](02-linux-fundamentals/09-shell-scripting/README.md)
- [02.10 · Tiến trình, thread và signal](02-linux-fundamentals/10-process-thread-signal/README.md)
- [02.11 · Toàn bộ quá trình boot và shutdown](02-linux-fundamentals/11-boot-va-shutdown/README.md)
- [02.12 · systemd, log và cứu hộ dịch vụ](02-linux-fundamentals/12-systemd-va-cuu-ho/README.md)

### [03 · Lập trình hệ thống](03-system-programming/README.md)

- [03.01 · Compilation & Execution](03-system-programming/01-compilation-execution/README.md)
- [03.02 · System call và vòng đời chương trình](03-system-programming/02-system-call/README.md)
- [03.03 · Process Management](03-system-programming/03-process-management/README.md)
- [03.04 · Thread & Concurrency](03-system-programming/04-thread-concurrency/README.md)
- [03.05 · Inter-Process Communication (IPC)](03-system-programming/05-ipc/README.md)
- [03.06 · Memory Management](03-system-programming/06-memory-management/README.md)
- [03.07 · File System & File I/O](03-system-programming/07-filesystem-file-io/README.md)
- [03.08 · Signal & Timer](03-system-programming/08-signal-timer/README.md)
- [03.09 · I/O Multiplexing & Event Driven](03-system-programming/09-io-multiplexing-event-driven/README.md)

### [04 · Cơ chế bên trong kernel](04-kernel-internals/README.md)

- [04.01 · Linux Kernel Architecture](04-kernel-internals/01-linux-kernel-architecture/README.md)
- [04.02 · Quản lý bộ nhớ và page fault](04-kernel-internals/02-quan-ly-bo-nho/README.md)
- [04.03 · Thuật toán lập lịch CPU](04-kernel-internals/03-ly-thuyet-lap-lich/README.md)
- [04.04 · Scheduler thực tế trong Linux](04-kernel-internals/04-scheduler-linux/README.md)
- [04.05 · Real-time scheduling và PREEMPT_RT](04-kernel-internals/05-real-time-linux/README.md)
- [04.06 · CPU Scheduling & Real-time Linux](04-kernel-internals/06-cpu-scheduling-realtime/README.md)
- [04.07 · Đồng thời, khóa và xử lý bất đồng bộ](04-kernel-internals/07-dong-thoi-va-khoa/README.md)
- [04.08 · Driver, module và đường đi I/O](04-kernel-internals/08-driver-va-io/README.md)

### [05 · Gỡ lỗi và hiệu năng](05-debugging-performance/README.md)

- [05.01 · Phương pháp tìm bottleneck](05-debugging-performance/01-phuong-phap-hieu-nang/README.md)
- [05.02 · Debugging & Performance](05-debugging-performance/02-debugging-performance/README.md)
- [05.03 · Phân tích CPU và bộ nhớ chuyên sâu](05-debugging-performance/03-cpu-memory-performance/README.md)
- [05.04 · Phân tích hiệu năng I/O và mạng](05-debugging-performance/04-io-network-performance/README.md)
- [05.05 · Debugging, tracing và phân tích crash](05-debugging-performance/05-debug-tracing-crash/README.md)

### [06 · Embedded Linux và BSP](06-embedded-linux/README.md)

- [06.01 · Build kernel và Linux tối giản trong QEMU](06-embedded-linux/01-build-kernel/README.md)
- [06.02 · Linux Device Driver](06-embedded-linux/02-linux-device-driver/README.md)
- [06.03 · Embedded Linux](06-embedded-linux/03-embedded-linux/README.md)
- [06.04 · Embedded Linux BSP & Board Bring-up (Junior → Mid-level → Senior → Nâng cao)](06-embedded-linux/04-track-b-embedded-linux-bsp/README.md)

### [07 · Lập trình và vận hành mạng](07-linux-networking/README.md)

- [07.01 · Nền tảng mạng Linux](07-linux-networking/01-mang-linux/README.md)
- [07.02 · Linux Networking](07-linux-networking/02-linux-networking/README.md)
- [07.03 · Dịch vụ mạng, reverse proxy và firewall](07-linux-networking/03-service-firewall/README.md)
- [07.04 · Linux Networking (Junior → Mid-level → Senior → Nâng cao)](07-linux-networking/04-track-a-linux-networking/README.md)

### [08 · Quản trị hệ thống và SRE](08-system-administration/README.md)

- [08.01 · Storage stack và filesystem](08-system-administration/01-storage-filesystem/README.md)
- [08.02 · LVM, RAID, mã hóa và bảo vệ dữ liệu](08-system-administration/02-lvm-raid-backup/README.md)
- [08.03 · Xác thực, capabilities và kiểm soát truy cập bắt buộc](08-system-administration/03-xac-thuc-va-mac/README.md)
- [08.04 · Linux Security & Isolation](08-system-administration/04-linux-security-isolation/README.md)
- [08.05 · Hardening và quản lý bản vá](08-system-administration/05-hardening-va-ban-va/README.md)
- [08.06 · Tự động hóa cấu hình với Ansible](08-system-administration/06-ansible/README.md)
- [08.07 · Quan sát và vận hành dịch vụ](08-system-administration/07-observability/README.md)
- [08.08 · Backup, recovery và quản lý thay đổi](08-system-administration/08-backup-recovery/README.md)
- [08.09 · Container, namespace và cgroups v2](08-system-administration/09-container-cgroups/README.md)
- [08.10 · Virtualization và thiết kế tài nguyên](08-system-administration/10-virtualization/README.md)

### [09 · Đồ án](09-projects/README.md)

- [09.01 · Chuyển đổi từ MCU/FreeRTOS sang Linux, 5 Câu hỏi cốt lõi & Dự án kết hợp](09-projects/01-capstone-freertos-bridge/README.md)
- [09.02 · Đồ án tổng hợp và bảo vệ quyết định kỹ thuật](09-projects/02-do-an-tong-hop/README.md)

### [10 · Phân tích sự cố](10-case-studies/README.md)

- [10.01 · Thiết kế và xử lý sự cố ở mức senior](10-case-studies/01-senior-troubleshooting/README.md)
