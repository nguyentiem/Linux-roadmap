# 04.01 · Linux Kernel Architecture

[Trang chính](../../README.md) · [Cơ chế bên trong kernel](../README.md) · [Lộ trình](../../ROADMAP.md) · [04.02 →](../02-quan-ly-bo-nho/README.md)

> Mã đối chiếu **B12**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Kiến trúc nhân và ngắt (bài [03](../../01-computer-os-fundamentals/03-kien-truc-linux/README.md), [16](../../03-system-programming/02-system-call/README.md), [23](../08-driver-va-io/README.md)). **Trọng tâm thực hành** · Phân biệt ngữ cảnh thực thi.

## Vì sao không chờ mutex trong hard IRQ?

Handler ngắt cứng không ở ngữ cảnh cho phép ngủ. Nếu thiết bị cần giao dịch có thể ngủ, handler có thể ghi nhận sự kiện rồi giao cho workqueue thông thường. Khi rà mã, tìm nơi thao tác chờ thực sự diễn ra.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu kiến trúc nội tại của Linux Kernel (Monolithic + LKM, User/Kernel transition), các ngữ cảnh thực thi (Process vs Interrupt Context), cơ chế xử lý ngắt 2 tầng (Top/Bottom Half), đồng bộ hóa (Spinlock/Mutex/RCU), cấp phát bộ nhớ kernel và kỹ năng đọc log Panic/Oops.
> **Liên hệ MCU/FreeRTOS**: Trên MCU, code ứng dụng và driver chạy chung một không gian địa chỉ phẳng (privileged mode) không có ranh giới cứng; trên Linux, phần cứng bảo vệ nghiêm ngặt User/Kernel Mode qua MMU và CPU Privilege Levels, đồng thời quy tắc "không được sleep trong ISR" nghiêm khắc hơn nhiều vì chỉ 1 lỗi nhỏ trong kernel sẽ làm sập toàn hệ thống (Kernel Panic).

---

## Sơ đồ trực quan: Luồng xử lý Ngắt Kernel (Top Half → Bottom Half) & Interrupt vs Process Context

