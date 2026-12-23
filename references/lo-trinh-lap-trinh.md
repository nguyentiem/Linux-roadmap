# Giáo trình Embedded Linux & System Programming (Basic Core)

[Đối chiếu hai lộ trình và cách sửa sơ đồ draw.io](../DOI-CHIEU.md)


Bộ bài học chi tiết biên soạn trực tiếp từ lộ trình [embedded_linux_roadmap.md](../Basic_core/embedded_linux_roadmap.md), dành cho kỹ sư đã có nền tảng C/C++, MCU và FreeRTOS.

Mỗi bài học được thiết kế súc tích, giàu mật độ thông tin và bao quát trọn vẹn từ khóa trong roadmap với cấu trúc thống nhất:
- **Định nghĩa & Cơ chế** (bản chất, sơ đồ, bảng đối chiếu).
- **Ví dụ minh họa** (C/C++, lệnh Linux, Makefile, Device Tree, Kernel Module sát thực tế).
- **Ngữ cảnh dùng trong thực tế** (dùng ở đâu trong sản phẩm Embedded / System / Networking).
- **Lưu ý & Bẫy thường gặp** (những lỗi hay gặp khi làm dự án và phỏng vấn).
- **Kinh nghiệm nâng cao & Đào sâu** (góc nhìn Senior, nội tại kernel/phần cứng, trade-offs, tuning & debug).
- **Tự kiểm tra nhanh** (câu hỏi chốt trước khi tick `[x]` trong roadmap).
- **Sơ đồ trực quan (`.drawio.svg`)** trong thư mục `diagrams/` của từng bài — vừa hiển thị sắc nét ngay trong Markdown/trình duyệt, vừa mở chỉnh sửa trực tiếp từng khối và mũi tên trên [draw.io](https://app.diagrams.net/) hoặc extension *Draw.io Integration* (VS Code).

> Xem [cấu hình phần cứng tham khảo](../02-linux-fundamentals/02-linux-fundamentals/README.md#phan-cung). Dung lượng RAM và flash phụ thuộc ảnh hệ thống, bộ ứng dụng và tải thực tế.

---

## Thứ tự học đề xuất

1. **Nền tảng**: Bài [01](../02-linux-fundamentals/02-linux-fundamentals/README.md) → [02](../03-system-programming/01-compilation-execution/README.md)
2. **Chương trình đang chạy**: Bài [03](../03-system-programming/03-process-management/README.md) → [04](../03-system-programming/04-thread-concurrency/README.md) → [06](../03-system-programming/06-memory-management/README.md)
3. **Trao đổi dữ liệu**: Bài [07](../03-system-programming/07-filesystem-file-io/README.md) → [05](../03-system-programming/05-ipc/README.md) → [08](../03-system-programming/08-signal-timer/README.md)
4. **Xử lý sự kiện**: Bài [10](../03-system-programming/09-io-multiplexing-event-driven/README.md) → [11](../07-linux-networking/02-linux-networking/README.md) → [09](../04-kernel-internals/06-cpu-scheduling-realtime/README.md)
5. **Làm việc với phần cứng**: Bài [12](../04-kernel-internals/01-linux-kernel-architecture/README.md) → [13](../06-embedded-linux/02-linux-device-driver/README.md) → [14](../06-embedded-linux/03-embedded-linux/README.md)
6. **Xuyên suốt mọi giai đoạn**: Bài [15 (Debugging & Performance)](../05-debugging-performance/02-debugging-performance/README.md) và [16 (Security & Isolation)](../08-system-administration/04-linux-security-isolation/README.md)

> **Chọn nhánh theo công việc:**
> - **Linux Networking**: `01 → 02 → 03 → 07 → 11 → 10 → 08 → 15` → [Bài 17 · Nhánh A](../07-linux-networking/04-track-a-linux-networking/README.md)
> - **Embedded Linux BSP**: `02 → 14 → 12 → 13 → 15` → [Bài 18 · Nhánh B](../06-embedded-linux/04-track-b-embedded-linux-bsp/README.md)
> - **Cầu nối MCU/FreeRTOS & Dự án tổng hợp**: [Bài 19 · Đối chiếu FreeRTOS, 5 câu hỏi cốt lõi & Dự án kết hợp](../09-projects/01-capstone-freertos-bridge/README.md)

---

## Danh sách đầy đủ 19 bài học

### Phần I · 16 chuyên đề nền tảng cốt lõi

| # | Chủ đề | Trọng tâm chính | Bài học | Sơ đồ (draw.io SVG) |
|---|---|---|---|---|
| 01 | **Linux Fundamentals** | Yêu cầu phần cứng chạy Linux (CPU/MMU/RAM/Flash/Timer/GIC/Boot ROM), Kiến trúc User/Kernel, Syscall, Shell/Bash, FHS, Permissions, Pipe/Redirect, Package | [01-linux-fundamentals.md](../02-linux-fundamentals/02-linux-fundamentals/README.md) | [Sơ đồ 01](../02-linux-fundamentals/02-linux-fundamentals/diagrams/01-linux-architecture-hw.drawio.svg) |
| 02 | **Compilation & Execution** | GCC/G++, Makefile/CMake, Cross-Compile, ABI, Static/Shared Lib, ELF, Dynamic Loader, `readelf`/`objdump` | [02-compilation-execution.md](../03-system-programming/01-compilation-execution/README.md) | [Sơ đồ 02](../03-system-programming/01-compilation-execution/diagrams/02-compilation-elf-linking.drawio.svg) |
| 03 | **Process Management** | `task_struct`, States, Context Switch, `fork`/`vfork`/`clone`/`exec`, CoW, Zombie/Orphan, Daemon/Session | [03-process-management.md](../03-system-programming/03-process-management/README.md) | [Sơ đồ 03](../03-system-programming/03-process-management/diagrams/03-process-lifecycle-cow.drawio.svg) |
| 04 | **Thread & Concurrency** | Pthreads, TLS, Mutex/Semaphore/Spinlock, Condvar/RWLock/Barrier, Atomic & Memory Ordering, Deadlock/PI | [04-thread-concurrency.md](../03-system-programming/04-thread-concurrency/README.md) | [Sơ đồ 04](../03-system-programming/04-thread-concurrency/diagrams/04-thread-sync-priority-inversion.drawio.svg) |
| 05 | **Inter-Process Communication (IPC)** | Pipe/FIFO, Message Queue, Shared Memory, Zero-copy, `eventfd`, Unix Socket, POSIX vs SysV IPC | [05-ipc.md](../03-system-programming/05-ipc/README.md) | [Sơ đồ 05](../03-system-programming/05-ipc/diagrams/05-ipc-comparison-zerocopy.drawio.svg) |
| 06 | **Memory Management** | MMU/Page Table/TLB, Page Fault/CoW/OOM, Layout, `malloc`/`brk`/`mmap`, Alignment/Coherency, Buddy/SLUB | [06-memory-management.md](../03-system-programming/06-memory-management/README.md) | [Sơ đồ 06](../03-system-programming/06-memory-management/diagrams/06-virtual-memory-mmu-layout.drawio.svg) |
| 07 | **File System & File I/O** | FD/Open File Description/Inode/Dentry/VFS, Buffered/Non-blocking/Async I/O, Page Cache, `fsync`, ext4/SquashFS/UBIFS | [07-filesystem-file-io.md](../03-system-programming/07-filesystem-file-io/README.md) | [Sơ đồ 07](../03-system-programming/07-filesystem-file-io/diagrams/07-filesystem-file-io.drawio.svg) |
| 08 | **Signal & Timer** | `sigaction`, Signal Mask, RT Signal, Async-Signal Safety, `signalfd`, POSIX Timer, `timerfd`, `CLOCK_MONOTONIC` | [08-signal-timer.md](../03-system-programming/08-signal-timer/README.md) | [Sơ đồ 08](../03-system-programming/08-signal-timer/diagrams/08-signal-timer-eventloop.drawio.svg) |
| 09 | **CPU Scheduling & Real-time Linux** | CFS/EEVDF, `SCHED_FIFO`/`RR`/`DEADLINE`, Nice/Affinity/SMP, Latency, `PREEMPT_RT`, Tickless, CPU Isolation | [09-cpu-scheduling-realtime.md](../04-kernel-internals/06-cpu-scheduling-realtime/README.md) | [Sơ đồ 09](../04-kernel-internals/06-cpu-scheduling-realtime/diagrams/09-scheduler-realtime-preempt.drawio.svg) |
| 10 | **I/O Multiplexing & Event Driven** | `select`/`poll`/`epoll` (LT vs ET), Reactor/Proactor, `eventfd`/`timerfd`/`signalfd`/`inotify`, `io_uring` | [10-io-multiplexing-event-driven.md](../03-system-programming/09-io-multiplexing-event-driven/README.md) | [Sơ đồ 10](../03-system-programming/09-io-multiplexing-event-driven/diagrams/10-epoll-reactor-iouring.drawio.svg) |
| 11 | **Linux Networking** | OSI/TCP-IP, Socket API, Byte Order, TCP State/Keepalive, Multicast/DHCP/DNS/Routing/NAT, HTTP/MQTT/TLS, `tcpdump` | [11-linux-networking.md](../07-linux-networking/02-linux-networking/README.md) | [Sơ đồ 11](../07-linux-networking/02-linux-networking/diagrams/11-tcp-socket-lifecycle-stack.drawio.svg) |
| 12 | **Linux Kernel Architecture** | Monolithic Kernel, Syscall Interface, Kernel Thread/Preemption, Interrupt vs Process Context, SoftIRQ/Workqueue, RCU, Oops/Panic | [12-linux-kernel-architecture.md](../04-kernel-internals/01-linux-kernel-architecture/README.md) | [Sơ đồ 12](../04-kernel-internals/01-linux-kernel-architecture/diagrams/12-kernel-interrupt-bottomhalf.drawio.svg) |
| 13 | **Linux Device Driver** | LKM, Char/Block/Net, `file_operations`, `copy_to/from_user`, Platform Driver, Device Tree, GPIO/I2C/SPI/UART, IRQ/DMA/MMIO, Sysfs/PM | [13-linux-device-driver.md](../06-embedded-linux/02-linux-device-driver/README.md) | [Sơ đồ 13](../06-embedded-linux/02-linux-device-driver/diagrams/13-driver-device-model-dt.drawio.svg) |
| 14 | **Embedded Linux** | Boot ROM → SPL → U-Boot → Kernel → DTB → RootFS/Initramfs, BusyBox/systemd, Buildroot/Yocto, MTD/UBI/UBIFS, OTA A/B, Secure Boot, Watchdog | [14-embedded-linux.md](../06-embedded-linux/03-embedded-linux/README.md) | [Sơ đồ 14](../06-embedded-linux/03-embedded-linux/diagrams/14-embedded-boot-sequence-ota.drawio.svg) |
| 15 | **Debugging & Performance** | GDB/gdbserver, Core Dump, `strace`/`ltrace`, Valgrind/ASan/TSan, `perf`/`ftrace`/`eBPF`, `dmesg`/`vmstat`/`/proc/PID/maps` | [15-debugging-performance.md](../05-debugging-performance/02-debugging-performance/README.md) | [Sơ đồ 15](../05-debugging-performance/02-debugging-performance/diagrams/15-debug-perf-methodology.drawio.svg) |
| 16 | **Linux Security & Isolation** | UID/GID, Capabilities, ASLR/NX/Canary, SELinux/AppArmor/Seccomp, Namespace, Cgroups v2, `chroot`, Container/Docker | [16-linux-security-isolation.md](../08-system-administration/04-linux-security-isolation/README.md) | [Sơ đồ 16](../08-system-administration/04-linux-security-isolation/diagrams/16-security-defense-in-depth.drawio.svg) |

### Phần II · Chuyên sâu theo nhánh nghề nghiệp & Dự án kết hợp

| # | Chủ đề | Trọng tâm chính | Bài học | Sơ đồ (draw.io SVG) |
|---|---|---|---|---|
| 17 | **Nhánh A · Linux Networking** | Junior → Mid → Senior: C/C++ FD RAII, Diagnostics 6 bước, Netlink/rtnetlink, Netfilter/nftables/conntrack, State Machine, eBPF/XDP & `tc` | [17-track-a-linux-networking.md](../07-linux-networking/04-track-a-linux-networking/README.md) | [Sơ đồ 17](../07-linux-networking/04-track-a-linux-networking/diagrams/17-networking-packet-flow-fsm.drawio.svg) |
| 18 | **Nhánh B · Embedded Linux BSP & Board Bring-up** | Junior → Mid → Senior: Embedded C/MMIO, Kconfig/Kbuild, UART Boot Debug 4 mốc, DT/PHY/MDIO/DSA, 10 mốc First Boot trên board mới, JTAG/DMA/Secure Boot | [18-track-b-embedded-linux-bsp.md](../06-embedded-linux/04-track-b-embedded-linux-bsp/README.md) | [Sơ đồ 18](../06-embedded-linux/04-track-b-embedded-linux-bsp/diagrams/18-bsp-ethernet-bringup-flow.drawio.svg) |
| 19 | **FreeRTOS ↔ Linux, 5 Câu hỏi cốt lõi & Dự án kết hợp** | Đối chiếu 15 cặp FreeRTOS–Linux, giải đáp sâu 5 câu hỏi trước khi học driver, thiết kế dự án Board Linux tự phục hồi Ethernet | [19-capstone-freertos-bridge.md](../09-projects/01-capstone-freertos-bridge/README.md) | [Sơ đồ 19](../09-projects/01-capstone-freertos-bridge/diagrams/19-capstone-self-healing-arch.drawio.svg) |

---

## Thư viện 19 Sơ đồ Trực quan (Xem trực tiếp trong Markdown Preview)

> Bấm trực tiếp vào bất kỳ sơ đồ nào bên dưới để mở file `.drawio.svg` chỉnh sửa trên **draw.io** (hoặc VS Code extension *Draw.io Integration*).

### 01 · Kiến trúc Linux & Yêu cầu phần cứng — [Đọc Bài 01](../02-linux-fundamentals/02-linux-fundamentals/README.md)
![01 · Kiến trúc Linux & Yêu cầu phần cứng](../02-linux-fundamentals/02-linux-fundamentals/diagrams/01-linux-architecture-hw.drawio.svg)

### 02 · Chuỗi biên dịch GCC, ELF & Dynamic Linking — [Đọc Bài 02](../03-system-programming/01-compilation-execution/README.md)
![02 · Chuỗi biên dịch GCC, ELF & Dynamic Linking](../03-system-programming/01-compilation-execution/diagrams/02-compilation-elf-linking.drawio.svg)

### 03 · Vòng đời Tiến trình & Copy-on-Write — [Đọc Bài 03](../03-system-programming/03-process-management/README.md)
![03 · Vòng đời Tiến trình & Copy-on-Write](../03-system-programming/03-process-management/diagrams/03-process-lifecycle-cow.drawio.svg)

### 04 · Process vs Thread & Priority Inheritance — [Đọc Bài 04](../03-system-programming/04-thread-concurrency/README.md)
![04 · Process vs Thread & Priority Inheritance](../03-system-programming/04-thread-concurrency/diagrams/04-thread-sync-priority-inversion.drawio.svg)

### 05 · Bản đồ IPC & Copy vs Zero-Copy — [Đọc Bài 05](../03-system-programming/05-ipc/README.md)
![05 · Bản đồ IPC & Copy vs Zero-Copy](../03-system-programming/05-ipc/diagrams/05-ipc-comparison-zerocopy.drawio.svg)

### 06 · MMU, Page Table, TLB & Memory Layout — [Đọc Bài 06](../03-system-programming/06-memory-management/README.md)
![06 · MMU, Page Table, TLB & Memory Layout](../03-system-programming/06-memory-management/diagrams/06-virtual-memory-mmu-layout.drawio.svg)

### 07 · Kiến trúc VFS 3 tầng & Page Cache — [Đọc Bài 07](../03-system-programming/07-filesystem-file-io/README.md)
![07 · Kiến trúc VFS 3 tầng & Page Cache](../03-system-programming/07-filesystem-file-io/diagrams/07-filesystem-file-io.drawio.svg)

### 08 · Signal & Kiến trúc signalfd/timerfd — [Đọc Bài 08](../03-system-programming/08-signal-timer/README.md)
![08 · Signal & Kiến trúc signalfd/timerfd](../03-system-programming/08-signal-timer/diagrams/08-signal-timer-eventloop.drawio.svg)

### 09 · Linux Scheduler & PREEMPT_RT — [Đọc Bài 09](../04-kernel-internals/06-cpu-scheduling-realtime/README.md)
![09 · Linux Scheduler & PREEMPT_RT](../04-kernel-internals/06-cpu-scheduling-realtime/diagrams/09-scheduler-realtime-preempt.drawio.svg)

### 10 · epoll Reactor vs io_uring Proactor — [Đọc Bài 10](../03-system-programming/09-io-multiplexing-event-driven/README.md)
![10 · epoll Reactor vs io_uring Proactor](../03-system-programming/09-io-multiplexing-event-driven/diagrams/10-epoll-reactor-iouring.drawio.svg)

### 11 · Vòng đời TCP Socket & TCP/IP Stack — [Đọc Bài 11](../07-linux-networking/02-linux-networking/README.md)
![11 · Vòng đời TCP Socket & TCP/IP Stack](../07-linux-networking/02-linux-networking/diagrams/11-tcp-socket-lifecycle-stack.drawio.svg)

### 12 · Top Half, Bottom Half & Interrupt vs Process Context — [Đọc Bài 12](../04-kernel-internals/01-linux-kernel-architecture/README.md)
![12 · Top Half, Bottom Half & Interrupt vs Process Context](../04-kernel-internals/01-linux-kernel-architecture/diagrams/12-kernel-interrupt-bottomhalf.drawio.svg)

### 13 · Device Model, Device Tree & Luồng Syscall xuống Phần cứng — [Đọc Bài 13](../06-embedded-linux/02-linux-device-driver/README.md)
![13 · Device Model, Device Tree & Luồng Syscall xuống Phần cứng](../06-embedded-linux/02-linux-device-driver/diagrams/13-driver-device-model-dt.drawio.svg)

### 14 · Chuỗi Boot Embedded Linux & OTA A/B — [Đọc Bài 14](../06-embedded-linux/03-embedded-linux/README.md)
![14 · Chuỗi Boot Embedded Linux & OTA A/B](../06-embedded-linux/03-embedded-linux/diagrams/14-embedded-boot-sequence-ota.drawio.svg)

### 15 · Bản đồ Công cụ Debug & Profiling — [Đọc Bài 15](../05-debugging-performance/02-debugging-performance/README.md)
![15 · Bản đồ Công cụ Debug & Profiling](../05-debugging-performance/02-debugging-performance/diagrams/15-debug-perf-methodology.drawio.svg)

### 16 · Phòng thủ Đa tầng & Container Isolation — [Đọc Bài 16](../08-system-administration/04-linux-security-isolation/README.md)
![16 · Phòng thủ Đa tầng & Container Isolation](../08-system-administration/04-linux-security-isolation/diagrams/16-security-defense-in-depth.drawio.svg)

### 17 · Nhánh A: Netfilter 5 Hooks & FSM Tự phục hồi — [Đọc Bài 17](../07-linux-networking/04-track-a-linux-networking/README.md)
![17 · Nhánh A: Netfilter 5 Hooks & FSM Tự phục hồi](../07-linux-networking/04-track-a-linux-networking/diagrams/17-networking-packet-flow-fsm.drawio.svg)

### 18 · Nhánh B: Bring-up Ethernet & 10 Mốc First-Boot — [Đọc Bài 18](../06-embedded-linux/04-track-b-embedded-linux-bsp/README.md)
![18 · Nhánh B: Bring-up Ethernet & 10 Mốc First-Boot](../06-embedded-linux/04-track-b-embedded-linux-bsp/diagrams/18-bsp-ethernet-bringup-flow.drawio.svg)

### 19 · Dự án kết hợp: Board Linux Tự phục hồi Ethernet — [Đọc Bài 19](../09-projects/01-capstone-freertos-bridge/README.md)
![19 · Dự án kết hợp: Board Linux Tự phục hồi Ethernet](../09-projects/01-capstone-freertos-bridge/diagrams/19-capstone-self-healing-arch.drawio.svg)
