# 09.01 · Chuyển đổi từ MCU/FreeRTOS sang Linux, 5 Câu hỏi cốt lõi & Dự án kết hợp

[Trang chính](../../README.md) · [Đồ án](../README.md) · [Lộ trình](../../ROADMAP.md) · [09.02 →](../02-do-an-tong-hop/README.md)

> Mã đối chiếu **B19**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Thời hạn, giám sát và đồ án (bài [04](../../01-computer-os-fundamentals/02-linux-va-rtos/README.md), [20](../../04-kernel-internals/05-real-time-linux/README.md), [29](../../08-system-administration/07-observability/README.md), [40](../02-do-an-tong-hop/README.md)). **Trọng tâm thực hành** · Phân việc giữa MCU và Linux.

## Linux vẫn gửi heartbeat thì cảm biến có chắc hoạt động?

Luồng mạng có thể chạy khi luồng lấy mẫu đã kẹt. Cho mỗi mẫu một số thứ tự. Nếu ba heartbeat liên tiếp vẫn báo mẫu 42 dù mỗi chu kỳ cần mẫu mới, hãy kiểm tra tuổi mẫu và đường truyền từ MCU trước khi báo hệ thống khỏe.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Bài tổng kết nối liền nền tảng MCU/FreeRTOS với Embedded Linux. Bạn sẽ (1) tháo gỡ 15 điểm khác biệt bản chất giữa FreeRTOS và Linux cùng các "thói quen MCU" dễ gây bug chết người, (2) trả lời thấu đáo 5 câu hỏi bản lề trước khi bước vào viết driver, và (3) thiết kế trọn vẹn **Dự án kết hợp: Board Linux tự phục hồi kết nối Ethernet** (gộp Nhánh A + Nhánh B) để đóng gói thành sản phẩm phỏng vấn.

---

## Sơ đồ trực quan: Kiến trúc Dự án Kết hợp: Board Linux Tự phục hồi Kết nối Ethernet

