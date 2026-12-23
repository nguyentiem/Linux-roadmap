# 04.06 · CPU Scheduling & Real-time Linux

[Trang chính](../../README.md) · [Cơ chế bên trong kernel](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 04.05](../05-real-time-linux/README.md) · [04.07 →](../07-dong-thoi-va-khoa/README.md)

> Mã đối chiếu **B09**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Chính sách lập lịch, độ trễ (bài [18](../03-ly-thuyet-lap-lich/README.md), [19](../04-scheduler-linux/README.md), [20](../05-real-time-linux/README.md)). **Trọng tâm thực hành** · Đo độ trôi của tác vụ định kỳ.

## Vì sao chu kỳ 10 ms lại dần thành 12 ms?

Nếu tính toán 2 ms rồi ngủ tương đối 10 ms, mỗi vòng mất ít nhất 12 ms. Sau 100 vòng đã lệch ít nhất 200 ms. Đặt mốc tuyệt đối theo CLOCK_MONOTONIC giúp tránh cộng dồn thời gian xử lý, vẫn cần đo độ trễ đánh thức.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu cơ chế bộ lập lịch Linux từ bình đẳng thông lượng (CFS/EEVDF) đến thời gian thực xác định (`SCHED_FIFO`, `SCHED_DEADLINE`, `PREEMPT_RT`), cách tối ưu độ trễ trên hệ thống đa nhân (SMP).
> **Liên hệ FreeRTOS**: FreeRTOS dùng fixed-priority preemptive scheduler (chỉ 1 policy duy nhất tương đương `SCHED_RR`/`SCHED_FIFO` trên 1 lõi); Linux phải phục vụ đồng thời cả workload throughput (CFS/EEVDF) lẫn hard real-time (`PREEMPT_RT`), kết hợp cân bằng tải đa nhân và phân cấp `sched_class`.

---

## Sơ đồ trực quan: Phân tầng Linux Scheduler (EEVDF / RT / Deadline) & Cấu trúc Độ trễ PREEMPT_RT

