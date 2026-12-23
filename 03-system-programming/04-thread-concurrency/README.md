# 03.04 · Thread & Concurrency

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.03](../03-process-management/README.md) · [03.05 →](../05-ipc/README.md)

> Mã đối chiếu **B04**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Luồng, tranh chấp và khóa (bài [12](../../02-linux-fundamentals/10-process-thread-signal/README.md), [35](../../04-kernel-internals/07-dong-thoi-va-khoa/README.md)). **Trọng tâm thực hành** · Vòng đời pthread và biến điều kiện.

## Vì sao phải kiểm tra hàng đợi trong vòng while?

Một lần đánh thức chỉ cho luồng cơ hội lấy lại mutex. Trong lúc chờ khóa, luồng khác có thể lấy mất phần tử cuối. Với hai consumer và một phần tử, luồng đến sau phải kiểm tra lại điều kiện dưới khóa rồi chờ tiếp.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Làm chủ lập trình đa luồng trên Linux với POSIX Threads (`pthread`), các cơ chế đồng bộ hóa (Mutex, Semaphore, Spinlock, Condvar, RWLock, Barrier), lập trình lock-free với Atomic & Memory Ordering, phân biệt Thread Safety với Reentrancy, và phòng tránh các lỗi kinh điển (Deadlock, Livelock, Starvation, Priority Inversion).
> **Liên hệ MCU/FreeRTOS**: Một **Thread** trên Linux tương đồng rất gần với một **FreeRTOS Task** — dùng chung toàn bộ Heap, biến toàn cục, File Descriptor và chỉ có Stack + thanh ghi CPU riêng. Tuy nhiên, khác với MCU đơn nhân (nơi tắt ngắt `taskENTER_CRITICAL()` đủ để tránh race), Embedded Linux chạy trên **CPU đa nhân (SMP)** có Out-of-Order Execution và Store Buffer → phải hiểu rõ **Futex**, **Atomic** và **Memory Ordering** chứ không thể chỉ dựa vào `volatile`.

---

## Sơ đồ trực quan: Process vs Thread (Chia sẻ vs Riêng) & Priority Inversion vs Priority Inheritance