![Kiến trúc Dự án Kết hợp: Board Linux Tự phục hồi Kết nối Ethernet](diagrams/19-capstone-self-healing-arch.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/19-capstone-self-healing-arch.drawio.svg`](diagrams/19-capstone-self-healing-arch.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Khối trên trái (Target Board / Client Netns)**: Gom toàn bộ kiến thức 2 nhánh vào **1 vòng `epoll_wait()` duy nhất** quản lý đồng thời 4 nguồn FD (`NETLINK_ROUTE`, TCP Non-blocking socket, `timerfd`, `signalfd`) điều khiển State Machine 6 trạng thái, nằm trên nền tảng BSP/Driver Ethernet đã kiểm chứng qua UART và `ethtool`.
- **Khối trên phải (Mạng Lab & TCP Echo Server)**: Chạy được trên board thật lẫn PC lab (`ip netns` + `veth`), trao đổi gói tin có số thứ tự `seq_num` kèm `tcpdump` và `ip monitor` làm bằng chứng đối chiếu.
- **Hàng dưới (4 kịch bản Fault-Injection)**: Rút cáp · Đổi IP · Xóa Route · Dừng Server — xác minh daemon tự phát hiện, tự phục hồi đúng chuỗi `seq_num` và giữ nguyên số FD trong `/proc/<PID>/fd` (0 rò rỉ).

---
## 1. Đối chiếu chuyên sâu FreeRTOS ↔ Linux (15 Cặp cốt lõi)

### Bảng đối chiếu đầy đủ & Bản chất khác biệt

| # | FreeRTOS (MCU) | Linux (OS có MMU) | Khác biệt bản chất cần nắm |
|---|---|---|---|
| 1 | **Task** | **Thread** (trong Process) | FreeRTOS: mọi Task chung 1 không gian địa chỉ vật lý phẳng. Linux: Thread chung địa chỉ trong 1 Process, nhưng **các Process cô lập tuyệt đối** nhờ MMU. |
| 2 | **TCB** | **`task_struct`** | Kernel Linux không phân biệt rạch ròi Process/Thread ở tầng lập lịch: cả hai đều là một `task_struct` (Thread chỉ là `task_struct` dùng chung `mm_struct`, FD table...). |
| 3 | `xTaskCreate()` | `pthread_create()` | FreeRTOS cấp stack cố định (vài trăm byte–vài KB). Linux mặc định cấp stack ảo lớn (~8MB, demand-paged), tạo qua syscall `clone()`. |
| 4 | `vTaskDelete(NULL)` | `pthread_exit()` | Thread Linux kết thúc vẫn giữ lại trạng thái thoát (zombie thread) cho tới khi có thread gọi `pthread_join()` (trừ khi đã `pthread_detach()`). |
| 5 | **Queue** | **POSIX Message Queue** (`mq_*`) / Pipe | FreeRTOS Queue copy thẳng trong RAM nội bộ 1 ứng dụng. Linux MQ là **IPC xuyên Process**, có độ ưu tiên message và dùng được với `epoll` (trên Linux). |
| 6 | **Semaphore** | **POSIX Semaphore** (`sem_t`) | Linux hỗ trợ cả unnamed (trong process / shared memory) lẫn named (`/dev/shm/sem.*`) xuyên process. |
| 7 | **Mutex** | **Pthread Mutex** (`pthread_mutex_t`) | FreeRTOS Mutex mặc định có Priority Inheritance (PI). Pthread Mutex **KHÔNG bật PI mặc định** — muốn có phải cấu hình `PTHREAD_PRIO_INHERIT`! |
| 8 | **Task Notification** | **`eventfd`** | Cả hai đều báo sự kiện siêu nhẹ bằng bộ đếm (counter); ưu thế của `eventfd` là nó là một **FD**, tích hợp thẳng vào vòng `epoll` chung với socket/timer! |
| 9 | **Software Timer** | **POSIX Timer / `timerfd`** | `timerfd` biểu diễn timer dưới dạng FD dùng `CLOCK_MONOTONIC`, tránh hoàn toàn rắc rối của signal handler bất đồng bộ. |
| 10 | **Scheduler** | **Linux Scheduler** (CFS/EEVDF, RT) | FreeRTOS ưu tiên cứng tuyệt đối (fixed-priority preemptive). Linux mặc định là **time-sharing công bằng** (`SCHED_OTHER`), chỉ hành xử gần RT khi dùng `SCHED_FIFO`/`SCHED_RR` (+ `PREEMPT_RT`). |
| 11 | **Critical Section** | **Mutex / Spinlock / Atomic** | FreeRTOS dùng `taskENTER_CRITICAL()` tắt ngắt cục bộ. Userspace Linux **không thể tắt ngắt CPU** (chỉ dùng mutex/atomic); ngay trong Kernel SMP, tắt ngắt 1 core không chặn được core khác nên phải dùng `spin_lock_irqsave()`. |
| 12 | **ISR** | **Kernel Interrupt Handler** | Userspace không viết ISR! Ngắt nằm trong Kernel, tách thành **Top Half** (nhanh, không ngủ) và **Bottom Half** (SoftIRQ / Threaded IRQ / Workqueue). |
| 13 | **MPU** | **MMU** | MPU chỉ bảo vệ vài vùng địa chỉ vật lý cố định. MMU vừa bảo vệ quyền truy cập vừa **ánh xạ địa chỉ ảo → vật lý**, cho phép Demand Paging, Copy-on-Write, Shared Library. |
| 14 | **HAL** | **Device Driver & Subsystems** | HAL chỉ là thư viện C gói thanh ghi. Linux Driver phải tuân thủ mô hình Bus/Device/Driver, Subsystem (`gpio`, `i2c`, `netdev`), đa tiến trình truy cập đồng thời. |
| 15 | **BSP** | **Linux BSP** | Không chỉ là startup file + linker script, mà là cả hệ sinh thái: Bootloader + Kernel + Device Tree + RootFS + Toolchain + Build system (Yocto/Buildroot). |

### Ví dụ minh họa (Chuyển đổi 2 mẫu quen thuộc từ FreeRTOS sang Linux)
```c
// 1. Bật Priority Inheritance trên Pthread Mutex (FreeRTOS bật sẵn, Linux PHẢI bật thủ công!)
pthread_mutexattr_t attr;
pthread_mutex_t lock;
pthread_mutexattr_init(&attr);
pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);
pthread_mutex_init(&lock, &attr);
pthread_mutexattr_destroy(&attr);