![Luồng xử lý Ngắt Kernel (Top Half → Bottom Half) & Interrupt vs Process Context](diagrams/12-kernel-interrupt-bottomhalf.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/12-kernel-interrupt-bottomhalf.drawio.svg`](diagrams/12-kernel-interrupt-bottomhalf.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên màu đỏ (Interrupt / Atomic Context)**: Hardware IRQ kích hoạt **Top Half (HardIRQ)** và **SoftIRQ**. Ở vùng này không có `task_struct` đại diện nên **tuyệt đối cấm sleep** — chỉ được dùng `spin_lock_irqsave()`, `atomic_t`, `GFP_ATOMIC` và nhanh chóng bàn giao việc nặng xuống dưới.
- **Nửa dưới màu xanh (Process Context)**: **Threaded IRQ**, **Workqueue (`kworker`)** và lời gọi Syscall chạy trong ngữ cảnh tiến trình thực thụ nên **được phép sleep**, dùng `mutex_lock()`, `GFP_KERNEL`, truy cập bus I2C/SPI và chờ trên Wait Queue.

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. Monolithic Kernel, System Call Interface, Kernel Mode & User Mode

### Định nghĩa & Cơ chế
- **Monolithic Kernel vs Microkernel**:
  - **Microkernel** (QNX, seL4): Chỉ giữ scheduler, IPC cơ bản trong kernel; driver, filesystem, network chạy ở User Space → cách ly lỗi tốt nhưng tốn chi phí IPC/context switch cao.
  - **Linux là Modular Monolithic Kernel**: Toàn bộ scheduler, MM, VFS, network stack, device drivers cùng chạy trong **một không gian địa chỉ chung (Kernel Space)** với tốc độ gọi hàm trực tiếp cực nhanh, nhưng hỗ trợ **LKM (Loadable Kernel Module)** để nạp/gỡ driver linh hoạt lúc runtime mà không cần biên dịch lại hay reboot.
- **User Mode vs Kernel Mode (Hardware Privilege Levels)**:
  - **ARM64 (AArch64)**: User Space chạy ở **EL0**, Kernel ở **EL1** (Hypervisor ở EL2, Secure Monitor ở EL3).
  - **x86_64**: User Space chạy ở **Ring 3**, Kernel ở **Ring 0**.
  - Ở User Mode, CPU cấm thực thi lệnh đặc quyền (tắt ngắt, đổi Page Table, truy cập trực tiếp thanh ghi I/O/MMIO); mọi vi phạm đều sinh **Hardware Exception** (vd `SIGSEGV`, `SIGILL`).
- **System Call Interface**: Cổng vào hợp pháp duy nhất từ User Space sang Kernel Space:
  ```
  [User App] ──► glibc wrapper (vd: read())
                    │ đặt syscall number vào x8 (ARM64) / rax (x86_64) + tham số vào x0..x5 / rdi..r9
                    ▼
             lệnh phần cứng: SVC #0 (ARM64) / SYSCALL (x86_64)
  ═══════════════════ Chuyển chế độ EL0→EL1 (Ring 3→0), đổi sang Kernel Stack ═══════════════════
  [Kernel]   ──► Exception Vector ──► tra sys_call_table[nr] ──► sys_read() ──► VFS ──► Driver
                    │
                    ▼
             lệnh ERET (ARM64) / SYSRET (x86_64) ──► trả kết quả về User Space (x0 / rax)
  ```

### Ví dụ minh họa
```bash
# Theo dõi chính xác các system call mà một lệnh thực hiện
strace -e trace=openat,read,write cat /etc/hostname

# Xem bảng syscall number của kiến trúc hiện tại
grep -E "__NR_(read|write|openat)" /usr/include/asm-generic/unistd.h
```

### Ngữ cảnh dùng trong thực tế
- Mọi thao tác I/O (`read`, `write`, `ioctl`, `mmap`, `socket`) từ ứng dụng C/C++ đến ngoại vi đều đi qua System Call Interface; hiểu cơ chế chuyển EL0↔EL1 giúp bạn lý giải tại sao giảm số lượng syscall (dùng buffer lớn, `mmap`, `io_uring`, vDSO cho `clock_gettime`) lại tăng tốc ứng dụng rõ rệt.

### Lưu ý & Bẫy thường gặp
- **Không bao giờ tin con trỏ từ User Space trong Kernel**: Trong kernel code, tuyệt đối không dereference trực tiếp con trỏ user (có thể gây page fault không kiểm soát hoặc lỗ hổng leo thang đặc quyền) — bắt buộc dùng `copy_from_user()` / `copy_to_user()`.
- **vDSO (Virtual Dynamic Shared Object)**: Một số "syscall" chỉ đọc như `clock_gettime()`, `gettimeofday()` được kernel ánh xạ trực tiếp trang dữ liệu read-only vào User Space để chạy **không cần chuyển EL0→EL1**.

---

</details>

## 2. Kernel Thread, Kernel Module & Kernel Preemption

### Định nghĩa & Cơ chế
- **Kernel Thread (`kthread`)**: Luồng chạy hoàn toàn trong Kernel Mode (ví dụ `ksoftirqd/0`, `kswapd0`, `kworker/u8:1`, `migration/0`). Khác tiến trình thường ở chỗ **`mm == NULL`** (không có User Virtual Address Space riêng — mượn tạm page table của tiến trình trước đó gọi là *lazy TLB*). Tạo bằng `kthread_run()` / `kthread_create()` và dừng an toàn qua `kthread_stop()` + kiểm tra `kthread_should_stop()`.
- **Kernel Module (LKM)**: File `.ko` (ELF relocatable object) nạp động vào kernel bằng `insmod`/`modprobe` và gỡ bằng `rmmod`. Chứa 2 entry chính: `module_init()` và `module_exit()`. Mọi lỗi null pointer trong LKM đều có thể gây **Oops/Panic** toàn máy.
- **Kernel Preemption**: Quy định khả năng một tiến trình đang chạy trong **Kernel Mode** (ví dụ đang thực thi syscall dài) có bị trưng dụng bởi task ưu tiên cao hơn hay không:

| Mô hình Kconfig | Đặc điểm | Trường hợp dùng |
|---|---|---|
| `PREEMPT_NONE` | Không preempt trong kernel; chỉ đổi task khi trả về user space hoặc tự ngủ | Server tính toán thuần throughput tối đa |
| `PREEMPT_VOLUNTARY` | Chỉ preempt tại các điểm chủ động (`cond_resched()`) đặt rải rác trong kernel | Desktop / server cân bằng |
| `PREEMPT` (Low-Latency) | Preempt được **mọi nơi** trong kernel trừ vùng đang giữ spinlock / tắt ngắt | **Embedded Linux mặc định**, Multimedia |
| `PREEMPT_RT` | Biến cả spinlock thành sleeping lock (`rt_mutex`) + Threaded IRQ | **Hard Real-Time** (robot, PLC, telecom) |

### Ví dụ minh họa — Kernel Thread tối giản trong LKM
```c
#include <linux/module.h>
#include <linux/kthread.h>
#include <linux/delay.h>

static struct task_struct *my_thread;

static int worker_fn(void *data) {
    while (!kthread_should_stop()) {
        pr_info("kthread heartbeat\n");
        msleep_interruptible(1000); // Chạy trong process context -> sleep hợp lệ
    }
    return 0;
}

static int __init demo_init(void) {
    my_thread = kthread_run(worker_fn, NULL, "my_kworker");
    return IS_ERR(my_thread) ? PTR_ERR(my_thread) : 0;
}
static void __exit demo_exit(void) {
    if (my_thread) kthread_stop(my_thread); // Chờ worker_fn thoát sạch
}
module_init(demo_init);
module_exit(demo_exit);
MODULE_LICENSE("GPL");
```

### Ngữ cảnh dùng trong thực tế
- Xem tiến trình kernel bằng `ps -ef` (mọi tiến trình nằm trong ngoặc vuông `[kworker/...]`, `[irq/...]`, `[kswapd0]` đều là kernel thread).

### Lưu ý & Bẫy thường gặp
- Nếu không chọn đúng preemption model (`CONFIG_PREEMPT` / `PREEMPT_RT`) trong kernel config (`menuconfig`), dù bạn đặt `SCHED_FIFO 99` ở user space, task RT vẫn có thể bị trễ hàng chục ms bởi syscall của tiến trình nền!

---

## 3. Interrupt, Exception, Interrupt Context & Process Context

### Định nghĩa & Cơ chế
- **Interrupt (Asynchronous — Bất đồng bộ)**: Tín hiệu từ **phần cứng bên ngoài** CPU (UART RX, Ethernet DMA, GPIO, Timer) tới bất kỳ lúc nào, không liên quan đến lệnh CPU đang chạy.
- **Exception (Synchronous — Đồng bộ)**: Phát sinh trực tiếp từ **lệnh CPU đang thực thi**:
  - **Fault** (khôi phục được, chạy lại lệnh): **Page Fault** (demand paging / Copy-on-Write).
  - **Trap** (tiếp tục lệnh kế): System Call (`SVC`/`SYSCALL`), breakpoint (`BRK`/`INT3`).
  - **Abort** (nghiêm trọng): **Undefined Instruction**, Data Abort (truy cập bus lỗi / địa chỉ bất hợp pháp).
- **2 ngữ cảnh thực thi cốt lõi trong Kernel**:

| Thuộc tính | Process Context | Interrupt Context (Atomic Context) |
|---|---|---|
| Nguồn kích hoạt | System Call, Exception, Kernel Thread | HardIRQ, SoftIRQ, Tasklet |
| Con trỏ `current` | Hợp lệ (trỏ tới `task_struct` đang chạy) | **Không đại diện** cho ISR (chỉ là nạn nhân bị ngắt ngang!) |
| Stack | Kernel Stack của tiến trình (8–16 KB) | IRQ Stack riêng rất nhỏ (hoặc mượn stack hiện tại) |
| **Được phép `sleep` / `schedule()`?** | **CÓ** (`mutex_lock`, `msleep`, `GFP_KERNEL`, `copy_from_user`) | **TUYỆT ĐỐI CẤM!** (sẽ gây Kernel Panic `BUG: scheduling while atomic`) |

> **Quy tắc vàng số 1 lập trình Linux Kernel**: **KHÔNG BAO GIỜ được sleep, block, gọi `mutex_lock()`, `msleep()`, `kmalloc(..., GFP_KERNEL)`, hay `copy_to_user()` trong Interrupt Context (hoặc khi đang giữ Spinlock)!**

### Ví dụ minh họa
```c
// Kiểm tra ngữ cảnh thực thi (chỉ dùng cho debug/assertion, không dùng để rẽ nhánh thiết kế)
#include <linux/preempt.h>
if (in_interrupt()) {
    /* Đang ở HardIRQ hoặc SoftIRQ -> cấm ngủ! */
}
// Dùng might_sleep() trong hàm có khả năng ngủ để kernel tự cảnh báo khi bật CONFIG_DEBUG_ATOMIC_SLEEP
```

### Ngữ cảnh dùng trong thực tế
- Khi viết driver cho cảm biến SPI/I2C có chân ngắt GPIO: chân ngắt kích hoạt ở **Interrupt Context**, nhưng giao tiếp I2C/SPI lại cần **sleep** chờ bus truyền xong → không thể đọc I2C trực tiếp trong HardIRQ mà phải đẩy sang **Bottom Half ngủ được** (Threaded IRQ hoặc Workqueue).

### Lưu ý & Bẫy thường gặp
- **Bẫy Kernel Stack Overflow**: Kernel stack chỉ có **8 KB hoặc 16 KB** (khác hẳn 8 MB ở user space). Tuyệt đối không khai báo mảng lớn trên stack trong kernel (vd `char buf[4096];`) — hãy cấp phát động bằng `kmalloc()`.

---

## 4. Top Half, Bottom Half: SoftIRQ, Tasklet, Workqueue & Threaded IRQ

### Định nghĩa & Cơ chế
Để giảm **Interrupt Latency**, xử lý ngắt được tách làm 2 nửa:
- **Top Half (HardIRQ)**: Chạy ngay khi ngắt xảy ra (ngắt cùng đường IRQ bị tắt). Làm công việc **tối thiểu, cực nhanh**: đọc thanh ghi status, xóa cờ ngắt phần cứng, lưu dữ liệu ngắn rồi lên lịch cho Bottom Half và trả về `IRQ_HANDLED` (hoặc `IRQ_WAKE_THREAD`).
- **Bottom Half (Deferred Work)**: Thực hiện phần xử lý nặng/dài sau khi đã mở lại ngắt:

| Cơ chế Bottom Half | Ngữ cảnh chạy | Sleep được? | Song song trên nhiều CPU? | Trạng thái / Khuyến nghị |
|---|---|---|---|---|
| **SoftIRQ** | Interrupt Context | **KHÔNG** | Có (cùng loại chạy song song trên các CPU khác nhau → cần spinlock cẩn thận) | Cố định lúc biên dịch kernel (10 loại: `NET_RX`, `NET_TX`, `TIMER`, `BLOCK`, `RCU`...). Driver ngoài không tự thêm. |
| **Tasklet** | Interrupt Context (chạy trên `TASKLET_SOFTIRQ`) | **KHÔNG** | Cùng 1 tasklet **không** chạy đồng thời trên 2 CPU | **Legacy / đang deprecated dần** — tránh dùng cho code mới! |
| **Workqueue** | **Process Context** (chạy bởi `kworker` threads) | **CÓ** | Có (trừ `WQ_UNBOUND` / max_active=1) | **Khuyên dùng** khi cần trì hoãn công việc nặng, có sleep/I2C/mutex. |
| **Threaded IRQ** | **Process Context** (1 kthread `irq/XX-name` riêng) | **CÓ** | Xử lý tuần tự từng IRQ | **Chuẩn hiện đại nhất cho driver ngoại vi** (`request_threaded_irq`), thân thiện tuyệt đối với `PREEMPT_RT`. |

### Ví dụ minh họa — Threaded IRQ (chuẩn cho driver I2C/SPI/GPIO)
```c
#include <linux/interrupt.h>

// Top Half (HardIRQ): cực nhanh, không sleep
static irqreturn_t sensor_hardirq(int irq, void *dev_id) {
    /* Kiểm tra thanh ghi xem có đúng ngắt của thiết bị mình không */
    return IRQ_WAKE_THREAD; // Đánh thức Bottom Half chạy trong kernel thread
}

// Bottom Half (Process Context): được phép dùng mutex, đọc I2C/SPI, msleep
static irqreturn_t sensor_thread_fn(int irq, void *dev_id) {
    /* Đọc dữ liệu cảm biến qua I2C (blocking) và đẩy vào buffer */
    return IRQ_HANDLED;
}

// Đăng ký trong probe():
// devm_request_threaded_irq(dev, irq, sensor_hardirq, sensor_thread_fn,
//                           IRQF_TRIGGER_FALLING | IRQF_ONESHOT, "my_sensor", dev_priv);
```

### Ngữ cảnh dùng trong thực tế
- **SoftIRQ**: Mạng tốc độ cao (`NET_RX_SOFTIRQ` trong NAPI Ethernet driver), block I/O, timers.
- **Threaded IRQ**: Màn hình cảm ứng I2C, IMU SPI, PMIC, GPIO button.
- **Workqueue**: Polling định kỳ (`delayed_work`), phục hồi lỗi link mạng, xử lý hotplug USB.

### Lưu ý & Bẫy thường gặp
- Khi dùng `request_threaded_irq` với ngắt **level-triggered** mà truyền `handler = NULL` (dùng default primary handler), **bắt buộc phải kèm cờ `IRQF_ONESHOT`** để kernel giữ mask đường IRQ cho tới khi `thread_fn` đọc xong và xóa nguồn ngắt — nếu thiếu sẽ bị bão ngắt (IRQ storm) treo cứng CPU!

---

## 5. Wait Queue, Kernel Synchronization & RCU (Read-Copy-Update)

### Định nghĩa & Cơ chế
- **Wait Queue**: Cơ chế đưa tiến trình vào trạng thái ngủ (blocking I/O trong `read()` của driver) cho đến khi có điều kiện thỏa mãn và được đánh thức từ ISR/thread khác:
  - `wait_event_interruptible(wq, condition)`: Ngủ `TASK_INTERRUPTIBLE` (nhận được Ctrl+C/`SIGINT` → trả về `-ERESTARTSYS`).
  - `wake_up_interruptible(&wq)`: Đánh thức từ ISR hoặc producer sau khi đã cập nhật dữ liệu thỏa `condition`.
- **Kernel Synchronization Primitives**:
  - **`atomic_t` / `atomic64_t`**: Phép toán nguyên tử bằng lệnh CPU (`LDXR/STXR` trên ARM64, `LOCK XADD` trên x86) — dùng cho bộ đếm, cờ tham chiếu (`refcount_t`).
  - **`spinlock_t`**: Busy-wait (xoay vòng chiếm CPU), **cấm sleep** khi đang giữ, chỉ giữ cực ngắn (vài chục lệnh).
    - Nếu tài nguyên chia sẻ giữa **Process Context và HardIRQ**: Process Context **bắt buộc dùng `spin_lock_irqsave(&lock, flags)`** (lưu trạng thái ngắt và tắt IRQ cục bộ trên CPU hiện tại) → ngăn **Deadlock** khi ISR ngắt ngay đúng CPU đang giữ lock rồi cố lấy lại chính lock đó!
  - **`mutex`**: Sleeping lock (tiến trình ngủ nhường CPU nếu lock bận). Chỉ dùng trong **Process Context**, chủ sở hữu khóa nào phải mở khóa đó (không unlock từ ISR).
  - **`completion`**: Đồng bộ 1 chiều kiểu "chờ tác vụ X hoàn thành" (`wait_for_completion_timeout()` ↔ `complete()`), rất phổ biến khi chờ DMA transfer xong.
- **RCU (Read-Copy-Update)**: Cơ chế đồng bộ siêu tối ưu cho cấu trúc **Read-mostly** (đọc cực nhiều, ghi rất ít — như bảng routing, danh sách module, VFS dentry cache):
  - **Readers (`rcu_read_lock()` / `rcu_read_unlock()`)**: **Lockless & Wait-free** (gần như 0 overhead, không dùng atomic/memory barrier đắt tiền trên reader, chỉ tắt preemption).
  - **Writer (Copy & Update)**: (1) Tạo **bản sao mới** và chỉnh sửa trên bản sao, (2) Thay con trỏ gốc bằng 1 phép gán nguyên tử (`rcu_assign_pointer()`), (3) Chờ hết **Grace Period** (`synchronize_rcu()` hoặc bất đồng bộ `call_rcu()`) — khoảng thời gian đảm bảo **mọi reader cũ** đang đọc bản cũ đều đã thoát khỏi `rcu_read_unlock()` — rồi mới `kfree()` bản cũ!

### Ví dụ minh họa — Producer (ISR) & Consumer (`read()`) + RCU Reader
```c
// 1. Wait Queue + spin_lock_irqsave đồng bộ giữa ISR và Process Context
static DECLARE_WAIT_QUEUE_HEAD(rx_wq);
static DEFINE_SPINLOCK(rx_lock);
static bool data_ready = false;

void on_rx_isr(void) {
    unsigned long flags;
    spin_lock_irqsave(&rx_lock, flags);
    data_ready = true; // Ghi dữ liệu vào ring buffer
    spin_unlock_irqrestore(&rx_lock, flags);
    wake_up_interruptible(&rx_wq);
}

int driver_read_wait(void) {
    if (wait_event_interruptible(rx_wq, data_ready))
        return -ERESTARTSYS; // Bị signal đánh thức
    /* lấy dữ liệu dưới spin_lock_irqsave */
    return 0;
}

// 2. RCU Reader (lockless, không được sleep bên trong!)
rcu_read_lock();
struct route_cfg *cfg = rcu_dereference(global_cfg);
if (cfg) use_cfg(cfg->metric);
rcu_read_unlock();
```

### Ngữ cảnh dùng trong thực tế
- Bảng định tuyến mạng Linux (IPv4/IPv6 FIB) xử lý hàng triệu gói/giây bằng **RCU** để reader ở `NET_RX` SoftIRQ không bao giờ bị nghẽn nhau trên hệ thống 64 lõi.

### Lưu ý & Bẫy thường gặp
- **Bẫy `spin_lock()` không tắt IRQ**: Dùng `spin_lock()` thường ở Process Context cho dữ liệu mà HardIRQ cũng chạm tới là nguyên nhân #1 gây treo cứng hệ thống (hard lockup).
- Trong vùng `rcu_read_lock()` (trừ SRCU), **cấm sleep** (vì quiescent state là context switch — ngủ bên trong sẽ phá vỡ giả định Grace Period).

---

## 6. Kernel Memory Management, Kernel Panic & Oops

### Định nghĩa & Cơ chế
- **3 API cấp phát bộ nhớ chính trong Kernel**:

| API | Bộ nhớ vật lý | Bộ nhớ ảo | Giới hạn & Đặc điểm | Dùng khi nào? |
|---|---|---|---|---|
| **`kmalloc(size, gfp)`** | **Liên tục** (Physically contiguous) | Liên tục (Direct map) | Tối ưu cho block nhỏ (dùng **SLUB** cache), max ~4 MB | Cấu trúc dữ liệu driver, **DMA buffer** (DMA cần vật lý liên tục!) |
| **`vmalloc(size)`** | **Không liên tục** (ghép nhiều page rời) | Liên tục (ánh xạ qua Page Table) | Cấp phát được buffer lớn (hàng chục MB), chậm hơn `kmalloc` + tốn TLB; **có thể sleep** | Buffer phần mềm lớn (vd nạp code module, ring buffer log), **KHÔNG dùng cho DMA thường** |
| **`alloc_pages(gfp, order)`** | **Liên tục** (`2^order` pages) | Dùng `page_address()` | Giao tiếp trực tiếp với **Buddy Allocator** ở mức trang (4 KB × `2^order`) | Cấp phát nguyên page cho `mmap` hoặc slab custom |

- **GFP Flags (Get Free Pages)**:
  - **`GFP_KERNEL`**: Phổ biến nhất; **có thể sleep** (kích hoạt page reclaim/swap nếu thiếu RAM) → chỉ dùng trong **Process Context**.
  - **`GFP_ATOMIC`**: **Không bao giờ sleep** (lấy từ emergency pool, có thể trả về `NULL` nếu cạn kiệt) → bắt buộc dùng trong **Interrupt Context** hoặc khi **đang giữ Spinlock**.
  - **`GFP_DMA` / `GFP_DMA32`**: Cấp phát vùng địa chỉ vật lý thấp cho thiết bị DMA bị giới hạn bus 24/32-bit.
- **Kernel Oops vs Kernel Panic**:
  - **Oops**: Lỗi nghiêm trọng trong kernel (ví dụ NULL pointer dereference) khi ở **Process Context**. Kernel in ra thông tin đăng ký/Call Trace rồi **giết tiến trình gây lỗi** (nhưng kernel vẫn có thể tiếp tục chạy ở trạng thái **tainted** bất ổn — thường nên bật `panic_on_oops=1` trên thiết bị nhúng kèm Watchdog để tự reboot sạch!).
  - **Kernel Panic**: Lỗi không thể phục hồi (Oops xảy ra trong **Interrupt Context**, chết PID 1 `init`, không mount được rootfs, corruption nghiêm trọng) → kernel dừng hoàn toàn mọi CPU và in `Kernel panic - not syncing: ...`.

### Ví dụ minh họa — Cách đọc một bản log Kernel Oops thực tế (ARM64)
```text
[  142.819204] Unable to handle kernel NULL pointer dereference at virtual address 0000000000000018
[  142.827890] Internal error: Oops: 0000000096000004 [#1] PREEMPT SMP
[  142.833912] Modules linked in: my_sensor(O)
[  142.838105] CPU: 2 PID: 412 Comm: sensor_app Tainted: G           O      6.6.32 #1
[  142.845620] pc : my_sensor_read+0x2c/0x80 [my_sensor]
[  142.850711] lr : vfs_read+0x9c/0x2e0
[  142.854300] Call trace:
[  142.856750]  my_sensor_read+0x2c/0x80 [my_sensor]
[  142.861480]  vfs_read+0x9c/0x2e0
[  142.864720]  ksys_read+0x68/0xf0
```
**Cách giải mã trong 30 giây**:
1. **Nguyên nhân**: Truy cập con trỏ `NULL` tại offset `+0x18` (tức truy cập một field nằm cách đầu struct 24 bytes của 1 con trỏ `NULL`).
2. **`Tainted: G O`**: `G` = chỉ dùng module GPL (không proprietary), `O` = nạp out-of-tree module (`my_sensor(O)`). Các cờ đáng chú ý khác: `P` (proprietary), `D` (đã từng Oops trước đó), `W` (đã từng WARN).
3. **`PC` (Program Counter)** & **`LR` (Link Register)**: `PC` chỉ đúng lệnh gây crash (`my_sensor_read+0x2c`), `LR` chỉ nơi gọi hàm này (`vfs_read+0x9c`).
4. **Dịch ngược ra đúng dòng code C**:
```bash
# Dùng addr2line hoặc gdb với file .ko (có debug symbols -g) hoặc vmlinux
aarch64-linux-gnu-addr2line -e my_sensor.ko -f -i $(printf "0x%x" $((0x0 + 0x2c)))
# Hoặc nhanh hơn bằng script có sẵn trong Linux kernel source:
./scripts/decode_stacktrace.sh vmlinux /path/to/modules < oops.log
```

### Ngữ cảnh dùng trong thực tế
- Phân tích log UART khi board crash tại hiện trường: cấu hình `pstore` / `ramoops` (lưu vùng RAM sống sót qua soft-reboot) để tự động thu lại toàn bộ bản log Panic/Oops sau khi Hardware Watchdog reset board!

### Lưu ý & Bẫy thường gặp
- **Bẫy quên kiểm tra `NULL` sau `kmalloc(..., GFP_ATOMIC)`**: `GFP_ATOMIC` thất bại thường xuyên hơn nhiều so với `GFP_KERNEL` dưới tải nặng → luôn kiểm tra và xử lý graceful fallback.
- **Không dùng `kfree()` cho bộ nhớ cấp từ `vmalloc()`** (phải dùng `vfree()`), hoặc dùng `kvzalloc()` / `kvfree()` để kernel tự chọn `kmalloc` trước rồi fallback sang `vmalloc`.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Bộ công cụ tự phát hiện bug concurrency trong Kernel (bật khi dev/QA, tắt ở release)**:
   - **`CONFIG_PROVE_LOCKING` (Lockdep)**: Tự động phân tích đồ thị thứ tự lấy lock (AB-BA deadlock, vi phạm IRQ-safe vs IRQ-unsafe) và báo lỗi **trước cả khi deadlock thực sự xảy ra**!
   - **`CONFIG_DEBUG_ATOMIC_SLEEP`**: Bắt ngay lập tức mọi hành vi ngủ trái phép trong Interrupt Context hoặc khi đang giữ Spinlock.
   - **`CONFIG_KASAN` (Kernel AddressSanitizer)**: Bắt out-of-bounds, use-after-free, slab corruption trong kernel (tốn ~2x RAM/CPU nhưng cứu hàng tuần debug).
2. **Hiểu sâu Memory Barriers trong Kernel (`smp_mb`, `dma_wmb`, `READ_ONCE`/`WRITE_ONCE`)**:
   - Trên ARM64 (kiến trúc **weakly-ordered memory**), CPU và compiler có thể đảo thứ tự đọc/ghi bộ nhớ. Khi giao tiếp với phần cứng DMA hoặc viết code lockless, bắt buộc dùng `dma_wmb()` (đảm bảo dữ liệu ghi xong vào RAM trước khi ghi thanh ghi doorbell khởi động DMA) và `READ_ONCE()`/`WRITE_ONCE()` tránh compiler tối ưu gộp/cache biến dùng chung.
3. **Device-Managed Resources (`devm_*`)**:
   - Trong driver hiện đại, luôn ưu tiên `devm_kmalloc()`, `devm_request_threaded_irq()`, `devm_ioremap_resource()`: kernel tự động giải phóng tài nguyên khi `probe()` lỗi giữa chừng hoặc khi `remove()` chạy — triệt tiêu bug memory/IRQ leak.

---

## Tự kiểm tra nhanh

1. **Quy tắc ngữ cảnh**: Chuyện gì xảy ra nếu bạn gọi `kmalloc(1024, GFP_KERNEL)` hoặc `mutex_lock()` bên trong một HardIRQ handler? Cần sửa thế nào?
2. **Chống Deadlock với Spinlock**: Giải thích kịch bản gây deadlock cụ thể nếu một tài nguyên được truy cập bởi cả hàm `write()` (Process Context) lẫn HardIRQ trên cùng 1 lõi CPU mà bạn chỉ dùng `spin_lock()` thay vì `spin_lock_irqsave()`.
3. **Chọn Bottom Half & Bộ nhớ**: Bạn viết driver cho một cảm biến I2C có chân ngắt báo dữ liệu sẵn sàng, và cần cấp phát 1 buffer 64 KB dùng cho DMA. Bạn chọn loại Bottom Half nào và hàm cấp phát bộ nhớ nào (`kmalloc` vs `vmalloc`)? Giải thích.
4. **Đọc log Oops**: Trong bản log Oops trên ARM64, `PC`, `LR` và cờ `Tainted: D` cho bạn biết những thông tin gì, và làm sao tìm ra đúng số dòng code C gây lỗi từ `my_func+0x34/0x90`?

---

[Trang chính](../../README.md) · [Cơ chế bên trong kernel](../README.md) · [Lộ trình](../../ROADMAP.md) · [04.02 →](../02-quan-ly-bo-nho/README.md)