![Process vs Thread (Chia sẻ vs Riêng) & Priority Inversion vs Priority Inheritance](diagrams/04-thread-sync-priority-inversion.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/04-thread-sync-priority-inversion.drawio.svg`](diagrams/04-thread-sync-priority-inversion.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Cột trái (Chia sẻ trong 1 Process)**: Mọi thread dùng chung Heap, biến global, FD Table (nguồn gốc Race Condition cần khóa bảo vệ) nhưng có **Stack, thanh ghi CPU, TLS và `errno` riêng**.
- **Góc trên phải (Priority Inversion)**: Task ưu tiên thấp `L` giữ Mutex `M` → Task cao `H` bị chặn → Task trung bình `M` chen ngang chiếm CPU của `L`, khiến `H` bị treo gián tiếp vô thời hạn.
- **Góc dưới phải (Giải pháp Priority Inheritance)**: Khi bật `PTHREAD_PRIO_INHERIT`, `L` tạm thời kế thừa độ ưu tiên của `H` để không bị `M` chen ngang, hoàn thành nhanh vùng găng rồi nhả khóa cho `H` chạy ngay.

---
## 1. Process vs Thread, Pthreads, Lifecycle, Join, Detach, Cancellation & TLS

### Định nghĩa & Cơ chế
- **Process vs Thread**: Trong Linux Kernel, Thread được gọi là LWP (Lightweight Process), tạo bằng `clone()` với cờ `CLONE_VM | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD`.

| Tài nguyên | Dùng chung giữa các Thread trong cùng Process | Riêng biệt cho từng Thread |
|---|---|---|
| Bộ nhớ | `.text`, `.data`, `.bss`, Heap, `mmap` | **Stack**, thanh ghi CPU (PC, SP), **TLS** |
| OS Resources | PID (`tgid`), bảng File Descriptor, Signal handlers, UID/CWD | **TID** (`gettid()`), **Signal Mask**, `errno`, Scheduling policy/priority |

- **Pthreads (`<pthread.h>`, link với `-pthread`)**: Chuẩn POSIX cho đa luồng (trên Linux là thư viện **NPTL** — Native POSIX Thread Library, mô hình ánh xạ 1:1 giữa User Thread và Kernel Task).
- **Thread Lifecycle**: Created (`pthread_create`) → Runnable/Running → Blocked (I/O, mutex, condvar) → Terminated (`return`, `pthread_exit`, hoặc bị cancel) → Reaped (`pthread_join` hoặc tự dọn nếu detached).
- **Join vs Detach**:
  - **Joinable (mặc định)**: Khi thread kết thúc, kernel vẫn giữ stack descriptor và giá trị trả về (giống Zombie process!) cho đến khi luồng khác gọi **`pthread_join(tid, &retval)`** để thu hồi. Quên join gây **rò rỉ bộ nhớ & cạn kiệt giới hạn thread**.
  - **Detached (`pthread_detach(tid)` hoặc `PTHREAD_CREATE_DETACHED`)**: Thread tự giải phóng toàn bộ tài nguyên ngay khi thoát; không thể `pthread_join()` nó được nữa.
- **Thread Cancellation (`pthread_cancel`)**: Yêu cầu dừng một luồng khác. Có 2 chế độ:
  - **Deferred (mặc định)**: Luồng đích chỉ dừng khi chạm tới một **Cancellation Point** (như `read`, `write`, `sleep`, `pthread_cond_wait`, `pthread_testcancel`). An toàn hơn vì cho phép gắn `pthread_cleanup_push/pop` để nhả mutex/free RAM.
  - **Asynchronous (`PTHREAD_CANCEL_ASYNCHRONOUS`)**: Dừng ngay lập tức ở bất kỳ lệnh máy nào → **cực kỳ nguy hiểm**, dễ để lại mutex đang bị khóa vĩnh viễn hoặc hỏng cấu trúc heap `malloc`. Thực tế thường dùng biến cờ atomic (`stop_flag`) thay cho `pthread_cancel`.
- **TLS (Thread-Local Storage)**: Biến toàn cục/static nhưng *mỗi luồng có một bản sao vật lý độc lập* (như biến `errno` trong Linux):
  - `__thread` (GNU extension, C/C++ — chỉ dùng kiểu POD, cực nhanh, truy cập qua thanh ghi đoạn `FS`/`GS` trên x86 hoặc `TPIDR_EL0` trên ARM64).
  - `_Thread_local` (C11) / `thread_local` (C++11 — hỗ trợ constructor/destructor).
  - `pthread_key_create()` / `pthread_setspecific()` / `pthread_getspecific()`: Tạo khóa TLS động lúc runtime kèm hàm destructor khi thread thoát.

### Ví dụ minh họa
```c
#include <pthread.h>
#include <stdio.h>

static __thread int tls_counter = 0;   /* Mỗi thread có bản sao riêng */

static void *worker(void *arg) {
    int id = *(int *)arg;
    tls_counter += id * 10;
    printf("Thread %d: tls_counter=%d\n", id, tls_counter);
    return (void *)(long)tls_counter;
}

int main(void) {
    pthread_t th[2];
    int ids[2] = {1, 2};
    for (int i = 0; i < 2; i++)
        pthread_create(&th[i], NULL, worker, &ids[i]);
    for (int i = 0; i < 2; i++) {
        void *ret = NULL;
        pthread_join(th[i], &ret);
        printf("Joined thread %d, ret=%ld\n", ids[i], (long)ret);
    }
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- Dùng `-pthread` (vừa compile vừa link) thay vì chỉ `-lpthread`, vì `-pthread` bật thêm các macro như `_REENTRANT` đảm bảo `errno` chuyển sang dạng TLS.
- Dùng TLS để lưu buffer tạm cho logger hoặc context kết nối riêng từng worker thread mà không cần khóa mutex.

### Lưu ý & Bẫy thường gặp
- **Bẫy truyền con trỏ biến vòng lặp vào `pthread_create`**: Truyền `&i` trong vòng `for (int i = 0; ...)` gây Race Condition (khi thread mới đọc `*arg`, `i` đã tăng sang giá trị khác). Phải truyền phần tử mảng riêng (`&ids[i]`), ép kiểu giá trị (`(void *)(intptr_t)i`), hoặc `malloc` struct riêng.
- **Kích thước Stack mặc định**: Trên glibc là ~8 MB (tốn virtual address space nếu tạo nhiều thread), nhưng trên **musl libc** (Alpine/OpenWrt) chỉ là **128 KB**! Khai báo mảng lớn trên stack trong thread dễ gây crash trên musl → cấu hình tường minh bằng `pthread_attr_setstacksize()`.

---

## 2. Race Condition, Critical Section, Mutex, Semaphore & Spinlock

### Định nghĩa & Cơ chế
- **Race Condition**: Lỗi xảy ra khi kết quả chương trình phụ thuộc vào thứ tự xen kẽ không xác định của các luồng cùng truy cập dữ liệu dùng chung (ít nhất 1 luồng ghi). Ví dụ `cnt++` gồm 3 bước (Load → Add → Store) không nguyên tử.
- **Critical Section**: Đoạn mã truy cập tài nguyên dùng chung, tại một thời điểm chỉ cho phép tối đa 1 luồng thực thi.
- **Mutex (`pthread_mutex_t`)**: Khóa loại trừ lẫn nhau có khái niệm **Ownership** (chỉ luồng nào `lock` mới được quyền `unlock`).
  - Các loại Mutex (`pthread_mutexattr_settype`):
    - `PTHREAD_MUTEX_NORMAL`: Nhanh nhất; khóa lại cùng mutex bởi chính luồng đang giữ sẽ **deadlock**.
    - `PTHREAD_MUTEX_ERRORCHECK`: Trả mã lỗi `EDEADLK` nếu tự khóa lại, trả `EPERM` nếu luồng khác mở khóa (cực hữu ích khi debug).
    - `PTHREAD_MUTEX_RECURSIVE`: Cho phép cùng 1 luồng khóa nhiều lần (đếm refcount, phải unlock đủ số lần).
  - **Cơ chế Futex (Fast Userspace Mutex)**: Trên Linux, `pthread_mutex_lock()` không lập tức gọi syscall! Ở trường hợp không tranh chấp (uncontended), nó chỉ thực hiện 1 lệnh **atomic CAS ở User Space** (tốn vài ns). Chỉ khi mutex đang bị luồng khác giữ, nó mới gọi syscall `futex(FUTEX_WAIT)` để đưa luồng đi ngủ trong Kernel.
- **Semaphore (`sem_t` — `<semaphore.h>`)**: Bộ đếm nguyên tử hỗ trợ `sem_wait()` (giảm, ngủ nếu = 0) và `sem_post()` (tăng, đánh thức luồng chờ). **Không có Ownership**: luồng A có thể `wait`, luồng B (hoặc thậm chí Signal Handler — `sem_post` là async-signal-safe!) có thể `post`. Dùng để giới hạn số lượng truy cập (Counting Semaphore) hoặc báo hiệu sự kiện (Signaling).
- **Spinlock (`pthread_spinlock_t`)**: Thay vì đi ngủ khi khóa bận, luồng lặp liên tục (**busy-wait**) đốt 100% CPU kiểm tra biến khóa.

| Tiêu chí | Mutex (Futex) | Semaphore | Spinlock |
|---|---|---|---|
| Ownership | Có (luồng lock phải unlock) | Không | Có (quy ước) |
| Khi bị chặn | Ngủ (nhường CPU, tốn context switch) | Ngủ | Đốt 100% CPU (không context switch) |
| Priority Inheritance | **Hỗ trợ** (`PTHREAD_PRIO_INHERIT`) | Không | Không |
| Dùng ở User Space? | **Mặc định ưu tiên số 1** | Cho signaling / resource pool | **Rất hạn chế** (dễ tệ nếu luồng giữ lock bị preempt!) |

### Ví dụ minh họa
```c
pthread_mutex_t mtx = PTHREAD_MUTEX_INITIALIZER;
int shared_total = 0;

void add_value(int v) {
    pthread_mutex_lock(&mtx);
    shared_total += v;           /* Critical Section càng ngắn càng tốt */
    pthread_mutex_unlock(&mtx);
}
```

### Ngữ cảnh dùng trong thực tế
- Dùng **Mutex** để bảo vệ cấu trúc dữ liệu (linked list, ring buffer, trạng thái driver).
- Dùng **Spinlock** trong **Linux Kernel** (khi ở Interrupt Context không được phép sleep, hoặc giữ khóa vài chục ns kèm tắt preemption). Ở User Space, hiếm khi dùng Spinlock trừ các hệ thống Real-Time có **CPU Isolation** (pin 1 thread/1 core) vì nếu luồng đang giữ spinlock bị OS Scheduler đánh văng ra khỏi CPU, luồng chờ sẽ đốt trắng cả timeslice vô ích!

### Lưu ý & Bẫy thường gặp
- **Dùng Binary Semaphore thay Mutex**: Sai lầm hay gặp từ người chuyển từ FreeRTOS. Binary Semaphore không hỗ trợ **Priority Inheritance** và không kiểm tra ownership (luồng khác có thể vô tình `sem_post` phá vỡ mutual exclusion). Bảo vệ dữ liệu hãy dùng **Mutex**.

---

## 3. Condition Variable, Read-Write Lock & Barrier

### Định nghĩa & Cơ chế
- **Condition Variable (`pthread_cond_t`)**: Cho phép một luồng **ngủ chờ** một điều kiện logic trên dữ liệu dùng chung thay vì polling tốn CPU. Luôn đi cặp với một `pthread_mutex_t`:
  - `pthread_cond_wait(&cond, &mtx)` thực hiện **nguyên tử** 2 việc: nhả `mtx` và đưa luồng vào hàng đợi ngủ. Khi được đánh thức bởi `pthread_cond_signal()` (1 luồng) hoặc `pthread_cond_broadcast()` (tất cả), nó tự khóa lại `mtx` trước khi trả về.
  - **Spurious Wakeup (Đánh thức giả)**: Trên Linux/POSIX, `pthread_cond_wait()` có thể tự thức dậy dù không ai gọi `signal` (hoặc luồng khác đã lấy mất dữ liệu trước khi luồng này kịp khóa lại `mtx`). **QUY TẮC BẮT BUỘC**: Luôn kiểm tra điều kiện bằng vòng **`while (!condition)`**, tuyệt đối không dùng `if (!condition)`.
- **Read-Write Lock (`pthread_rwlock_t`)**: Cho phép **nhiều luồng Đọc (`rdlock`) đồng thời**, nhưng khi có luồng **Ghi (`wrlock`)** thì độc quyền hoàn toàn (không có ai đọc hay ghi cùng lúc).
- **Barrier (`pthread_barrier_t`)**: Điểm hẹn đồng bộ — bắt `N` luồng phải chạy đến cùng điểm `pthread_barrier_wait(&bar)` rồi mới đồng loạt đi tiếp sang pha (phase) sau.

### Ví dụ minh họa
Mô hình Producer-Consumer chuẩn với Condition Variable (dùng `CLOCK_MONOTONIC` khi cần timeout):
```c
pthread_mutex_t q_mtx = PTHREAD_MUTEX_INITIALIZER;
pthread_cond_t  q_cv  = PTHREAD_COND_INITIALIZER;
int item_count = 0;

void producer(void) {
    pthread_mutex_lock(&q_mtx);
    item_count++;
    pthread_cond_signal(&q_cv);     /* Có thể gọi trước hoặc sau unlock */
    pthread_mutex_unlock(&q_mtx);
}

void consumer(void) {
    pthread_mutex_lock(&q_mtx);
    while (item_count == 0) {       /* BẮT BUỘC dùng while chống spurious wakeup! */
        pthread_cond_wait(&q_cv, &q_mtx);
    }
    item_count--;
    pthread_mutex_unlock(&q_mtx);
}
```

### Ngữ cảnh dùng trong thực tế
- **Condvar**: Hàng đợi sự kiện (event queue), thread pool chờ tác vụ mới.
- **RWLock**: Bảng định tuyến mạng (routing table), cache cấu hình thiết bị (99% đọc, 1% cập nhật cấu hình).
- **Barrier**: Xử lý ảnh/DSP song song trên đa nhân ARM (mọi luồng hoàn thành bước lọc ảnh 1 trước khi bắt đầu bước 2), hoặc đồng bộ điểm xuất phát khi chạy stress-test/benchmark đa luồng.

### Lưu ý & Bẫy thường gặp
- **Bẫy `pthread_cond_timedwait()` với đồng hồ mặc định**: Mặc định dùng `CLOCK_REALTIME` — nếu NTP/người dùng chỉnh đồng hồ hệ thống lùi lại 1 năm, timeout sẽ bị treo 1 năm! Luôn cấu hình `pthread_condattr_setclock(&attr, CLOCK_MONOTONIC)`.
- **Writer Starvation trên RWLock**: Nếu luồng đọc đến liên tục, luồng ghi có thể bị bỏ đói mãi mãi (Linux hỗ trợ `PTHREAD_RWLOCK_PREFER_WRITER_NONRECURSIVE_NP`). Ngoài ra, RWLock có overhead nội bộ lớn hơn Mutex; nếu critical section rất ngắn, Mutex thường nhanh hơn RWLock.

---

## 4. Atomic Operations, Memory Ordering, Thread Safety & Reentrancy

### Định nghĩa & Cơ chế
- **Atomic Operations (`<stdatomic.h>` trong C11 / `<atomic>` trong C++11)**: Thao tác đọc/ghi/Read-Modify-Write (`fetch_add`, `compare_exchange_strong/weak` — CAS) thực hiện trọn vẹn ở mức phần cứng (vd lệnh `LDXR/STXR` hoặc LSE `LDADD` trên ARM64, `LOCK XADD` trên x86) mà không thể bị xé đôi bởi CPU khác.
- **Memory Ordering**: Compiler và CPU hiện đại (đặc biệt **ARM / RISC-V** có *weak memory model*) tự do **sắp xếp lại thứ tự lệnh đọc/ghi (reordering)** để tăng tốc pipeline/cache. Memory Ordering tạo rào chắn (**Memory Barrier / `dmb ish`** trên ARM) ép thứ tự nhìn thấy của bộ nhớ giữa các nhân CPU:
  - **`memory_order_relaxed`**: Chỉ đảm bảo tính nguyên tử của riêng biến đó, *không* ràng buộc thứ tự với các biến khác (dùng cho biến đếm thống kê `pkt_rx_count`).
  - **`memory_order_release` (ghi) & `memory_order_acquire` (đọc)**: Tạo quan hệ **Synchronizes-With / Happens-Before**. Mọi thao tác ghi *trước* `store(release)` ở Thread A được đảm bảo nhìn thấy hoàn toàn bởi mọi thao tác đọc *sau* `load(acquire)` ở Thread B (dùng cho Lock-free SPSC Ring Buffer, publish con trỏ dữ liệu).
  - **`memory_order_seq_cst`** (mặc định): Nhất quán tuần tự toàn cục — dễ suy luận nhất nhưng tốn barrier nặng nhất trên ARM.
- **Phân biệt rõ Thread Safety vs Reentrancy** (câu hỏi phỏng vấn Senior kinh điển!):

| Khái niệm | Định nghĩa chuẩn | Liên hệ |
|---|---|---|
| **Thread-Safe** | An toàn khi nhiều **luồng khác nhau** gọi đồng thời (thường bảo vệ dữ liệu dùng chung bằng **Mutex**). | Một hàm dùng Mutex nội bộ là Thread-Safe nhưng **KHÔNG Reentrant** (nếu Signal ngắt chính luồng đang giữ Mutex rồi gọi lại hàm đó → **Deadlock**!). |
| **Reentrant** | Có thể bị ngắt giữa chừng (bởi Signal/ISR hoặc đệ quy) và được **gọi lại (re-enter)** trước khi lần gọi trước kết thúc mà vẫn đúng kết quả. Điều kiện: *không dùng dữ liệu static/global dùng chung, không gọi hàm non-reentrant (như `malloc`), không giữ lock tĩnh*. | Mọi hàm thuần Reentrant đều mặc nhiên Thread-Safe (trên các tham số cục bộ), nhưng ngược lại **KHÔNG đúng**! |

### Ví dụ minh họa
Publish dữ liệu không cần Mutex bằng **Acquire-Release** (an toàn trên cả ARM64 weak memory model):
```c
#include <stdatomic.h>

static int payload = 0;
static atomic_int ready = 0;

/* Thread Producer (Core 0) */
void publish(int val) {
    payload = val;                                      /* 1. Ghi dữ liệu trước */
    atomic_store_explicit(&ready, 1, memory_order_release); /* Barrier: cấm đẩy (1) xuống sau dòng này */
}

/* Thread Consumer (Core 1) */
int consume(void) {
    while (!atomic_load_explicit(&ready, memory_order_acquire)) { /* Barrier: cấm đẩy (2) lên trước dòng này */
        /* spin hoặc yield */
    }
    return payload;                                     /* 2. Chắc chắn thấy giá trị mới của payload */
}
```
Ví dụ hàm C chuẩn không Thread-Safe/Reentrant và phiên bản thay thế an toàn:
- `strtok()` (dùng con trỏ `static` nội bộ) → dùng **`strtok_r()`**.
- `localtime()` / `gmtime()` → dùng **`localtime_r()`** / **`gmtime_r()`**.
- `rand()` → dùng **`rand_r()`** hoặc `/dev/urandom` (`getrandom()`).

### Ngữ cảnh dùng trong thực tế
- Lock-free Single-Producer Single-Consumer (**SPSC**) Ring Buffer truyền frame audio/video/CAN tốc độ cao giữa 2 thread trên Embedded ARM mà không tốn syscall hay lock contention.

### Lưu ý & Bẫy thường gặp
- **Bẫy `volatile` trong C/C++**: `volatile` trên MCU dùng cho thanh ghi MMIO (ngăn compiler tối ưu xóa lệnh đọc/ghi). Trong đa luồng SMP trên Linux, **`volatile` KHÔNG đảm bảo Atomicity và KHÔNG sinh Memory Barrier phần cứng**! Tuyệt đối dùng `stdatomic.h` / `std::atomic`, không dùng `volatile` để đồng bộ thread.

---

## 5. Deadlock, Livelock, Starvation, Priority Inversion & Thread Pool

### Định nghĩa & Cơ chế
- **Deadlock (Khóa chết)**: Tập các luồng chờ lẫn nhau tạo thành chu trình kín, không ai chạy tiếp được. Xảy ra khi thỏa đủ **4 điều kiện Coffman**: (1) Mutual Exclusion, (2) Hold and Wait, (3) No Preemption, (4) Circular Wait.
  - *Cách phá kinh điển nhất*: Phá Circular Wait bằng **Lock Ordering** — mọi luồng luôn khóa Mutex theo cùng một thứ tự cố định (luôn lock `A` trước `B`), hoặc dùng `pthread_mutex_trylock()` kèm backoff.
- **Livelock**: Các luồng không bị block (vẫn chạy tốn CPU) nhưng liên tục đổi trạng thái nhường nhau qua lại mà không ai tiến triển được (giống 2 người tránh nhau ở hành lang). Khắc phục: thêm **random backoff** trước khi thử lại.
- **Starvation (Bỏ đói)**: Một luồng hợp lệ không bao giờ nhận được CPU hoặc khóa do các luồng ưu tiên cao hơn hoặc khóa không công bằng (unfair lock) chiếm dụng liên tục.
- **Priority Inversion (Đảo ngược độ ưu tiên — kinh điển trên RTOS & RT Linux)**:
  - Luồng ưu tiên thấp **L** đang giữ Mutex `M`.
  - Luồng ưu tiên cao **H** cần Mutex `M` nên phải ngủ chờ **L**.
  - Luồng ưu tiên trung bình **M_mid** (không liên quan tới `M`) xuất hiện và chiếm CPU của **L** → **L** không thể chạy xong để nhả khóa → **H** bị trì hoãn vô hạn bởi **M_mid**! (Nguyên nhân sự cố tàu Mars Pathfinder năm 1997).
  - **Giải pháp trên Linux**: Dùng **Priority Inheritance (PI) Mutex** (`PTHREAD_PRIO_INHERIT`). Khi **H** chờ khóa do **L** giữ, Kernel tạm thời nâng độ ưu tiên của **L** lên bằng **H** để **L** vượt mặt **M_mid**, chạy nhanh ra khỏi critical section rồi nhả khóa cho **H**.
- **Thread Pool**: Khởi tạo sẵn một số lượng cố định `N` worker thread (thường bằng số nhân CPU với tác vụ CPU-bound) lấy công việc từ một Task Queue chung (Mutex + Condvar). Tránh chi phí tạo/hủy thread liên tục khi request đến dồn dập và kiểm soát trần tiêu thụ RAM/CPU trên board nhúng.

### Ví dụ minh họa
Cấu hình **Priority Inheritance Mutex** trên Embedded Linux Real-Time:
```c
#include <pthread.h>

void init_pi_mutex(pthread_mutex_t *mtx) {
    pthread_mutexattr_t attr;
    pthread_mutexattr_init(&attr);
    pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT); /* Chống Priority Inversion */
    pthread_mutex_init(mtx, &attr);
    pthread_mutexattr_destroy(&attr);
}
```
Kiến trúc **Thread Pool** tối giản:
```
[Client / epoll] ──push(task)──► [ Task Queue (Mutex + Condvar) ]
                                    ├──► Worker Thread 1 (CPU 0)
                                    ├──► Worker Thread 2 (CPU 1)
                                    └──► Worker Thread N (CPU N-1)
```

### Ngữ cảnh dùng trong thực tế
- Gateway IoT / Edge AI Camera: `epoll` thread nhận gói tin hoặc frame từ V4L2, đẩy job vào Thread Pool (4 worker tương ứng 4 nhân Cortex-A53) để giải mã/xử lý song song mà không tạo hàng nghìn thread làm sập RAM.
- Robot / Automotive Linux (`SCHED_FIFO` + `PREEMPT_RT`): Mọi mutex chia sẻ giữa luồng điều khiển thời gian thực và luồng telemetry ưu tiên thấp bắt buộc bật `PTHREAD_PRIO_INHERIT`.

### Lưu ý & Bẫy thường gặp
- **False Sharing (Chia sẻ giả trên Cache Line)**: Hai biến độc lập `counter_th0` và `counter_th1` khai báo cạnh nhau nằm trên cùng 1 **Cache Line 64 byte**. Dù 2 luồng không chạm vào biến của nhau, giao thức cache coherency (MESI) vẫn liên tục đẩy cache line qua lại giữa 2 nhân CPU làm giảm tốc độ 5–10 lần! Khắc phục: căn chỉnh `alignas(64)` (`__attribute__((aligned(64)))`).
- **Tự hủy Thread Pool không sạch**: Khi shutdown, cần đặt `stop = true` dưới mutex, gọi `pthread_cond_broadcast()` (không phải `signal`!), rồi `pthread_join()` tất cả worker trước khi hủy mutex/queue.

---

## Kinh nghiệm nâng cao & Đào sâu
- **Công cụ phát hiện lỗi Concurrency ngay trên Host trước khi đưa lên Board**:
  - Biên dịch với **ThreadSanitizer (`-fsanitize=thread -g`)**: Phát hiện Data Race và Deadlock tiềm ẩn ngay lúc chạy test với độ chính xác cực cao (nhanh hơn nhiều so với Valgrind Helgrind).
  - Dùng `gdb` gắn vào tiến trình bị treo Deadlock: chạy `thread apply all bt` để thấy ngay luồng nào đang chờ ở `__lll_lock_wait` (futex) và soi trường `mtx.__data.__owner` để chỉ mặt đặt tên đúng TID đang ôm khóa không chịu nhả!
- **Giảm Lock Contention theo tư duy thiết kế**: Trước khi tối ưu loại khóa (Mutex vs Spinlock vs Lock-free), hãy giảm *nhu cầu khóa*:
  1. Thu nhỏ tối đa Critical Section (tuyệt đối không thực hiện I/O mạng/đĩa hay `sleep` khi đang giữ Mutex).
  2. Dùng **Lock Striping / Sharding** (chia 1 hash table lớn thành 16 bucket với 16 mutex độc lập) hoặc mô hình **Actor / Message Passing** (mỗi thread sở hữu dữ liệu riêng, giao tiếp qua queue).
- **Tránh `pthread_cond_signal` trong khi giữ Mutex (Hurry up and wait)**: Trên thực tế Linux Futex có tối ưu **wait morphing** (chuyển luồng từ hàng đợi condvar sang hàng đợi mutex mà không đánh thức sớm), nhưng gọi `pthread_cond_signal()` sau khi `unlock` đôi khi vẫn gọn và an toàn (miễn không có nguy cơ đối tượng `cond` bị hủy ngay sau unlock).

---

## Tự kiểm tra nhanh
1. Giải thích cách hoạt động của **Futex** bên dưới `pthread_mutex_lock()`. Tại sao Mutex trên Linux lại nhanh trong trường hợp không tranh chấp (uncontended)?
2. Tại sao với `pthread_cond_wait()` bắt buộc phải kiểm tra điều kiện bằng vòng `while (!ready)` thay vì `if (!ready)`, và tại sao cần đặt `CLOCK_MONOTONIC` cho `pthread_cond_timedwait()`?
3. Lấy một ví dụ cụ thể về một hàm **Thread-Safe nhưng KHÔNG Reentrant**. Tại sao dùng `volatile` không thể thay thế `stdatomic.h` trên CPU ARM đa nhân?
4. Mô tả kịch bản xảy ra **Priority Inversion** với 3 luồng (H, M, L) và giải thích cách `PTHREAD_PRIO_INHERIT` hóa giải vấn đề này trong Linux Kernel.
5. Hai luồng chạy trên 2 nhân CPU tăng hai biến đếm hoàn toàn độc lập `a[0]++` và `a[1]++` nhưng hiệu năng tụt thảm hại so với chạy đơn luồng. Hiện tượng gì đang xảy ra ở mức phần cứng và cách khắc phục trong C/C++?

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.03](../03-process-management/README.md) · [03.05 →](../05-ipc/README.md)