// 2. Thay Task Notification + Software Timer bằng eventfd + timerfd trong 1 vòng epoll
#include <sys/eventfd.h>
#include <sys/timerfd.h>

int ev_fd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC); // Tương đương Task Notification (64-bit counter)
int tm_fd = timerfd_create(CLOCK_MONOTONIC, TFD_NONBLOCK | TFD_CLOEXEC);
struct itimerspec its = { .it_interval = {1, 0}, .it_value = {1, 0} }; // Chu kỳ 1s
timerfd_settime(tm_fd, 0, &its, NULL);
// Đưa cả ev_fd và tm_fd vào epoll_ctl() — đồng bộ sạch sẽ, không cần signal handler!
```

### 5 "Thói quen MCU" dễ gây bug chết người trên Linux
1. **Busy-wait `while (!flag);` không atomic/barrier**: Tốn 100% CPU core, bị compiler tối ưu thành vòng lặp vô tận, và gây starvation. → *Cách Linux*: dùng `epoll`, condition variable, `eventfd` hoặc `std::atomic`.
2. **Cố truy cập địa chỉ thanh ghi vật lý trực tiếp trong `main()`**: Gây ngay `Segmentation Fault` vì địa chỉ user space là địa chỉ ảo. → *Cách Linux*: qua Device Driver (`/dev`, `/sys`, `ioctl`, `libgpiod`).
3. **Truyền con trỏ `struct*` qua IPC giữa 2 tiến trình**: Địa chỉ ảo của Process A hoàn toàn vô nghĩa trong Process B! → *Cách Linux*: serialize dữ liệu hoặc dùng offset trong Shared Memory.
4. **Cấp phát mảng buffer lớn trên Stack (hoặc quên stack overflow thread)**: Hoặc ngược lại, nhầm lẫn đặt biến global làm state chung giữa các process đã `fork()` (mỗi process có bản sao riêng nhờ CoW!).
5. **Tưởng đặt thread ưu tiên cao trên Linux là có Hard Real-Time**: Thiếu `PREEMPT_RT`, thiếu `mlockall()` (gặp Page Fault bất ngờ) hoặc gọi `malloc()`/`printf()` trong RT loop sẽ gây spike latency hàng chục millisecond.

---

## 2. Giải đáp đào sâu 5 câu hỏi tự kiểm tra trước khi học Driver

### Câu 1 · Process & Thread: Sau `fork()` chia sẻ gì, sau `exec()` đổi gì?
- **Sau `fork()`**:
  - *Tạo mới (riêng biệt)*: PID mới, `task_struct` mới, bảng phân trang (Page Table) riêng, pending signals xóa sạch, bộ đếm thời gian CPU reset.
  - *Chia sẻ ban đầu*: Các trang nhớ RAM (Text, Data, Heap, Stack) được đánh dấu **Read-Only + Copy-on-Write (CoW)** — chỉ khi một bên *ghi* mới xảy ra Page Fault để nhân bản trang nhớ đó. Ngoài ra, cha và con **dùng chung Open File Descriptions** (nên chia sẻ file offset!), `cwd`, `umask`, signal dispositions.
- **Sau `exec()` thành công**:
  - *Thay thế hoàn toàn*: Toàn bộ không gian địa chỉ ảo (Text, Data, BSS, Heap, Stack) được nạp mới từ file ELF; các signal handler tự cài đặt bị reset về `SIG_DFL` (vì địa chỉ hàm cũ không còn tồn tại).
  - *Giữ nguyên*: **PID**, PPID, UID/GID, `cwd`, và các **File Descriptor KHÔNG gắn cờ `FD_CLOEXEC`** (nhờ đó Shell mới chuyển hướng `stdin`/`stdout` trước khi `exec()` lệnh con!).
```c
// Minh họa: luôn gắn O_CLOEXEC/SOCK_CLOEXEC để tránh rò rỉ FD sang tiến trình con sau exec()
int secret_fd = open("/etc/device.key", O_RDONLY | O_CLOEXEC); // Tự đóng khi exec()
pid_t pid = fork();
if (pid == 0) {
    // Sau fork(): con vẫn thấy secret_fd (chia sẻ Open File Description với cha)
    execl("/bin/echo", "echo", "hello", NULL); // Thành công → secret_fd tự đóng, PID giữ nguyên
    _exit(127); // Dùng _exit() chứ KHÔNG dùng exit() để tránh flush nhầm stdio buffer của cha!
}
```

### Câu 2 · Virtual Memory & MMU: Vì sao cùng địa chỉ ảo nhưng dữ liệu khác nhau?
```text
Process A (CR3/TTBR0 = PT_A)               Process B (CR3/TTBR0 = PT_B)
  VA 0x00401000 ──► [MMU + PT_A] ──► PA 0x8200_1000 (chứa 42)
  VA 0x00401000 ──► [MMU + PT_B] ──► PA 0x8900_5000 (chứa 99)