![Phân tầng Linux Scheduler (EEVDF / RT / Deadline) & Cấu trúc Độ trễ PREEMPT_RT](diagrams/09-scheduler-realtime-preempt.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/09-scheduler-realtime-preempt.drawio.svg`](diagrams/09-scheduler-realtime-preempt.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên (Thứ tự ưu tiên cứng giữa các `sched_class`)**: Mọi tác vụ `SCHED_DEADLINE` chạy trước `SCHED_FIFO/RR`, và cả hai đều đoạt quyền tuyệt đối của nhóm `SCHED_OTHER` (CFS → **EEVDF** từ Linux 6.6).
- **Nửa dưới (Chuỗi độ trễ từ IRQ → RT Task)**: Tổng độ trễ phản hồi = **Interrupt Latency** + **Scheduling Latency**. Bản vá **`PREEMPT_RT`** chuyển spinlock thành sleeping RT-Mutex (có PI) và chuyển IRQ thành Threaded IRQ; kết hợp **CPU Isolation** (`isolcpus`, `nohz_full`, `rcu_nocbs`) giúp giữ max latency ở mức vài chục microsecond.

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. Linux Scheduler: Preemptive Scheduling, CFS & EEVDF

### Định nghĩa & Cơ chế
- **Linux Scheduler** hoạt động theo kiến trúc **scheduling classes** có thứ tự ưu tiên tuyệt đối (class cao hơn luôn giành CPU trước):
  ```
  stop_sched_class > dl_sched_class (DEADLINE) > rt_sched_class (FIFO/RR) > fair_sched_class (CFS/EEVDF) > idle_sched_class
  ```
- **Preemptive Scheduling** (lập lịch trưng dụng): Kernel có thể ngắt task đang chạy bất kỳ lúc nào khi task ưu tiên cao hơn thức dậy (`wakeup`), hoặc khi hết lát thời gian (`tick` timer), bằng cách đặt cờ `TIF_NEED_RESCHED` và gọi `schedule()` tại điểm preemption.
- **CFS (Completely Fair Scheduler — Linux 2.6.23 → 6.5)**:
  - Mô phỏng CPU đa nhiệm lý tưởng bằng **`vruntime`** (virtual runtime): thời gian chạy thực tế được chia trọng số `weight` (tính từ giá trị `nice`). Task có priority cao hơn (`nice` âm) có `weight` lớn hơn → `vruntime` tăng chậm hơn → được chọn chạy nhiều hơn.
  - Quản lý runqueue bằng **Red-Black Tree** (tự cân bằng, tìm `min_vruntime` ở node ngoài cùng bên trái trong O(1) nhờ cache con trỏ `rb_leftmost`, chèn/xóa O(log N)).
- **EEVDF (Earliest Eligible Virtual Deadline First — mặc định từ Linux 6.6)**:
  - Khắc phục nhược điểm của CFS (không phân biệt task cần độ trễ thấp với task chạy dài CPU-bound).
  - Mỗi task có thêm **virtual lag** (mức độ "thiệt thòi" so với thời gian lẽ ra được chạy) và **slice** (độ dài lát chạy yêu cầu).
  - **Eligible**: task đủ điều kiện chạy khi `lag >= 0` (`vruntime <= avg_vruntime`). Trong các task eligible, EEVDF chọn task có **virtual deadline** (`vruntime + slice / weight`) **nhỏ nhất** (dùng augmented Red-Black Tree để tìm O(log N)). Task cần phản hồi nhanh có `slice` nhỏ → virtual deadline sớm → độ trễ giảm mạnh mà không cần hack `sysctl_sched_latency`.

### Ví dụ minh họa
```bash
# Kiểm tra kernel dùng EEVDF hay CFS và các tham số scheduler
uname -r
cat /sys/kernel/debug/sched/features | tr ' ' '\n' | grep -E "EEVDF|DELAY_DEBIT"
cat /proc/sched_debug | head -n 40   # Xem runqueue, vruntime, vdeadline từng CPU
```

### Ngữ cảnh dùng trong thực tế
- Hệ thống Embedded chạy đồng thời GUI/Web server, logging, và dịch vụ điều khiển nền: nâng cấp lên Linux 6.6+ (EEVDF) giúp giảm jitter cho luồng I/O/UI mà không cần đẩy tất cả lên `SCHED_FIFO`.

### Lưu ý & Bẫy thường gặp
- `vruntime` **không phải** thời gian thực tính bằng ns; chỉ có ý nghĩa so sánh tương đối trong cùng runqueue của 1 CPU.
- Các tham số tuning CFS cũ (`sched_min_granularity_ns`, `sched_wakeup_granularity_ns`) đã bị loại bỏ hoặc thay đổi ý nghĩa khi chuyển sang EEVDF (thay bằng `sched_base_slice_ns`).

---

## 2. Scheduling Policy: `SCHED_OTHER`, `SCHED_FIFO`, `SCHED_RR`, `SCHED_DEADLINE`

### Định nghĩa & Cơ chế

| Policy | Class | Priority | Cơ chế lập lịch | Khi nào bị nhường CPU? |
|---|---|---|---|---|
| `SCHED_OTHER` (NORMAL) | Fair (CFS/EEVDF) | Static 0, Nice `-20..+19` | Công bằng theo `vruntime` / virtual deadline | Hết slice, bị preempt bởi task khác, hoặc block I/O |
| `SCHED_FIFO` | Real-Time (RT) | RT `1..99` (99 cao nhất) | Không có time slice; chạy đến khi tự nhường | Block I/O, `sched_yield()`, hoặc task RT ưu tiên **cao hơn** thức dậy |
| `SCHED_RR` | Real-Time (RT) | RT `1..99` | Giống FIFO nhưng có quantum (mặc định 100ms trong `/proc/sys/kernel/sched_rr_timeslice_ms`) | Như FIFO + hết quantum (xoay vòng với task **cùng** priority) |
| `SCHED_DEADLINE` | Deadline (EDF) | Không dùng static prio | **EDF + CBS** (Constant Bandwidth Server) với 3 tham số: `runtime` ≤ `deadline` ≤ `period` | Hết `runtime` (bị throttle đến kỳ tiếp theo) hoặc có task deadline gần hơn |

- **CBS (Constant Bandwidth Server)** trong `SCHED_DEADLINE` đảm bảo **temporal isolation**: một task lỗi vòng lặp vô hạn cũng chỉ được dùng tối đa `runtime` trong mỗi `period`, không làm chết hệ thống như `SCHED_FIFO`. Kernel kiểm tra điều kiện chấp nhận (admission control): tổng băng thông `∑(runtime_i / period_i) <= số_CPU * rt_runtime_ratio`.

### Ví dụ minh họa
```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <stdint.h>

// 1. Thiết lập SCHED_FIFO (prio 80) cho thread hiện tại
int set_rt_fifo(int prio) {
    struct sched_param sp = { .sched_priority = prio };
    return pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
}

// 2. Thiết lập SCHED_DEADLINE qua syscall sched_setattr() (glibc chưa có wrapper trực tiếp)
struct sched_attr {
    uint32_t size, sched_policy;
    uint64_t sched_flags;
    int32_t  sched_nice;
    uint32_t sched_priority;
    uint64_t sched_runtime, sched_deadline, sched_period;
};

int set_deadline(uint64_t runtime_ns, uint64_t deadline_ns, uint64_t period_ns) {
    struct sched_attr attr = {
        .size           = sizeof(attr),
        .sched_policy   = SCHED_DEADLINE,
        .sched_runtime  = runtime_ns,   // vd: 2ms  (2000000)
        .sched_deadline = deadline_ns,  // vd: 5ms  (5000000)
        .sched_period   = period_ns,    // vd: 10ms (10000000)
    };
    return syscall(SYS_sched_setattr, 0, &attr, 0);
}
```
```bash
# Đổi policy từ shell bằng chrt (cần quyền root hoặc CAP_SYS_NICE)
chrt -f 80 ./motor_control_daemon      # Chạy SCHED_FIFO priority 80
chrt -p <PID>                          # Kiểm tra policy và priority hiện tại
```

### Ngữ cảnh dùng trong thực tế
- `SCHED_FIFO`: Vòng điều khiển PID công nghiệp (1 kHz), thu thập frame CAN/EtherCAT, audio DSP.
- `SCHED_DEADLINE`: Task định kỳ cần đảm bảo deadline toán học mà vẫn cách ly lỗi (ví dụ decoder video thời gian thực, sensor fusion chu kỳ cố định).

### Lưu ý & Bẫy thường gặp
- **Bẫy RT Throttling**: Mặc định Linux giới hạn toàn bộ task RT chỉ được chiếm tối đa 95% CPU mỗi giây (`/proc/sys/kernel/sched_rt_runtime_us = 950000`, `sched_rt_period_us = 1000000`) để tránh khóa chết shell SSH. Nếu thiết kế hard RT, task sẽ đột ngột bị khựng **50 ms** nếu vi phạm! Ghi `-1` vào `sched_rt_runtime_us` để tắt (chỉ làm khi đã kiểm soát chắc chắn CPU budget).
- Cần capability `CAP_SYS_NICE` hoặc giới hạn `RLIMIT_RTPRIO` (`/etc/security/limits.conf`), nếu không `pthread_setschedparam` trả về `EPERM`.

---

## 3. Priority, Nice, CPU Affinity, SMP, Multicore & Load Balancing

### Định nghĩa & Cơ chế
- **Priority trong Kernel** (`task_struct->prio`, thang `0..139`, **số càng nhỏ ưu tiên càng cao**):
  - `0..99`: Real-time tasks (`prio = 99 - rt_priority`). Do đó `SCHED_FIFO 99` có kernel prio = `0`.
  - `100..139`: Fair tasks (`prio = 120 + nice`), với **Nice** từ `-20` (ưu tiên cao nhất trong `SCHED_OTHER`, kernel prio `100`) đến `+19` (thấp nhất, kernel prio `139`). Mỗi bước `nice` chênh lệch ~10% thời gian CPU (weight nhân/chia `1.25`).
- **SMP (Symmetric Multiprocessing) & Multicore**: Mọi nhân CPU dùng chung RAM và 1 bản kernel duy nhất, nhưng mỗi CPU có **runqueue riêng (`struct rq`)** để tránh tranh chấp khóa toàn cục.
- **Load Balancing**: Định kỳ (hoặc khi 1 CPU rảnh - idle balancing), kernel di chuyển task giữa các `rq` dựa trên **Scheduling Domains** (SMT/HyperThread → Core cùng L2/L3 cache → NUMA node) để tối ưu **cache locality** và cân bằng tải. Với hệ thống ARM **big.LITTLE / DynamIQ**, kernel dùng **EAS (Energy Aware Scheduling)** và capacity-aware placement.
- **CPU Affinity**: Mặt nạ bit (`cpu_set_t`) quy định tập CPU mà thread được phép chạy. Ghim thread vào 1 core cố định giúp giữ nóng L1/L2 cache và ngăn migration latency.

### Ví dụ minh họa
```c
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>

void pin_current_thread_to_cpu(int cpu_id) {
    cpu_set_t cpuset;
    CPU_ZERO(&cpuset);
    CPU_SET(cpu_id, &cpuset);
    // Dùng sched_setaffinity(0, ...) cho thread/process hiện tại,
    // hoặc pthread_setaffinity_np(pthread_self(), ...)
    sched_setaffinity(0, sizeof(cpuset), &cpuset);
}
```
```bash
nice -n -10 ./vision_pipeline         # Khởi chạy với nice -10
renice -n 15 -p <PID>                 # Hạ ưu tiên tiến trình log đang chạy
taskset -cp 2,3 <PID>                 # Ghim PID chỉ chạy trên CPU 2 và 3
taskset -c 3 ./rt_app                 # Chạy trực tiếp trên CPU 3
```

### Ngữ cảnh dùng trong thực tế
- Trên SoC 4 lõi (ví dụ i.MX8MP, Raspberry Pi 4/5): ghim Ethernet RX IRQ + network parser vào CPU 1, vòng điều khiển RT vào CPU 2-3, toàn bộ OS/GUI/logging ở CPU 0.

### Lưu ý & Bẫy thường gặp
- Nếu dùng `SCHED_DEADLINE`, **không thể** đặt `sched_setaffinity` hẹp hơn tập CPU mặc định của `cpuset` cgroup (syscall trả về `EINVAL`); phải tạo `cpuset` partition riêng trong cgroup v2.
- Ghim quá nhiều task vào cùng 1 core làm vô hiệu hóa Load Balancing → gây nghẽn cục bộ trong khi core khác nhàn rỗi.

---

</details>

## 4. Context Switching, Interrupt Latency & Scheduling Latency

### Định nghĩa & Cơ chế
Đường đi độ trễ từ lúc sự kiện phần cứng xảy ra đến khi code userspace thực thi:
```
[Hardware IRQ] ──(1)──► [ISR / Top Half] ──(2)──► [Wakeup RT Task] ──(3)──► [Context Switch] ──► [Userspace chạy]
               ◄─ Interrupt Latency ─►            ◄────────── Scheduling Latency ───────────►
```
- **Interrupt Latency**: Thời gian từ lúc chân IRQ tích cực đến khi dòng lệnh đầu tiên của ISR thực thi. Bị kéo dài khi kernel tắt ngắt (`local_irq_disable()`, `spin_lock_irqsave()`), chế độ tiết kiệm điện sâu (C-states), hoặc SMI (System Management Interrupt trên x86).
- **Scheduling Latency**: Thời gian từ lúc task chuyển sang trạng thái `TASK_RUNNING` (được đánh thức) đến khi thực sự chạy trên CPU. Bị kéo dài bởi non-preemptible critical sections (spinlock, RCU read-side, SoftIRQ dài) và chi phí chọn task.
- **Context Switching**: Kernel lưu trạng thái CPU (thanh ghi đa dụng, `PC`, `SP`, FPU/NEON registers) của task cũ và nạp trạng thái task mới (`switch_to()`). Nếu đổi sang **process khác** (khác `mm_struct`), còn phải đổi Page Table base register (`TTBR0` trên ARM64 / `CR3` trên x86) → làm nguội **TLB** và **L1/L2 Cache** (chi phí gián tiếp lớn gấp nhiều lần chi phí trực tiếp ~1–5 µs).

### Ví dụ minh họa — Đo Scheduling Latency bằng `cyclictest`
```bash
# Chạy cyclictest (gói rt-tests): 1 thread FIFO prio 80 ghim trên CPU 3,
# chu kỳ 1000us, mlockall (-m), đo 100,000 vòng, đồng hồ CLOCK_MONOTONIC (-c 0)
sudo cyclictest -t 1 -p 80 -a 3 -i 1000 -m -n -l 100000 -h 200 -q

# Kết quả mẫu:
# T: 0 ( 1421) P:80 I:1000 C:100000 Min:  3 Act:  6 Avg:  7 Max:  28 (us)
```
Kết hợp tạo tải giả (stress) song song để tìm **Worst-Case Latency (Max)**:
```bash
stress-ng --cpu 4 --io 2 --vm 1 --vm-bytes 128M --timeout 60s
```

### Ngữ cảnh dùng trong thực tế
- Đánh giá board Embedded Linux mới sau khi bring-up BSP: trước khi giao cho team điều khiển robot/PLC, kỹ sư BSP phải chạy `cyclictest` 24h dưới tải nặng (`hackbench`, `iperf3`, `dd`) để xác nhận **Max Latency** đạt SLA (ví dụ `< 50 µs` trên `PREEMPT_RT`).

### Lưu ý & Bẫy thường gặp
- **Không bao giờ tin `Avg` latency cho hệ thống Real-Time**: chỉ **Max latency** mới quyết định hệ thống có lỡ deadline hay không.
- Quên gọi `mlockall(MCL_CURRENT | MCL_FUTURE)` trong ứng dụng RT sẽ gây **Page Fault** ngay trong vòng lặp RT → latency vọt lên hàng mili-giây!

---

## 5. `PREEMPT_RT`, Tickless Kernel & CPU Isolation

### Định nghĩa & Cơ chế
- **`PREEMPT_RT` (Real-Time Linux — đã chính thức merge vào mainline Linux 6.12)**: Biến Linux từ general-purpose thành **hard real-time OS** có độ trễ xác định (bounded latency ~15–50 µs):
  1. **Threaded IRQs**: Hầu hết trình phục vụ ngắt phần cứng chạy như một kernel thread (`irq/XX-dev`) có thể lập lịch và ưu tiên hóa, tránh ngắt thấp làm trễ task RT cao. (Chỉ `IRQF_NO_THREAD` như timer cơ bản chạy ở hardirq).
  2. **Sleeping Spinlocks (`rt_mutex`)**: Chuyển `spinlock_t` thông thường thành khóa có thể ngủ và bị preempt (`rt_mutex`). Chỉ `raw_spinlock_t` (cho phần siêu lõi như scheduler) mới thực sự busy-wait + tắt preemption.
  3. **Priority Inheritance (PI)**: Tích hợp sẵn vào `rt_mutex` (và `PTHREAD_PRIO_INHERIT` ở userspace). Nếu task ưu tiên thấp giữ lock khiến task ưu tiên cao phải chờ, task thấp tạm thời thừa hưởng ưu tiên cao để thoát critical section nhanh nhất → triệt tiêu **Priority Inversion** không giới hạn.
- **Tickless Kernel (Dynamic Ticks)**:
  - Truyền thống: timer tick (100/250/1000 Hz) bắn liên tục trên mọi CPU, làm gián đoạn ứng dụng và tốn điện.
  - **`CONFIG_NO_HZ_IDLE`**: Tắt timer tick khi CPU ở trạng thái idle (tiết kiệm pin cho thiết bị nhúng/di động).
  - **`CONFIG_NO_HZ_FULL`**: Tắt timer tick **ngay cả khi CPU đang chạy** (điều kiện: chỉ có duy nhất **1 task runnable** trên CPU đó). Bắt buộc cho workload RT siêu nhạy jitter (còn gọi là adaptive-ticks).
- **CPU Isolation**: Cô lập hoàn toàn một hoặc vài core (ví dụ CPU 2, 3) dành riêng cho RT app, đẩy mọi nhiễu OS (scheduler, timer tick, RCU callbacks, IRQ) sang housekeeping core (CPU 0, 1):
  - `isolcpus=managed_irq,domain,2,3`: Tách CPU 2, 3 khỏi SMP load balancer và managed IRQs.
  - `nohz_full=2,3`: Kích hoạt tickless khi đang chạy trên CPU 2, 3.
  - `rcu_nocbs=2,3`: Offload các RCU callbacks sang kernel thread chạy ở CPU khác.
  - **IRQ Affinity**: Chuyển toàn bộ ngắt thiết bị ra khỏi core cô lập qua `/proc/irq/<IRQ>/smp_affinity_list`.

### Ví dụ minh họa
```bash
# 1. Tham số kernel command line (trong U-Boot bootargs hoặc GRUB)
# Cô lập CPU 2,3; tắt C-states sâu để tránh wakeup latency
isolcpus=managed_irq,domain,2,3 nohz_full=2,3 rcu_nocbs=2,3 irqaffinity=0,1 processor.max_cstate=1 idle=poll

# 2. Kiểm tra và ép IRQ thủ công về CPU 0-1 tại runtime
cat /proc/interrupts
echo 0-1 | sudo tee /proc/irq/42/smp_affinity_list
```
```c
// Mẫu khởi tạo chuẩn cho ứng dụng Real-Time trên Linux
#include <sys/mman.h>
#include <pthread.h>
#include <string.h>

void rt_init_process(void) {
    // 1. Khóa toàn bộ RAM, cấm swap/demand paging trong lúc chạy
    mlockall(MCL_CURRENT | MCL_FUTURE);

    // 2. Pre-fault stack để cấp phát sẵn physical pages
    unsigned char dummy_stack[128 * 1024];
    memset(dummy_stack, 0, sizeof(dummy_stack));

    // 3. Dùng mutex hỗ trợ Priority Inheritance
    pthread_mutexattr_t attr;
    pthread_mutex_t mtx;
    pthread_mutexattr_init(&attr);
    pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);
    pthread_mutex_init(&mtx, &attr);
}
```

### Ngữ cảnh dùng trong thực tế
- Bộ điều khiển cánh tay robot 6 trục (EtherCAT 2–4 kHz), trạm phát sóng 5G RAN (O-RAN DU), hệ thống ADAS ô tô chạy Linux `PREEMPT_RT` + CPU Isolation.

### Lưu ý & Bẫy thường gặp
- `PREEMPT_RT` **không làm tăng tốc độ (throughput)**; ngược lại, overhead của threaded IRQ và `rt_mutex` làm giảm throughput ~5–15% để đánh đổi lấy **tính xác định (determinism)**.
- Với kernel hiện đại, `isolcpus` đang dần được khuyến nghị thay thế bằng **cgroup v2 `cpuset.cpus.partition=isolated`** để cô lập động mà không cần reboot.
- Đừng quên tắt **CPU frequency scaling** (chọn governor `performance` qua `/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor`) và kiểm tra nhiệt độ throttling khi benchmark RT.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Truy tìm nguồn gốc latency spike bằng `ftrace` + `hwlatdetect`**:
   - Nếu `cyclictest` vẫn có đỉnh > 100 µs dù đã bật `PREEMPT_RT` + isolation, hãy dùng `cyclictest --breaktrace=100` để tự động dừng `ftrace` ngay tại khoảnh khắc vượt ngưỡng và đọc `/sys/kernel/tracing/trace`.
   - Dùng `hwlatdetect` để tách lỗi **phần cứng/firmware** (SMI trên x86, Secure Monitor Call / PSCI / DRAM refresh / bus contention trên ARM) khỏi lỗi Linux kernel.
2. **Tránh `malloc()` và `printf()` trong RT loop**:
   - `malloc()` gọi `brk()`/`mmap()` và tranh chấp arena lock nội bộ của glibc; `printf()` gọi `write()` vào terminal/disk gây block. Hãy cấp phát sẵn memory pool lúc khởi động và dùng **lock-free ring buffer** đẩy log sang một thread `SCHED_OTHER` chạy ở housekeeping core.
3. **DMA & Cache Interference trên SoC nhúng**:
   - Ngay cả khi cô lập hoàn toàn CPU 3, một core khác (CPU 0) chạy nén video hoặc GPU/DMA đọc ghi nặng vẫn chia sẻ **L3 Cache** và **DDR Memory Controller**, có thể gây kéo dài WCET (Worst-Case Execution Time) lên 2–5x. Trên phần cứng hỗ trợ, kết hợp **Cache Partitioning** (Intel CAT / ARM MPAM) hoặc đặt code/data RT vào **TCM/OCRAM** nội bộ.

---

## Tự kiểm tra nhanh

1. **EEVDF so với CFS**: Điểm hạn chế cốt lõi nào của CFS được EEVDF giải quyết bằng khái niệm *eligible* và *virtual deadline*?
2. **An toàn hệ thống RT**: Vì sao một vòng lặp `while(1);` trong `SCHED_FIFO` có thể làm treo hoàn toàn thiết bị (nếu tắt RT throttling), còn trong `SCHED_DEADLINE` thì không?
3. **`PREEMPT_RT` nội tại**: Kể tên 3 thay đổi kiến trúc lớn nhất của `PREEMPT_RT` so với kernel tiêu chuẩn và giải thích tại sao spinlock thường không được giữ quá lâu ở kernel thường nhưng vẫn phải tránh giữ `raw_spinlock_t` trong `PREEMPT_RT`.
4. **Thực chiến tối ưu**: Bạn đo `cyclictest` trên CPU 3 thấy `Avg = 8 us` nhưng `Max = 1400 us` xuất hiện rải rác. Liệt kê 4 nguyên nhân phổ biến nhất cần kiểm tra trước tiên.

---

[Trang chính](../../README.md) · [Cơ chế bên trong kernel](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 04.05](../05-real-time-linux/README.md) · [04.07 →](../07-dong-thoi-va-khoa/README.md)
