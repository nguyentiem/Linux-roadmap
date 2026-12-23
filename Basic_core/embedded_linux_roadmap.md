# Lộ trình học Embedded Linux và System Programming

Dành cho người đã có nền tảng C/C++, MCU và FreeRTOS. Đánh dấu `[x]` khi bạn có thể giải thích cơ chế và minh họa bằng một ví dụ.

## Thứ tự học đề xuất

Số trong ngoặc tương ứng với mục trong danh sách bên dưới. Học gỡ lỗi (15) và bảo mật (16) xuyên suốt các giai đoạn.

1. **Nền tảng** — Linux (1), biên dịch và thực thi (2).
2. **Chương trình đang chạy** — tiến trình (3), luồng (4), bộ nhớ (6).
3. **Trao đổi dữ liệu** — file và I/O (7), IPC (5), tín hiệu và bộ định thời (8).
4. **Xử lý sự kiện** — I/O multiplexing (10), mạng (11), lập lịch thời gian thực (9).
5. **Làm việc với phần cứng** — kernel (12), driver (13), hệ thống Linux nhúng (14).

## Chọn nhánh theo công việc

| Mục tiêu | Thứ tự ôn các mục nền tảng | Bài thực hành đầu tiên |
|---|---|---|
| [Linux Networking](#networking) | 1 → 2 → 3 → 7 → 11 → 10 → 8 → 15 | Viết TCP client/server và xác định nguyên nhân khi kết nối lỗi |
| [Embedded Linux BSP](#bsp) | 2 → 14 → 12 → 13 → 15 | Build image cho board đã được hỗ trợ và phân tích log UART |

Nếu đã quen MCU và FreeRTOS, bạn có thể bắt đầu với BSP trên board có sẵn, sau đó học Networking khi kiểm tra cổng Ethernet. Nếu chỉ có PC Linux, hãy bắt đầu với socket và chẩn đoán mạng.

Hai phần cuối giữ mức tối thiểu của từng kỹ năng trong bảng yêu cầu. **Junior, Mid-level và Senior** là ba nhóm kỹ năng bắt buộc với độ khó tăng dần. **Học thêm** là nhóm tùy chọn. Các bài thực hành là gợi ý để tự kiểm tra.

## Danh sách từ khóa

### 1. Linux Fundamentals

> **Bài học**: [Bài 01 · Linux Fundamentals & Yêu cầu phần cứng](../02-linux-fundamentals/02-linux-fundamentals/README.md) · **Chỉnh sửa trên draw.io**: [01-linux-architecture-hw.drawio.svg](../02-linux-fundamentals/02-linux-fundamentals/diagrams/01-linux-architecture-hw.drawio.svg)

![Bài 01 · Kiến trúc Linux phân tầng & Yêu cầu phần cứng](../02-linux-fundamentals/02-linux-fundamentals/diagrams/01-linux-architecture-hw.drawio.svg)

- [ ] Linux Architecture, Kernel Space và User Space, System Call
- [ ] Shell, Bash, Linux Commands, Shell Scripting
- [ ] Filesystem Hierarchy (FHS), Users, Groups, Permissions
- [ ] Environment Variables, stdin, stdout, stderr, Redirection, Pipeline
- [ ] Package Management

### 2. Compilation & Execution

> **Bài học**: [Bài 02 · Compilation & Execution](../03-system-programming/01-compilation-execution/README.md) · **Chỉnh sửa trên draw.io**: [02-compilation-elf-linking.drawio.svg](../03-system-programming/01-compilation-execution/diagrams/02-compilation-elf-linking.drawio.svg)

![Bài 02 · Chuỗi biên dịch GCC, ELF & Dynamic Linking](../03-system-programming/01-compilation-execution/diagrams/02-compilation-elf-linking.drawio.svg)

- [ ] GCC, G++, Preprocessor, Compiler, Assembler, Linker
- [ ] Makefile, CMake, Cross Compilation, ABI
- [ ] Static Library, Shared Library, Static Linking, Dynamic Linking
- [ ] ELF Format, Loader, Dynamic Loader, Symbol Table, Memory Layout
- [ ] objdump, readelf, nm, ldd

### 3. Process Management

> **Bài học**: [Bài 03 · Process Management](../03-system-programming/03-process-management/README.md) · **Chỉnh sửa trên draw.io**: [03-process-lifecycle-cow.drawio.svg](../03-system-programming/03-process-management/diagrams/03-process-lifecycle-cow.drawio.svg)

![Bài 03 · Vòng đời Tiến trình & Copy-on-Write](../03-system-programming/03-process-management/diagrams/03-process-lifecycle-cow.drawio.svg)

- [ ] Program và Process, PCB, task_struct, PID, PPID
- [ ] Process Lifecycle, Process States, Context Switching
- [ ] `fork()`, `vfork()`, `clone()`, `exec()` family, Copy-on-Write
- [ ] `wait()`, `waitpid()`, `exit()`, `_exit()`, Zombie, Orphan
- [ ] Daemon Process, Process Group, Session

### 4. Thread & Concurrency

> **Bài học**: [Bài 04 · Thread & Concurrency](../03-system-programming/04-thread-concurrency/README.md) · **Chỉnh sửa trên draw.io**: [04-thread-sync-priority-inversion.drawio.svg](../03-system-programming/04-thread-concurrency/diagrams/04-thread-sync-priority-inversion.drawio.svg)

![Bài 04 · Process vs Thread & Priority Inheritance](../03-system-programming/04-thread-concurrency/diagrams/04-thread-sync-priority-inversion.drawio.svg)

- [ ] Process và Thread, Pthreads, Thread Lifecycle, Join, Detach, Cancellation, TLS
- [ ] Race Condition, Critical Section, Mutex, Semaphore, Spinlock
- [ ] Condition Variable, Read-Write Lock, Barrier
- [ ] Atomic Operations, Memory Ordering, Thread Safety, Reentrancy
- [ ] Deadlock, Livelock, Starvation, Priority Inversion, Thread Pool

### 5. Inter-Process Communication (IPC)

> **Bài học**: [Bài 05 · Inter-Process Communication](../03-system-programming/05-ipc/README.md) · **Chỉnh sửa trên draw.io**: [05-ipc-comparison-zerocopy.drawio.svg](../03-system-programming/05-ipc/diagrams/05-ipc-comparison-zerocopy.drawio.svg)

![Bài 05 · Bản đồ IPC & Copy vs Zero-Copy](../03-system-programming/05-ipc/diagrams/05-ipc-comparison-zerocopy.drawio.svg)

- [ ] Anonymous Pipe, Named Pipe (FIFO), Message Queue
- [ ] Shared Memory, Memory-Mapped File, Zero-copy
- [ ] Signal, eventfd, Unix Domain Socket, TCP/UDP Socket
- [ ] POSIX IPC, System V IPC, IPC Synchronization

### 6. Memory Management

> **Bài học**: [Bài 06 · Memory Management](../03-system-programming/06-memory-management/README.md) · **Chỉnh sửa trên draw.io**: [06-virtual-memory-mmu-layout.drawio.svg](../03-system-programming/06-memory-management/diagrams/06-virtual-memory-mmu-layout.drawio.svg)

![Bài 06 · MMU, Page Table, TLB & Memory Layout](../03-system-programming/06-memory-management/diagrams/06-virtual-memory-mmu-layout.drawio.svg)

- [ ] Physical Memory, Virtual Address Space, MMU, Page Table, Paging, TLB
- [ ] Page Fault, Demand Paging, Copy-on-Write, Swap, OOM Killer
- [ ] Stack, Heap, Text, Data, BSS
- [ ] `malloc()`, `calloc()`, `realloc()`, `free()`, `brk()`, `sbrk()`
- [ ] `mmap()`, `munmap()`, `mprotect()`
- [ ] Memory Fragmentation, Alignment, Memory Leak, Cache Coherency
- [ ] Buddy Allocator, SLAB, SLUB

### 7. File System & File I/O

> **Bài học**: [Bài 07 · File System & File I/O](../03-system-programming/07-filesystem-file-io/README.md) · **Chỉnh sửa trên draw.io**: [07-filesystem-file-io.drawio.svg](../03-system-programming/07-filesystem-file-io/diagrams/07-filesystem-file-io.drawio.svg)

![Bài 07 · Kiến trúc VFS 3 tầng & Page Cache](../03-system-programming/07-filesystem-file-io/diagrams/07-filesystem-file-io.drawio.svg)

- [ ] Everything Is a File, File Descriptor (FD), FD Table, Open File Description
- [ ] Inode, Dentry, Virtual File System (VFS)
- [ ] `open()`, `read()`, `write()`, `close()`, `lseek()`, `ioctl()`, `dup()`, `dup2()`
- [ ] Buffered và Unbuffered I/O, Blocking và Non-blocking I/O, Synchronous và Asynchronous I/O
- [ ] Page Cache, `fsync()`, `fdatasync()`, File Locking
- [ ] Hard Link, Symbolic Link, Mount, Unmount, /proc, /sys, /dev
- [ ] ext4, tmpfs, SquashFS, UBIFS

### 8. Signal & Timer

> **Bài học**: [Bài 08 · Signal & Timer](../03-system-programming/08-signal-timer/README.md) · **Chỉnh sửa trên draw.io**: [08-signal-timer-eventloop.drawio.svg](../03-system-programming/08-signal-timer/diagrams/08-signal-timer-eventloop.drawio.svg)

![Bài 08 · Signal & Kiến trúc signalfd/timerfd](../03-system-programming/08-signal-timer/diagrams/08-signal-timer-eventloop.drawio.svg)

- [ ] Signal Handler, `signal()`, `sigaction()`, `kill()`, `raise()`
- [ ] Signal Mask, Pending Signal, Real-time Signal, Async-Signal Safety, signalfd
- [ ] `alarm()`, `setitimer()`, POSIX Timer, timerfd
- [ ] CLOCK_REALTIME, CLOCK_MONOTONIC, `nanosleep()`

### 9. CPU Scheduling & Real-time Linux

> **Bài học**: [Bài 09 · CPU Scheduling & Real-time Linux](../04-kernel-internals/06-cpu-scheduling-realtime/README.md) · **Chỉnh sửa trên draw.io**: [09-scheduler-realtime-preempt.drawio.svg](../04-kernel-internals/06-cpu-scheduling-realtime/diagrams/09-scheduler-realtime-preempt.drawio.svg)

![Bài 09 · Linux Scheduler & PREEMPT_RT](../04-kernel-internals/06-cpu-scheduling-realtime/diagrams/09-scheduler-realtime-preempt.drawio.svg)

- [ ] Linux Scheduler, Preemptive Scheduling, CFS, EEVDF
- [ ] Scheduling Policy, SCHED_OTHER, SCHED_FIFO, SCHED_RR, SCHED_DEADLINE
- [ ] Priority, Nice, CPU Affinity, SMP, Multicore, Load Balancing
- [ ] Context Switching, Interrupt Latency, Scheduling Latency
- [ ] PREEMPT_RT, Tickless Kernel, CPU Isolation

### 10. I/O Multiplexing & Event Driven

> **Bài học**: [Bài 10 · I/O Multiplexing & Event Driven](../03-system-programming/09-io-multiplexing-event-driven/README.md) · **Chỉnh sửa trên draw.io**: [10-epoll-reactor-iouring.drawio.svg](../03-system-programming/09-io-multiplexing-event-driven/diagrams/10-epoll-reactor-iouring.drawio.svg)

![Bài 10 · epoll Reactor vs io_uring Proactor](../03-system-programming/09-io-multiplexing-event-driven/diagrams/10-epoll-reactor-iouring.drawio.svg)

- [ ] `select()`, `poll()`, epoll, Level Triggered, Edge Triggered
- [ ] Event Loop, Reactor Pattern, Proactor Pattern
- [ ] eventfd, timerfd, signalfd, inotify, io_uring

### 11. Linux Networking

> **Bài học**: [Bài 11 · Linux Networking](../07-linux-networking/02-linux-networking/README.md) · **Chỉnh sửa trên draw.io**: [11-tcp-socket-lifecycle-stack.drawio.svg](../07-linux-networking/02-linux-networking/diagrams/11-tcp-socket-lifecycle-stack.drawio.svg)

![Bài 11 · Vòng đời TCP Socket & TCP/IP Stack](../07-linux-networking/02-linux-networking/diagrams/11-tcp-socket-lifecycle-stack.drawio.svg)

- [ ] OSI Model, TCP/IP, MAC, IP, ARP, TCP và UDP
- [ ] Socket Programming, `socket()`, `bind()`, `listen()`, `accept()`, `connect()`, `send()`, `recv()`
- [ ] Byte Order, TCP Handshake, Socket Buffer, Keepalive
- [ ] Multicast, Broadcast, DHCP, DNS, Routing, NAT
- [ ] HTTP, MQTT, TLS, Wireshark, tcpdump

### 12. Linux Kernel Architecture

> **Bài học**: [Bài 12 · Linux Kernel Architecture](../04-kernel-internals/01-linux-kernel-architecture/README.md) · **Chỉnh sửa trên draw.io**: [12-kernel-interrupt-bottomhalf.drawio.svg](../04-kernel-internals/01-linux-kernel-architecture/diagrams/12-kernel-interrupt-bottomhalf.drawio.svg)

![Bài 12 · Top Half, Bottom Half & Interrupt vs Process Context](../04-kernel-internals/01-linux-kernel-architecture/diagrams/12-kernel-interrupt-bottomhalf.drawio.svg)

- [ ] Monolithic Kernel, System Call Interface, Kernel Mode và User Mode
- [ ] Kernel Thread, Kernel Module, Kernel Preemption
- [ ] Interrupt, Exception, Interrupt Context và Process Context
- [ ] Top Half, Bottom Half, SoftIRQ, Tasklet, Workqueue
- [ ] Wait Queue, Kernel Synchronization, RCU (Read-Copy-Update)
- [ ] Kernel Memory Management, Kernel Panic, Oops

### 13. Linux Device Driver

> **Bài học**: [Bài 13 · Linux Device Driver](../06-embedded-linux/02-linux-device-driver/README.md) · **Chỉnh sửa trên draw.io**: [13-driver-device-model-dt.drawio.svg](../06-embedded-linux/02-linux-device-driver/diagrams/13-driver-device-model-dt.drawio.svg)

![Bài 13 · Device Model, Device Tree & Luồng Syscall xuống Phần cứng](../06-embedded-linux/02-linux-device-driver/diagrams/13-driver-device-model-dt.drawio.svg)

- [ ] Loadable Kernel Module (LKM), Character Device, Block Device, Network Device
- [ ] Major, Minor, file_operations, `copy_to_user()`, `copy_from_user()`
- [ ] Device Model, Bus, Device, Driver, Platform Driver, Probe, Remove
- [ ] Device Tree (DTS, DTB, DTSI), GPIO Subsystem, I2C, SPI, UART
- [ ] Interrupt Handling, DMA, DMA Mapping, MMIO, `ioremap()`
- [ ] Sysfs, Procfs, udev, Power Management

### 14. Embedded Linux

> **Bài học**: [Bài 14 · Embedded Linux](../06-embedded-linux/03-embedded-linux/README.md) · **Chỉnh sửa trên draw.io**: [14-embedded-boot-sequence-ota.drawio.svg](../06-embedded-linux/03-embedded-linux/diagrams/14-embedded-boot-sequence-ota.drawio.svg)

![Bài 14 · Chuỗi Boot Embedded Linux & OTA A/B](../06-embedded-linux/03-embedded-linux/diagrams/14-embedded-boot-sequence-ota.drawio.svg)

- [ ] Boot Sequence, Boot ROM, SPL, U-Boot, Bootloader, Kernel Image, Device Tree
- [ ] Root Filesystem (RootFS), Initramfs, Init Process (PID 1), BusyBox, systemd
- [ ] Buildroot, Yocto Project, BSP, Cross Toolchain, Kernel Configuration
- [ ] Flash Partition, MTD, UBI, UBIFS
- [ ] OTA Update, A/B Partition, Secure Boot, Watchdog

### 15. Debugging & Performance

> **Bài học**: [Bài 15 · Debugging & Performance](../05-debugging-performance/02-debugging-performance/README.md) · **Chỉnh sửa trên draw.io**: [15-debug-perf-methodology.drawio.svg](../05-debugging-performance/02-debugging-performance/diagrams/15-debug-perf-methodology.drawio.svg)

![Bài 15 · Bản đồ Công cụ Debug & Profiling](../05-debugging-performance/02-debugging-performance/diagrams/15-debug-perf-methodology.drawio.svg)

- [ ] GDB, GDB Server, Core Dump, strace, ltrace
- [ ] Valgrind, AddressSanitizer, ThreadSanitizer
- [ ] perf, ftrace, eBPF, Profiling, Latency Measurement
- [ ] dmesg, journalctl, top, htop, ps, vmstat, iostat, /proc/PID/maps

### 16. Linux Security & Isolation

> **Bài học**: [Bài 16 · Linux Security & Isolation](../08-system-administration/04-linux-security-isolation/README.md) · **Chỉnh sửa trên draw.io**: [16-security-defense-in-depth.drawio.svg](../08-system-administration/04-linux-security-isolation/diagrams/16-security-defense-in-depth.drawio.svg)

![Bài 16 · Phòng thủ Đa tầng & Container Isolation](../08-system-administration/04-linux-security-isolation/diagrams/16-security-defense-in-depth.drawio.svg)

- [ ] UID, GID, File Permissions, Linux Capabilities, Privilege Separation
- [ ] ASLR, NX Bit, Stack Canary
- [ ] SELinux, AppArmor, Seccomp
- [ ] Namespace, Cgroups, chroot, Container, Docker

## Đối chiếu FreeRTOS với Linux

> **Bài học giải thích sâu**: [Bài 19 · Chuyển đổi FreeRTOS ↔ Linux, 5 câu hỏi cốt lõi & Dự án kết hợp](../09-projects/01-capstone-freertos-bridge/README.md)

Các cặp dưới đây tương đồng về vai trò. Cơ chế thực thi và phạm vi chia sẻ tài nguyên có thể khác nhau.

| FreeRTOS | Linux |
|---|---|
| Task | Thread |
| TCB | `task_struct` |
| `xTaskCreate()` | `pthread_create()` |
| `vTaskDelete(NULL)` | `pthread_exit()` cho luồng hiện tại |
| Queue | Message Queue |
| Semaphore | POSIX Semaphore |
| Mutex | Pthread Mutex |
| Task Notification | `eventfd` khi cần báo sự kiện bằng bộ đếm |
| Software Timer | POSIX Timer, `timerfd` |
| Scheduler | Linux Scheduler |
| Critical Section | Lock hoặc thao tác atomic tùy ngữ cảnh |
| ISR | Kernel Interrupt Handler |
| MPU | MMU hỗ trợ bảo vệ bộ nhớ trên Linux có MMU |
| HAL | Device Driver và các subsystem |
| BSP | Linux BSP |

## Năm câu hỏi tự kiểm tra trước khi học driver

1. **Process và Thread** — Sau `fork()`, những tài nguyên nào được chia sẻ? Điều gì thay đổi khi gọi `exec()` thành công?
2. **Virtual Memory và MMU** — Vì sao hai tiến trình có thể dùng cùng một địa chỉ ảo nhưng đọc được dữ liệu khác nhau?
3. **File Descriptor và VFS** — Sau `dup()`, hai FD có dùng chung vị trí đọc file không?
4. **IPC và Synchronization** — Khi nào nên dùng pipe, khi nào nên dùng shared memory? Ai đồng bộ việc đọc và ghi?
5. **System Call** — Khi ứng dụng gọi `read()` trên một thiết bị, yêu cầu đi từ user space đến driver như thế nào?

<a id="networking"></a>

## Nhánh A · Linux Networking

> **Bài học chuyên sâu**: [Bài 17 · Nhánh A — Linux Networking (Junior → Senior)](../07-linux-networking/04-track-a-linux-networking/README.md) · **Chỉnh sửa trên draw.io**: [17-networking-packet-flow-fsm.drawio.svg](../07-linux-networking/04-track-a-linux-networking/diagrams/17-networking-packet-flow-fsm.drawio.svg)

![Bài 17 · Đường đi gói tin Netfilter & FSM Tự phục hồi](../07-linux-networking/04-track-a-linux-networking/diagrams/17-networking-packet-flow-fsm.drawio.svg)

### Junior · Viết ứng dụng và chẩn đoán kết nối

- [ ] **C/C++ systems programming** — Quản lý buffer, bộ nhớ và vòng đời file descriptor. Luyện RAII, `errno`, `EINTR`, `EAGAIN` và dọn tài nguyên khi lỗi. Kiểm tra số FD sau nhiều lần kết nối và ngắt kết nối.
- [ ] **Networking fundamentals** — Vẽ đường đi của gói tin trong cùng VLAN và qua router. Giải thích Ethernet, MAC, VLAN 802.1Q, bridge, ARP, IPv4/IPv6, NDP, subnet, gateway, routing, TCP/UDP, DHCP và DNS.
- [ ] **Socket programming** — Viết TCP echo client/server hoặc dịch vụ UDP. Luyện `getaddrinfo()`, byte order, timeout và xử lý lỗi. Với TCP, thử chia một thông điệp thành nhiều lần gửi và xử lý trường hợp chỉ đọc hoặc ghi được một phần.
- [ ] **Network diagnostics** — Dùng `ip`, `ss` và `tcpdump` để phân biệt lỗi đường truyền, địa chỉ, định tuyến, phân giải tên và dịch vụ chưa mở cổng.

| Câu hỏi khi gặp lỗi | Lệnh thực hành | Dấu hiệu cần kiểm tra |
|---|---|---|
| Cổng mạng có tín hiệu không? | `ip link` | Trạng thái quản trị UP và tín hiệu LOWER_UP trên cổng vật lý |
| Interface đã có IP phù hợp chưa? | `ip addr` | Địa chỉ, prefix và phạm vi |
| Gói tin sẽ đi qua đâu? | `ip route get <IP_đích>` | Interface, địa chỉ nguồn và gateway nếu có |
| Dịch vụ có lắng nghe đúng địa chỉ không? | `ss -lntup` | Giao thức, địa chỉ bind và cổng |
| Tên miền có phân giải được không? | `getent ahosts <tên_miền>` | So sánh địa chỉ trả về với IP dự kiến |
| Có gói đi và phản hồi không? | `tcpdump -ni <interface> port <cổng>` | Hướng truyền, thời điểm và phản hồi trên mạng lab |

### Mid-level · Theo dõi thay đổi và phục hồi

- [ ] **Linux networking APIs** — Học Netlink, `NETLINK_ROUTE`, rtnetlink, non-blocking I/O và `epoll`. Viết chương trình đọc trạng thái ban đầu, sau đó nhận sự kiện thêm, xóa hoặc thay đổi link, địa chỉ và route. Đối chiếu log với `ip monitor`.
- [ ] **Packet flow and recovery** — Học forwarding, Netfilter, nftables, conntrack, SNAT, DNAT và firewall. Dựng lab client–router–server bằng network namespace và veth. Thử mất link, đổi IP và mất route riêng rẽ. Sau khi khôi phục, xác nhận client gửi được dữ liệu và nhận đúng phản hồi.

### Senior · Thiết kế cơ chế xử lý lỗi

- [ ] **Network software design** — Thiết kế state machine cho dịch vụ mạng. Xác định khi nào chờ link, cấp lại địa chỉ, phân giải lại tên hoặc tạo lại socket. Đặt timeout, giới hạn retry và backoff. Dẫn dắt phân tích một sự cố bằng cách ghép log ứng dụng, sự kiện kernel và bản ghi gói tin theo thời gian. Viết báo cáo nguyên nhân và bài kiểm thử hồi quy.

### Học thêm

- [ ] **Advanced packet processing** — Chọn một hướng trong eBPF/XDP, traffic shaping với `tc` hoặc hardware offload. Đo độ trễ, thông lượng và tải CPU trước và sau thay đổi.

<a id="bsp"></a>

## Nhánh B · Embedded Linux BSP và board bring-up

> **Bài học chuyên sâu**: [Bài 18 · Nhánh B — Embedded Linux BSP & Board Bring-up (Junior → Senior)](../06-embedded-linux/04-track-b-embedded-linux-bsp/README.md) · **Chỉnh sửa trên draw.io**: [18-bsp-ethernet-bringup-flow.drawio.svg](../06-embedded-linux/04-track-b-embedded-linux-bsp/diagrams/18-bsp-ethernet-bringup-flow.drawio.svg)

![Bài 18 · Bring-up Ethernet & 10 Mốc First-Boot Board Mới](../06-embedded-linux/04-track-b-embedded-linux-bsp/diagrams/18-bsp-ethernet-bringup-flow.drawio.svg)

### Junior · Build và chẩn đoán boot trên board đã có hỗ trợ

- [ ] **Embedded C** — Đọc và sửa một đoạn mã trong bootloader, kernel hoặc driver. Theo dõi đường gọi hàm tới thao tác thanh ghi. Đối chiếu bit mask, bit shift và MMIO với datasheet.
- [ ] **Cross-compilation và firmware build** — Học toolchain, sysroot, `ARCH`, `CROSS_COMPILE`, Kconfig, defconfig và Kbuild. Dùng BSP có sẵn để build kernel, modules, DTB, rootfs và image khởi động được. Ghi lại phiên bản mã nguồn, cấu hình và lệnh build để có thể tái tạo image.
- [ ] **Linux boot troubleshooting** — Thu log từ UART serial console từ lúc cấp nguồn tới khi vào shell. Đánh dấu từng giai đoạn và chỉ ra bằng chứng cuối cùng cho thấy board đã đi tới đâu.

| Giai đoạn | Nội dung cần đối chiếu khi máy dừng |
|---|---|
| Bootloader | Nguồn boot, console UART, khởi tạo RAM, vị trí kernel và DTB |
| Kernel initialization | Boot arguments, console, DTB, driver khởi tạo cuối cùng và thông báo panic |
| Mount root filesystem | `root=`, phân vùng, driver lưu trữ và hỗ trợ filesystem |
| Userspace startup | PID 1, chương trình init, thư viện và log dịch vụ |

### Mid-level · Tích hợp driver và xác minh ngoại vi

- [ ] **Device Tree và driver integration** — Từ schematic và datasheet, xác định pinmux, clock, reset và IRQ. Đọc DT bindings, sửa DTS/DTSI, build DTB, xác nhận board nạp đúng DTB. Kiểm tra `compatible`, driver binding, `probe()` và deferred probe bằng log kernel và sysfs.
- [ ] **Peripheral bring-up** — Kiểm tra flash và phân vùng bằng MTD hoặc công cụ phù hợp với thiết bị. Với Ethernet, lần theo MAC → giao tiếp MII/RMII/RGMII → PHY → cổng mạng. Kiểm tra MDIO, địa chỉ PHY, reset, clock, link negotiation, switch, DSA và VLAN. Xác minh bằng `dmesg`, `ethtool`, bộ đếm lỗi và truyền dữ liệu hai chiều.

### Senior · Khởi động lần đầu trên phần cứng mới

- [ ] **New-board bring-up** — Lập kế hoạch first boot theo từng mốc nguồn, clock, reset, boot straps, UART, DDR, bootloader, kernel, rootfs và ngoại vi. Với mỗi mốc, ghi cách đo, kết quả mong đợi và bước khoanh vùng khi lỗi. Phối hợp với nhóm phần cứng để phân biệt lỗi board, bootloader và kernel. Kiểm tra lại qua nhiều lần khởi động nguội.

### Học thêm

- [ ] **C++ hardware tooling** — Viết công cụ userspace kiểm tra phiên bản firmware, thiết bị lưu trữ và Ethernet. Xuất kết quả đạt hoặc lỗi kèm log.
- [ ] **Specialized debugging and boot** — Thực hành JTAG, chẩn đoán DMA và cache coherency, hoặc tích hợp Secure Boot và cơ chế quay lại firmware hoạt động tốt khi cập nhật lỗi.

## Dự án kết hợp · Board Linux tự phục hồi kết nối Ethernet

> **Thiết kế chi tiết & Hướng dẫn lab**: [Bài 19 · Dự án kết hợp](../09-projects/01-capstone-freertos-bridge/README.md) · **Chỉnh sửa trên draw.io**: [19-capstone-self-healing-arch.drawio.svg](../09-projects/01-capstone-freertos-bridge/diagrams/19-capstone-self-healing-arch.drawio.svg)

![Bài 19 · Kiến trúc Dự án Board Linux Tự phục hồi Ethernet](../09-projects/01-capstone-freertos-bridge/diagrams/19-capstone-self-healing-arch.drawio.svg)

Dùng board đã có BSP và cổng Ethernet. Nếu chưa có phần cứng, có thể làm phần ứng dụng với network namespace trên PC. Phần kiểm tra điện, PHY và khởi động board mới cần thực hành trên phần cứng.

1. Build image, lưu log UART và xác nhận driver Ethernet nhận đúng PHY.
2. Viết dịch vụ C/C++ dùng Netlink và epoll để theo dõi link, IP và route. Gửi thông điệp có số thứ tự tới TCP echo server trong mạng lab.
3. Lần lượt rút cáp, đổi IP, xóa route trong lab và dừng server. Ghi thời điểm phát hiện lỗi, trạng thái ứng dụng và bằng chứng từ hệ thống.
4. Khôi phục từng điều kiện. Kiểm tra dịch vụ tự kết nối lại, nhận đúng thông điệp phản hồi và không tăng số FD sau nhiều chu kỳ.

**Sản phẩm để trình bày khi phỏng vấn** gồm mã nguồn, hướng dẫn build, bản thay đổi Device Tree nếu có, log boot và bảng kết quả từng tình huống lỗi. Dự án trên board có sẵn giúp luyện kỹ năng Junior và Mid-level. Kinh nghiệm dẫn dắt first boot trên board mới cần được đánh giá riêng.