```
Mỗi tiến trình có một **Page Table** độc lập (trỏ bởi thanh ghi `TTBR0` trên ARM / `CR3` trên x86). Khi Context Switch, kernel nạp Page Table của tiến trình mới vào MMU (kèm ASID để tránh phải xóa sạch TLB). Nhờ đó, cùng địa chỉ ảo `0x00401000` được MMU dịch ra hai khung trang vật lý (Physical Frame) hoàn toàn khác nhau — vừa đơn giản hóa linker/loader, vừa cô lập lỗi bộ nhớ giữa các tiến trình.

### Câu 3 · File Descriptor & VFS: Sau `dup()` hai FD có dùng chung vị trí đọc file không?
**CÓ!** Để không bao giờ nhầm, hãy nhớ kiến trúc 3 tầng của VFS:

```text
[Per-process FD Table]       [Kernel Open File Description]       [VFS Inode]
  fd 3 (FD_CLOEXEC riêng) ──┐
                            ├──► struct file (f_pos = 128,   ──► struct inode
  fd 4 (do dup(3) tạo)   ──┘      f_flags = O_RDWR|O_NONBLOCK)   (metadata, size, data blocks)

  fd 5 (do open() lần 2) ──────► struct file MỚI (f_pos = 0) ──► (cùng struct inode trên)
```
- `dup()`/`dup2()` tạo một FD mới trỏ tới **cùng một `struct file` (Open File Description)** → dùng chung **file offset (`f_pos`)** và **file status flags** (`O_NONBLOCK`, `O_APPEND`), chỉ riêng cờ `FD_CLOEXEC`. Nếu `read(fd3, buf, 100)`, thì `fd4` sẽ đọc tiếp từ byte thứ 100.
- Ngược lại, gọi `open()` 2 lần trên cùng một đường dẫn file sẽ tạo **2 `struct file` riêng biệt** → hai vị trí đọc độc lập, chỉ trỏ chung tới cùng `struct inode`.
```c
int fd3 = open("sample.txt", O_RDONLY);   // giả sử nội dung "ABCDEFGH"
int fd4 = dup(fd3);                       // cùng struct file → cùng f_pos
int fd5 = open("sample.txt", O_RDONLY);   // struct file mới → f_pos = 0 độc lập
char b3[3] = {0}, b4[3] = {0}, b5[3] = {0};
read(fd3, b3, 2); // b3 = "AB", f_pos của (fd3, fd4) nhảy lên 2
read(fd4, b4, 2); // b4 = "CD" (đọc tiếp!)
read(fd5, b5, 2); // b5 = "AB" (độc lập!)
```

### Câu 4 · IPC & Synchronization: Khi nào dùng Pipe, khi nào dùng Shared Memory? Ai đồng bộ?
| Tiêu chí | Pipe (Anonymous / FIFO) | Shared Memory (`shm_open` + `mmap`) |
|---|---|---|
| **Cơ chế truyền** | Copy 2 lần (User A → Kernel Pipe Buffer → User B) | **Zero-copy**: 2 Process ánh xạ chung 1 khung RAM vật lý |
| **Đồng bộ đọc/ghi** | **Kernel tự đồng bộ**: Pipe đầy thì `write()` block, rỗng thì `read()` block; ghi ≤ `PIPE_BUF` (4KB) là atomic | **Kernel KHÔNG đồng bộ!** Hai tiến trình đọc/ghi đồng thời sẽ gây Data Race/hỏng dữ liệu |
| **Ai phải đồng bộ?** | Hệ điều hành lo sẵn | **Lập trình viên tự lo** bằng POSIX Semaphore, `pthread_mutex` có `PTHREAD_PROCESS_SHARED`, `eventfd`, hoặc Lock-free Ring Buffer (C11/C++11 Atomics + Memory Ordering) |
| **Khi nào chọn?** | Dữ liệu stream nhỏ/trung bình, lệnh điều khiển, pipeline, ưu tiên đơn giản & an toàn | Băng thông cực lớn / độ trễ cực thấp (frame camera, mẫu ADC tốc độ cao, gói telemetry dung lượng lớn) |

```c
// Mẫu chuẩn đồng bộ Shared Memory giữa 2 tiến trình (Producer ↔ Consumer)
struct SharedFrame {
    sem_t ready;        // Khởi tạo với sem_init(&shm->ready, /*pshared=*/1, 0)
    uint32_t seq;
    uint8_t  data[4096];
};
// Producer ghi data + seq → sem_post(&shm->ready); Consumer chờ sem_wait(&shm->ready) → đọc.
```

### Câu 5 · System Call: Hành trình của `read()` trên Character Device xuống Driver
```text
[User Space - EL0]
  1. App gọi read(fd, user_buf, 64) → wrapper trong glibc nạp syscall number (__NR_read)
     và tham số vào thanh ghi, rồi thực thi lệnh bẫy phần cứng: `svc #0` (ARM64) / `syscall` (x86_64).
──────────────────────────────────────── Privilege Boundary ────────────────────────────────────────
[Kernel Space - EL1]
  2. CPU chuyển sang Kernel Mode, nhảy vào vector exception → lưu ngữ cảnh thanh ghi (pt_regs)
     → tra `sys_call_table[__NR_read]` → gọi `ksys_read()`.
  3. Tầng VFS dùng `fd` tra bảng FD của `current` (`task_struct`) → lấy `struct file *filp`.
  4. Kiểm tra quyền đọc (`FMODE_READ`), rồi gọi con trỏ hàm `filp->f_op->read(filp, user_buf, 64, &pos)`.
  5. Hàm `mydev_read()` trong Character Driver thực thi:
     - Nếu chưa có dữ liệu (và không có `O_NONBLOCK`): đưa tiến trình đi ngủ trên **Wait Queue**
       (`wait_event_interruptible()`) cho đến khi ISR/Bottom Half đánh thức (`wake_up_interruptible()`).
     - Copy dữ liệu an toàn từ buffer kernel sang `user_buf` bằng **`copy_to_user()`** (kiểm tra
       quyền địa chỉ user, xử lý Page Fault nếu trang user chưa nạp, KHÔNG được dùng `memcpy`!).
  6. Trả về số byte đọc được (hoặc mã âm `-EAGAIN`/`-ERESTARTSYS`) → phục hồi thanh ghi →
     `eret` / `sysret` quay lại User Space (glibc chuyển mã âm thành `-1` và gán `errno`).
```

---

## 3. Dự án kết hợp · Board Linux tự phục hồi kết nối Ethernet

### 3.1 Kiến trúc tổng thể
Dự án gom toàn bộ kỹ năng cốt lõi của **Nhánh A (Linux Networking)** và **Nhánh B (Embedded Linux BSP)** vào một hệ thống hoàn chỉnh:

```text
┌───────────────────────────── Target Board / ns_client ──────────────────────────────┐
│ [Hardware/BSP]  MAC ◄─RGMII/MDIO─► PHY ◄─RJ45─► (hoặc veth trong ip netns lab)      │
│                    │  (DTS + Driver + dmesg + ethtool)                              │
│                    ▼                                                                │
│ [Linux Kernel]  Netdev (eth0) ──► TCP/IP Stack ──► rtnetlink (NETLINK_ROUTE)        │
│                                      │                        │                     │
│ ─────────────────────────────────────┼────────────────────────┼──────────────────── │
│ [Userspace C/C++ Daemon]       TCP Socket FD           Netlink FD    timerfd        │
│                                      └───────────┬────────────┘        │            │
│                                                  ▼                     ▼            │
│                                            [Single epoll Event Loop]                │
│                                                        │                            │
│                    FSM: WAIT_LINK → WAIT_ADDR → RESOLVE → CONNECTING → CONNECTED    │
│                                                              │           ▲          │
│                                                              ▼           │          │
│                                                           [BACKOFF] ─────┘          │
│  Framing: [4B len][4B seq_num][payload] ──(TCP)──► [TCP Echo Server (ns_server)]    │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

- **Quy ước gói tin**: `[uint32_t length (BE)][uint32_t seq_num (BE)][payload]`. Mỗi 1 giây khi ở trạng thái `CONNECTED`, client gửi 1 gói tăng dần `seq_num` và xác minh server echo về **đúng `seq_num` và payload**.
- **Quản lý tài nguyên**: Dùng RAII `UniqueFd` cho TCP socket, Netlink socket, `timerfd`, `epoll_fd`. Mọi lần đóng/mở lại socket phải đảm bảo tổng số FD không đổi.

#### Khung cốt lõi của Daemon (FSM + `epoll` hợp nhất 3 nguồn sự kiện)
```cpp
enum class State { WAIT_LINK, WAIT_ADDR, RESOLVE, CONNECTING, CONNECTED, BACKOFF };

struct NetDaemon {
    State state = State::WAIT_LINK;
    UniqueFd ep_fd, nl_fd, tm_fd, sock_fd;
    bool link_up = false, has_addr = false, has_route = false;
    uint32_t seq = 0, retry = 0;

    void close_tcp_and_transition(State next) {
        if (sock_fd) { epoll_ctl(ep_fd.get(), EPOLL_CTL_DEL, sock_fd.get(), nullptr); sock_fd.reset(); }
        state = next;
    }

    void on_netlink_change() {
        // Cập nhật link_up / has_addr / has_route từ rtnetlink
        if (!link_up) { close_tcp_and_transition(State::WAIT_LINK); return; }
        if (!has_addr || !has_route) { close_tcp_and_transition(State::WAIT_ADDR); return; }
        // Nếu đang chờ mạng hoặc đang backoff → kích hoạt reconnect ngay, không chờ hết timer!
        if (state == State::WAIT_LINK || state == State::WAIT_ADDR || state == State::BACKOFF) {
            retry = 0;
            start_connect_nonblocking(); // chuyển RESOLVE → CONNECTING, gắn EPOLLOUT
        }
    }

    void run_loop() {
        epoll_event evs[8];
        while (running) {
            int n = epoll_wait(ep_fd.get(), evs, 8, -1);
            if (n < 0 && errno == EINTR) continue;
            for (int i = 0; i < n; ++i) {
                int fd = evs[i].data.fd;
                if (fd == nl_fd.get())        { drain_netlink_messages(); on_netlink_change(); }
                else if (fd == tm_fd.get())   { drain_timerfd(); on_timer_tick(); } // backoff / ping / timeout
                else if (fd == sock_fd.get()) { on_tcp_io(evs[i].events); }
            }
        }
    }
};
```

### 3.2 Dựng môi trường thực hành

#### Phương án A · Trên PC Linux (chưa có board phần cứng)
Tận dụng ngay mô hình 3 namespace `ns_cli — ns_rtr — ns_srv` ở **Bài 17 (Mục 6)** và bổ sung thêm công cụ giả lập mạng xấu nếu muốn:
```bash
# Chạy TCP Echo Server trong ns_srv
ip netns exec ns_srv ./tcp_echo_server 0.0.0.0 9000

# Chạy Netlink Monitor đối chiếu song song
ip netns exec ns_cli ip monitor link addr route

# Chạy Daemon tự phục hồi trong ns_cli (ghi log có timestamp monotonic + UTC)
ip netns exec ns_cli ./net_resilient_client --iface v_c --host 10.10.2.20 --port 9000

# (Tùy chọn) Giả lập đường truyền nhiễu/delay bằng tc netem trên router
ip netns exec ns_rtr tc qdisc add dev v_rs root netem delay 50ms loss 2%
```

#### Phương án B · Trên Board thật (BeagleBone / Raspberry Pi / i.MX6 / Allwinner...)
Hoàn thành thêm 4 bước BSP trước khi chạy ứng dụng:
1. Build image từ BSP (Buildroot/Yocto hoặc kernel/DTB rời), lưu `build-manifest.txt`.
2. Thu full **UART boot log** từ Bootloader → Kernel → Mount RootFS → Login shell.
3. Xác minh Ethernet bring-up: `dmesg | grep -iE "phy|mdio|eth"` thấy đúng PHY driver, `ethtool eth0` báo `Link detected: yes`, `ethtool -S eth0` không có lỗi CRC.
4. Kết nối board vào router/PC lab chạy `tcp_echo_server` và bắt gói song song bằng `tcpdump -ni eth0 -w lab.pcap`.

### 3.3 Kịch bản Fault-Injection (4 tình huống) & Bảng thu thập bằng chứng

Chạy tuần tự từng tình huống, giữ lỗi 10–15 giây rồi khôi phục, ghi lại bảng bằng chứng thực tế:

| # | Tình huống bơm lỗi | Lệnh / Thao tác | Bằng chứng hệ thống & FSM kỳ vọng | Hành vi sau khôi phục |
|---|---|---|---|---|
| **1** | **Rút cáp / Mất link** | Rút RJ45 trên board (hoặc `ip -n ns_rtr link set v_rc down`) | Netlink báo `RTM_NEWLINK` mất `IFF_LOWER_UP`; daemon lập tức đóng socket → chuyển `WAIT_LINK` (< 100ms). | Cắm cáp/`set up` → `WAIT_LINK` → `WAIT_ADDR` → `CONNECTED`; `seq_num` chạy tiếp, nhận đúng echo. |
| **2** | **Đổi IP** | `ip addr del <old>` rồi `ip addr add <new>` (hoặc DHCP renew IP mới) | Netlink báo `RTM_DELADDR` → socket cũ hỏng/đóng → chuyển `WAIT_ADDR`. | Nhận `RTM_NEWADDR` → tự tạo socket mới gắn IP mới → kết nối lại thành công. |
| **3** | **Xóa route** | `ip route del default` (hoặc xóa route tới subnet server) | Netlink báo `RTM_DELROUTE` (hoặc `send`/`connect` lỗi `ENETUNREACH`) → chuyển `WAIT_ADDR` / `BACKOFF`. | Thêm lại `default via <GW>` → Netlink `RTM_NEWROUTE` kích hoạt reconnect ngay, không chờ hết backoff. |
| **4** | **Dừng TCP server** | `kill` tiến trình `tcp_echo_server` (test cả `SIGTERM` đóng êm lẫn `SIGKILL` / `nft` drop gói để test timeout!) | `recv()` trả `0` (hoặc heartbeat timeout / `ECONNREFUSED`) → chuyển `BACKOFF` (exponential + jitter, không spam CPU). | Khởi động lại server → daemon tự kết nối lại ở chu kỳ backoff kế tiếp, không cần thao tác thủ công. |

**Tiêu chí PASS bắt buộc sau 20+ chu kỳ fault-injection**:
- Số FD trong `/proc/$(pidof net_resilient_client)/fd` **không tăng** (đúng bằng hằng số cố định: stdin/out/err + epoll + netlink + timerfd + 0 hoặc 1 tcp socket).
- Không có memory leak / UB khi chạy bản build bật `-fsanitize=address,undefined` (ASan/UBSan).
- 100% gói sau khi hồi phục có đúng `seq_num`, không dính lỗi dính gói/vỡ frame TCP.

### 3.4 Đóng gói Portfolio & Trình bày Phỏng vấn
Tổ chức một repository Git sạch sẽ, có thể demo chạy lại trong 5 phút:
```text
embedded-linux-resilient-eth/
├── README.md                 # Kiến trúc, sơ đồ FSM, hướng dẫn build & chạy 1 lệnh
├── src/                      # Mã nguồn C/C++ (UniqueFd, netlink, epoll, fsm, framing, server)
├── bsp/
│   ├── dts/                  # Patch/diff Device Tree (nếu có chỉnh sửa PHY/pinmux)
│   ├── build-manifest.txt    # Commit SHA, toolchain, defconfig để tái tạo image
│   └── uart-boot.log         # Log UART đã chú thích 4 giai đoạn boot
├── scripts/
│   ├── setup_netns_lab.sh    # Dựng lab client-router-server tự động
│   └── run_fault_tests.sh    # Chạy 4 kịch bản fault + kiểm tra FD leak tự động
└── docs/
    ├── test-matrix.md        # Bảng kết quả 4 tình huống + timestamp tương quan app/kernel/pcap
    └── rca-example.md        # 1 báo cáo RCA mẫu cho sự cố thực tế bạn đã debug trong lúc làm lab
```
> **Lưu ý khi phỏng vấn**: Dự án trên board có sẵn (hoặc `netns` lab) chứng minh rất mạnh năng lực **Junior & Mid-level** (code hệ thống sạch, hiểu kernel/network sâu, tư duy test bài bản). Hãy trình bày trung thực phạm vi bạn đã làm — còn kinh nghiệm **Senior** (dẫn dắt first-boot trên board phần cứng Rev A mới toanh hay thiết kế kiến trúc hệ thống quy mô lớn) luôn được đánh giá riêng qua trải nghiệm dự án thực tế.

---

## Kinh nghiệm nâng cao & Đào sâu

Khi bước từ lập trình MCU lên thiết kế kiến trúc sản phẩm thực tế, câu hỏi quan trọng của kỹ sư Senior không phải "Linux hay FreeRTOS tốt hơn?", mà là **đặt đúng việc vào đúng tầng**:

- **MCU + FreeRTOS thắng thế** khi yêu cầu: tiêu thụ điện mức micro-amp (pin nhiều năm), thời gian boot < 50ms, Hard Real-Time mức microsecond (điều khiển động cơ FOC, PWM chính xác), chi phí BOM thấp.
- **Embedded Linux thắng thế** khi yêu cầu: kết nối mạng phức tạp (TCP/IP, TLS, VPN, firewall, Wi-Fi/LTE), bảo mật & OTA dài hạn, lưu trữ lớn, đa tiến trình cô lập lỗi, hệ sinh thái phần mềm phong phú.
- **Kiến trúc lai (Heterogeneous AMP SoC — ví dụ Cortex-A chạy Linux + Cortex-M chạy FreeRTOS trên cùng một chip như i.MX8M, STM32MP1, TI AM62x)**: Cortex-M xử lý điều khiển thời gian thực/đọc cảm biến tốc độ cao, còn Cortex-A chạy Linux quản lý mạng, UI, OTA; hai lõi trao đổi qua **Remoteproc + Shared Memory + RPMsg** — đây chính là nơi kiến thức cả FreeRTOS lẫn Embedded Linux của bạn hội tụ tối đa giá trị!

---

## Tự kiểm tra nhanh

1. Nếu một ứng dụng đa luồng trên Linux dùng `pthread_mutex_t` giữa thread ưu tiên thấp và thread ưu tiên cao, liệu nó có tự chống **Priority Inversion** như Mutex của FreeRTOS không? Cần cấu hình thêm gì?
2. Bạn mở file `/tmp/data.bin` được `fd1`, sau đó gọi `fd2 = dup(fd1)`, rồi gọi `fd3 = open("/tmp/data.bin", O_RDONLY)`. Nếu tiến trình đọc 50 byte từ `fd1`, vị trí đọc hiện tại của `fd2` và `fd3` lần lượt là bao nhiêu?
3. Vì sao trong driver `read()`, ta bắt buộc dùng `copy_to_user()` thay vì `memcpy()` dù con trỏ `user_buf` nằm trong không gian địa chỉ của tiến trình đang gọi syscall?
4. Trong Dự án kết hợp, điều gì xảy ra nếu daemon đang ở trạng thái `BACKOFF` (hẹn 30 giây sau mới thử lại), nhưng ngay ở giây thứ 2 Netlink báo route mặc định vừa được khôi phục? Thiết kế FSM của bạn nên phản ứng thế nào?
5. Khi chạy kịch bản dừng server bằng cách **drop gói trên router bằng `nftables`** (thay vì `kill` server gửi `FIN`/`RST`), vì sao `recv()` không trả về `0` ngay lập tức, và cơ chế nào trong daemon giúp phát hiện kết nối đã chết?

---

[Trang chính](../../README.md) · [Đồ án](../README.md) · [Lộ trình](../../ROADMAP.md) · [09.02 →](../02-do-an-tong-hop/README.md)
