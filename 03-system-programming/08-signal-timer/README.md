# 03.08 · Signal & Timer

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.07](../07-filesystem-file-io/README.md) · [03.09 →](../09-io-multiplexing-event-driven/README.md)

> Mã đối chiếu **B08**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Signal và thời gian (bài [12](../../02-linux-fundamentals/10-process-thread-signal/README.md), [20](../../04-kernel-internals/05-real-time-linux/README.md)). **Trọng tâm thực hành** · Tích hợp timerfd vào vòng lặp.

## Một lần thức dậy có tương ứng một chu kỳ?

Timerfd định kỳ lưu số lần hết hạn từ lần đọc trước. Nếu đặt chu kỳ 10 ms và lần đầu đọc sau 35 ms tính từ lúc đặt, thường nhận giá trị 3 qua bộ đếm 64 bit. Chương trình cần quyết định xử lý bù hay bỏ mẫu cũ.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Nếu trên MCU/FreeRTOS bạn quen với **Interrupt (ISR)** cắt ngang luồng thực thi chính và **Hardware/Software Timer** định kỳ, thì trên Linux user-space, **Signal** chính là "ngắt phần mềm" (software interrupt) gửi tới tiến trình, còn **POSIX Timer / `timerfd`** là bộ định thời chính xác do kernel cấp. Tuy nhiên, viết sai Signal Handler hoặc chọn sai loại Clock là hai nguồn gốc hàng đầu gây deadlock âm thầm và trượt chu kỳ (drift) trên các daemon Embedded Linux.

---

## Sơ đồ trực quan: Luồng gửi Signal truyền thống & Kiến trúc thống nhất signalfd / timerfd + epoll

![Luồng gửi Signal truyền thống & Kiến trúc thống nhất signalfd / timerfd + epoll](diagrams/08-signal-timer-eventloop.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/08-signal-timer-eventloop.drawio.svg`](diagrams/08-signal-timer-eventloop.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trái (Mô hình Signal bất đồng bộ)**: Signal đến sẽ nằm ở Pending (Standard gộp trùng, Real-Time xếp hàng) và bị giữ lại nếu nằm trong Signal Mask. Khi chạy Async Signal Handler, gọi hàm không an toàn (`printf`/`malloc`/mutex) rất dễ tự gây **Deadlock**.
- **Nửa phải (Kiến trúc hiện đại khuyến nghị)**: Chặn toàn bộ signal bằng `pthread_sigmask()`, biến signal thành **`signalfd`** và bộ định thời thành **`timerfd`** (`CLOCK_MONOTONIC`), rồi gom tất cả vào **một vòng `epoll_wait()` duy nhất** — xử lý hoàn toàn đồng bộ, sạch sẽ và an toàn 100%.

---
## 1. Signal Handler, `signal()`, `sigaction()`, `kill()` và `raise()`

### Định nghĩa & Cơ chế
- **Signal**: Thông báo bất đồng bộ từ Kernel (lỗi phần cứng `SIGSEGV`, `SIGBUS`, `SIGFPE`; sự kiện hệ thống `SIGCHLD`, `SIGPIPE`, `SIGALRM`) hoặc từ tiến trình khác (`SIGTERM`, `SIGINT`, `SIGHUP`, `SIGUSR1`, `SIGKILL`).
  - Khi một tín hiệu không bị chặn (unblocked) được giao, kernel tạm dừng luồng thực thi user-space, lưu ngữ cảnh lên stack (tạo signal frame) và nhảy vào **Signal Handler**; khi handler kết thúc, gọi `sigreturn` quay về điểm bị ngắt.
  - Hai tín hiệu **không thể bắt (catch), không thể bỏ qua (ignore), không thể chặn (block)**: **`SIGKILL` (9)** và **`SIGSTOP` (19)**.
- **Vì sao PHẢI dùng `sigaction()` thay cho `signal()`**:
  - Hàm `signal()` cổ điển có hành vi **không đồng nhất (non-portable)** giữa các họ Unix (trên System V cũ, handler tự reset về `SIG_DFL` ngay khi vừa chạy xong → tạo race condition mất tín hiệu thứ 2; không kiểm soát được việc tự động restart syscall hay mask tín hiệu trong lúc handler chạy).
  - **`sigaction()`** chuẩn hóa hoàn toàn theo POSIX và cung cấp các cờ thiết yếu:
    - `sa_mask`: Tập tín hiệu tự động bị chặn thêm trong suốt thời gian handler đang chạy (mặc định bản thân tín hiệu hiện tại cũng bị chặn để tránh re-entry).
    - **`SA_RESTART`**: Yêu cầu kernel tự động khởi động lại một số blocking syscall (`read`, `write`, `waitpid`, `accept`) thay vì trả lỗi `EINTR`. *(Lưu ý: `epoll_wait`, `poll`, `nanosleep`, `connect` vẫn trả `EINTR` dù bật `SA_RESTART`!).*
    - **`SA_SIGINFO`**: Kích hoạt dạng handler 3 tham số `void handler(int sig, siginfo_t *info, void *ucontext)` để lấy thông tin chi tiết (PID/UID người gửi `si_pid`, địa chỉ lỗi `si_addr`, hoặc payload `si_value` của Real-time Signal).
    - **`SA_NOCLDWAIT`**: Với `SIGCHLD`, tự động dọn tiến trình con kết thúc mà không tạo Zombie.
- **Gửi tín hiệu**:
  - **`kill(pid, sig)`**: Gửi signal tới tiến trình `pid` (`pid > 0`), toàn bộ process group (`pid == 0` hoặc `pid < -1`), hoặc kiểm tra tiến trình còn sống hay không mà không gửi tín hiệu thật bằng **`kill(pid, 0)`**.
  - **`raise(sig)`**: Tự gửi tín hiệu cho chính thread gọi hàm (tương đương `pthread_kill(pthread_self(), sig)`).
  - **`sigqueue(pid, sig, union sigval)`**: Gửi tín hiệu kèm payload (int hoặc pointer) — đặc biệt hữu ích với Real-time Signal.

### Ví dụ minh họa
```c
/* Cài đặt Signal Handler chuẩn mực bằng sigaction() để tắt daemon êm ái */
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

static volatile sig_atomic_t g_stop = 0;

static void on_term(int sig, siginfo_t *info, void *ucontext) {
    (void)sig; (void)info; (void)ucontext;
    g_stop = 1; /* Chỉ thao tác biến sig_atomic_t - tuyệt đối an toàn! */
}

int main(void) {
    struct sigaction sa = {0};
    sa.sa_sigaction = on_term;
    sa.sa_flags = SA_SIGINFO; /* Không dùng SA_RESTART để read/pause thoát ngay */
    sigemptyset(&sa.sa_mask);

    sigaction(SIGINT,  &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);

    while (!g_stop) {
        pause(); /* Ngủ chờ tín hiệu */
    }
    puts("Graceful shutdown completed.");
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- **Graceful Shutdown & Reload**: `systemd` gửi `SIGTERM` (chờ vài giây trước khi gửi `SIGKILL`) để daemon flush dữ liệu xuống Flash, đóng socket sạch sẽ; gửi `SIGHUP` để nạp lại cấu hình mà không cần khởi động lại tiến trình.

### Lưu ý & Bẫy thường gặp
- **Bẫy quên `volatile sig_atomic_t`**: Nếu chỉ khai báo `int g_stop = 0;`, compiler tối ưu `-O2` sẽ đọc `g_stop` vào thanh ghi 1 lần duy nhất → vòng lặp `while (!g_stop)` treo vĩnh viễn dù handler đã sửa biến!

---

## 2. Signal Mask, Pending Signal, Real-time Signal, Async-Signal Safety và `signalfd`

### Định nghĩa & Cơ chế
- **Signal Mask & Pending Signal**:
  - Mỗi thread sở hữu một **Signal Mask** riêng (bitmask các tín hiệu đang bị tạm chặn — blocked). Dùng **`sigprocmask()`** cho chương trình đơn luồng, và bắt buộc dùng **`pthread_sigmask()`** trong chương trình đa luồng.
  - Khi một tín hiệu bị block gửi tới, nó không bị mất ngay mà được đánh dấu vào tập **Pending Signal** (kiểm tra bằng `sigpending()`). Ngay khi thread gỡ block (unblock), tín hiệu mới được giao.
- **Standard Signal vs Real-time Signal (`SIGRTMIN`..`SIGRTMAX`)**:
  - **Standard Signal (`1..31`)**: Lưu dạng **bitmask** → **KHÔNG xếp hàng (not queued)**! Nếu gửi 5 lần `SIGUSR1` khi đang bị block, kernel chỉ ghi nhận 1 bit và giao **đúng 1 lần** (mất 4 lần kia), thứ tự giao không xác định.
  - **Real-time Signal (`SIGRTMIN` đến `SIGRTMAX`, thường 34..64)**:
    1. **Có hàng đợi (Queued)**: Gửi $N$ lần qua `sigqueue()` sẽ giao đủ $N$ lần (tối đa theo giới hạn `RLIMIT_SIGPENDING`).
    2. **Có thứ tự ưu tiên**: Tín hiệu số nhỏ hơn (`SIGRTMIN`) luôn được giao trước số lớn hơn; cùng số giao theo FIFO.
    3. **Mang theo Payload**: Kèm giá trị `union sigval` (`sival_int` hoặc `sival_ptr`) đọc qua `info->si_value`.
- **Async-Signal Safety (Quy tắc sống còn!)**:
  - Signal Handler có thể nhảy vào **bất kỳ lệnh máy nào** — kể cả khi chương trình chính đang ở giữa hàm `malloc()` hoặc `printf()` và **đang giữ mutex nội bộ của heap/stdio**!
  - Nếu handler cũng gọi `printf()`, `malloc()`, `free()`, `syslog()`, hay `pthread_mutex_lock()` → **Self-Deadlock vĩnh viễn** hoặc hỏng bộ nhớ heap!
  - Trong Signal Handler **CHỈ ĐƯỢC GỌI các hàm Async-Signal-Safe** (xem `man 7 signal-safety`): `write()`, `_exit()`, `sem_post()`, thao tác trên `volatile sig_atomic_t`, hoặc ghi 1 byte vào **self-pipe / `eventfd`**.
- **`signalfd()` (Linux-specific — Cách làm hiện đại nhất)**:
  - Block các tín hiệu cần xử lý bằng `sigprocmask`/`pthread_sigmask`, rồi tạo một File Descriptor bằng **`signalfd(-1, &mask, SFD_NONBLOCK | SFD_CLOEXEC)`**.
  - Thay vì bị cắt ngang bất đồng bộ vào handler đầy rủi ro, tín hiệu biến thành **dữ liệu `struct signalfd_siginfo` đọc đồng bộ qua `read()`** và gắn trực tiếp vào **`epoll_wait()`** chung với socket, UART và timer! Bên trong nhánh xử lý của event loop, bạn được tự do gọi `printf()`, `malloc()`, mutex bình thường.

```
[Cách cũ - nguy hiểm]  Signal ---> Cắt ngang bất kỳ đâu ---> Handler (cấm malloc/printf/mutex!)
[Cách mới - signalfd]  Signal (blocked) ---> signalfd FD ---> epoll_wait() ---> Xử lý đồng bộ an toàn!
```

### Ví dụ minh họa
```c
/* Dùng signalfd tích hợp gọn gàng vào Event Loop (an toàn tuyệt đối, không dùng handler) */
#include <signal.h>
#include <sys/signalfd.h>
#include <stdio.h>
#include <unistd.h>

int create_signal_fd(void) {
    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGINT);
    sigaddset(&mask, SIGTERM);
    /* BẮT BUỘC block tín hiệu trước, nếu không hành vi mặc định sẽ giết process */
    pthread_sigmask(SIG_BLOCK, &mask, NULL);
    return signalfd(-1, &mask, SFD_NONBLOCK | SFD_CLOEXEC);
}

/* Khi epoll báo sfd readable: */
void handle_signal_fd(int sfd) {
    struct signalfd_siginfo fdsi;
    if (read(sfd, &fdsi, sizeof(fdsi)) == sizeof(fdsi)) {
        printf("Received signal %u from PID %u\n", fdsi.ssi_signo, fdsi.ssi_pid);
    }
}
```

### Ngữ cảnh dùng trong thực tế
- **Multi-threaded Daemon trên Embedded Linux**: Khởi đầu `main()` trước khi `pthread_create()` bất kỳ thread nào, gọi `pthread_sigmask(SIG_BLOCK, ...)` để **mọi thread con tự động kế thừa mask chặn signal**, sau đó xử lý tập trung bằng 1 `signalfd` trên main event loop (hoặc 1 thread chuyên gọi `sigwait()`).

### Lưu ý & Bẫy thường gặp
- **Bẫy đa luồng với Signal**: Một signal gửi ở mức process (`kill(pid, SIGTERM)`) sẽ được kernel giao cho **một thread bất kỳ không block tín hiệu đó**. Nếu bạn không block signal ở tất cả worker thread, tín hiệu sẽ rơi ngẫu nhiên vào worker thread thay vì `signalfd` của main thread!
- **Lưu ý `errno` trong handler**: Nếu bắt buộc dùng handler truyền thống có gọi `write()`, phải lưu `int saved_errno = errno;` đầu handler và khôi phục `errno = saved_errno;` trước khi return, kẻo làm sai giá trị `errno` của code chính đang chạy dở.

---

## 3. Cơ Chế Timer: `alarm()`, `setitimer()`, POSIX Timer và `timerfd`

### Định nghĩa & Cơ chế
Linux trải qua 4 thế hệ Timer API từ thô sơ đến hiện đại:

| API | Độ phân giải | Số lượng / Process | Cơ chế thông báo | Chọn loại Clock | Khuyến nghị |
|---|---|---|---|---|---|
| **`alarm(sec)`** | Giây (1s) | Chỉ 1 | `SIGALRM` | Real-time (cố định) | Chỉ dùng script/demo đơn giản |
| **`setitimer()`** | Micro giây (µs) | 3 (`ITIMER_REAL`, `VIRTUAL`, `PROF`) | `SIGALRM` / `SIGVTALRM` / `SIGPROF` | Cố định | Legacy (POSIX khuyến nghị bỏ) |
| **POSIX Timer (`timer_create`/`timer_settime`)** | Nano giây (ns) | Nhiều timer độc lập | Signal (`SIGEV_SIGNAL`), Thread (`SIGEV_THREAD`), hoặc không | **`CLOCK_MONOTONIC`**, `CLOCK_REALTIME`... | Tốt cho hệ thống portable POSIX |
| **`timerfd` (`timerfd_create`/`timerfd_settime`)** | Nano giây (ns) | Nhiều (giới hạn FD) | **File Descriptor** (tích hợp `epoll`) | **`CLOCK_MONOTONIC`**, `CLOCK_BOOTTIME`... | **Ưu tiên số 1 trên Linux hiện đại!** |

- **`alarm()` / `setitimer()`**: Dùng chung tín hiệu `SIGALRM` toàn tiến trình nên rất dễ đụng độ với thư viện khác (như `sleep()`). `ITIMER_REAL` đếm thời gian thực, `ITIMER_VIRTUAL` chỉ đếm thời gian CPU chạy ở User Mode, `ITIMER_PROF` đếm cả User + Kernel Mode (dùng cho profiler).
- **POSIX Timer (`timer_create`, `timer_settime`, `timer_gettime`, `timer_getoverrun`, link `-lrt`)**: Hỗ trợ one-shot (`it_interval = 0`) lẫn periodic (`it_interval > 0`) độ chính xác nanosecond (dựa trên kernel **hrtimer**). Nếu process bận bỏ lỡ nhiều nhịp timer, dùng `timer_getoverrun()` để biết số nhịp bị trễ.
- **`timerfd` (`timerfd_create`, `timerfd_settime`)**: Biến timer thành một **File Descriptor** (tương đương gần nhất về tính linh hoạt với Software Timer trên FreeRTOS nhưng không cần callback bất đồng bộ).
  - Khi hết hạn, FD trở nên readable trong `epoll_wait()`.
  - `read(tfd, &expirations, sizeof(uint64_t))` trả về **số lần timer đã nổ kể từ lần đọc trước** (tự động báo overrun!) và xóa trạng thái readable.

### Ví dụ minh họa
```c
/* Periodic Timer 100ms bằng timerfd (CLOCK_MONOTONIC) - sẵn sàng cho epoll */
#include <stdint.h>
#include <stdio.h>
#include <sys/timerfd.h>
#include <unistd.h>

int main(void) {
    int tfd = timerfd_create(CLOCK_MONOTONIC, TFD_CLOEXEC);
    struct itimerspec its = {
        .it_value    = { .tv_sec = 0, .tv_nsec = 100 * 1000 * 1000 }, /* Nổ lần đầu sau 100ms */
        .it_interval = { .tv_sec = 0, .tv_nsec = 100 * 1000 * 1000 }, /* Lặp mỗi 100ms */
    };
    timerfd_settime(tfd, 0, &its, NULL);

    for (int i = 0; i < 5; ++i) {
        uint64_t exp = 0;
        if (read(tfd, &exp, sizeof(exp)) == sizeof(exp)) {
            printf("Tick %d (expirations=%llu)\n", i + 1, (unsigned long long)exp);
        }
    }
    close(tfd);
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- **Single-threaded Event-Driven Daemon**: Gộp TCP/UDP socket + Netlink socket + `signalfd` + `timerfd` (watchdog kick, heartbeat, TCP reconnect backoff) vào **một vòng lặp `epoll_wait()` duy nhất** → loại bỏ hoàn toàn race condition đa luồng và lỗi Async-Signal Safety.

### Lưu ý & Bẫy thường gặp
- **Bẫy quên `read()` trên `timerfd` ở chế độ `epoll` Level-Triggered**: Nếu không `read()` 8 byte `uint64_t` sau khi `timerfd` kích hoạt, `epoll_wait()` sẽ trả về liên tục không ngừng làm CPU ăn 100%!
- **Tránh `SIGEV_THREAD` của POSIX Timer trong vòng lặp tần suất cao**: glibc cài đặt `SIGEV_THREAD` bằng cách tạo thread mới hoặc điều phối helper thread rất tốn overhead, không phù hợp chu kỳ mili-giây.

---

## 4. Các Loại Clock và Sleep Chính Xác (`nanosleep` / `clock_nanosleep`)

### Định nghĩa & Cơ chế
Chọn đúng nguồn đồng hồ trong `clock_gettime()`, `timerfd_create()`, `pthread_condattr_setclock()` là yếu tố quyết định độ tin cậy của thiết bị nhúng không có pin RTC hoặc có đồng bộ NTP:

| Loại Clock | Điểm mốc & Đặc tính | Nhảy giật khi NTP / `date -s`? | Đếm khi hệ thống Suspend? | Dùng khi nào? |
|---|---|---|---|---|
| **`CLOCK_REALTIME`** | Unix Epoch (1970-01-01), giờ lịch (wall-clock) | **CÓ** (nhảy tiến hoặc **nhảy lùi**!) | Có | Ghi timestamp log, giao thức cần ngày giờ thật (TLS/JWT/HTTP) |
| **`CLOCK_MONOTONIC`** | Thời điểm bất kỳ (thường lúc boot), luôn tăng đơn điệu | Không nhảy giật (chỉ chỉnh tốc độ nhẹ - slew bởi NTP) | **Không** (dừng khi suspend) | **Mặc định cho mọi timeout, đo latency, chu kỳ điều khiển, watchdog** |
| **`CLOCK_MONOTONIC_RAW`** | Bộ đếm phần cứng thuần (TSC/ARM Generic Timer) | **Hoàn toàn không** chịu ảnh hưởng NTP | Không | Đo đạc benchmark siêu ngắn, đồng bộ phần cứng thuần |
| **`CLOCK_BOOTTIME`** | Như `CLOCK_MONOTONIC` nhưng **cộng cả thời gian ngủ Suspend** | Không nhảy giật | **CÓ** | Thiết bị IoT chạy pin (suspend-to-RAM), lịch báo thức/timeout xuyên giấc ngủ |

- **`nanosleep(req, rem)`**: Ngủ theo thời gian **tương đối (relative)** (dựa trên `CLOCK_MONOTONIC`). Nếu bị signal ngắt (`EINTR`), kernel ghi phần thời gian còn lại vào `rem` để chương trình tự ngủ tiếp.
  - **Vấn đề Tích lũy sai số (Cumulative Drift)**: Nếu trong vòng lặp điều khiển 10ms bạn làm: `do_work()` (tốn 2ms) → `nanosleep(10ms)` → chu kỳ thực tế là **12ms**, sau 1000 chu kỳ bị trễ hẳn 2 giây!
- **`clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next_wakeup, NULL)`**:
  - Ngủ tới **mốc thời gian tuyệt đối (`TIMER_ABSTIME`)** — tương đương trực tiếp với **`vTaskDelayUntil()`** trong FreeRTOS!
  - Cộng dồn `next_wakeup += PERIOD` ở mỗi vòng lặp: dù `do_work()` mất 1ms hay 3ms, hay bị `EINTR` cắt ngang phải gọi lại `clock_nanosleep()`, mốc đánh thức kế tiếp vẫn **không bao giờ bị drift**!

### Ví dụ minh họa
```c
/* Vòng lặp chu kỳ 10ms KHÔNG DRIFT bằng clock_nanosleep(TIMER_ABSTIME) */
#include <errno.h>
#include <time.h>

static void add_ns(struct timespec *ts, long ns) {
    ts->tv_nsec += ns;
    while (ts->tv_nsec >= 1000000000L) {
        ts->tv_nsec -= 1000000000L;
        ts->tv_sec  += 1;
    }
}

void periodic_control_loop(void) {
    struct timespec next;
    clock_gettime(CLOCK_MONOTONIC, &next);

    for (int i = 0; i < 100; ++i) {
        add_ns(&next, 10 * 1000 * 1000); /* +10 ms */
        /* Ngủ chính xác đến mốc tuyệt đối, tự retry nếu dính EINTR */
        while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL) == EINTR) {}
        /* Thực hiện tác vụ điều khiển / đọc cảm biến ở đây */
    }
}
```

### Ngữ cảnh dùng trong thực tế
- **Board Embedded không có pin RTC**: Lúc mới khởi động năm là `1970-01-01`. Khi có mạng, NTP đồng bộ nhảy vọt lên `2026` (+56 năm!). Nếu bạn dùng `CLOCK_REALTIME` cho `pthread_cond_timedwait()` hoặc tính timeout kết nối, mọi timeout sẽ **hết hạn đồng loạt hoặc treo 56 năm** nếu giờ bị kéo lùi! Bắt buộc dùng **`CLOCK_MONOTONIC`**.

### Lưu ý & Bẫy thường gặp
- **Timer Slack (Độ trễ gom nhóm tiết kiệm điện)**: Trên Linux mặc định (với tiến trình `SCHED_OTHER`), kernel tự động cộng thêm **50 µs `timer_slack`** để gom nhiều timer thức dậy cùng lúc giảm đánh thức CPU. Nếu cần độ chính xác µs cho tác vụ Real-time, hãy đặt `prctl(PR_SET_TIMERSLACK, 1)` hoặc chạy dưới policy `SCHED_FIFO`/`SCHED_RR` (kernel tự bỏ slack).
- **VDSO (`clock_gettime` siêu nhanh)**: Trên Linux hiện đại (x86_64, ARM64), `clock_gettime(CLOCK_MONOTONIC)` được ánh xạ qua **vDSO** (chạy hoàn toàn ở user-space đọc trực tiếp thanh ghi bộ đếm CPU, chỉ mất **~15–30 ns**, không tốn syscall context switch!).

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Bên dưới Timer trong Linux Kernel**:
   - Kernel có 2 tầng timer: **Wheel Timer** (độ phân giải theo jiffies/tick 1–10ms, dùng cho TCP timeout hàng triệu kết nối) và **hrtimer (High-Resolution Timer)** dựa trên Red-Black Tree + phần cứng oneshot tickless (`NO_HZ`), cho độ phân giải nanosecond — toàn bộ `nanosleep`, POSIX Timer và `timerfd` đều chạy trên `hrtimer`.
2. **Độ trễ đánh thức (Wakeup Jitter) không chỉ phụ thuộc Timer**:
   - `timerfd` hay `clock_nanosleep` chỉ đảm bảo luồng chuyển sang trạng thái `TASK_RUNNING` đúng hạn; thời điểm luồng **thực sự được chạy trên CPU** còn phụ thuộc vào **Scheduler Latency** (trên Linux thường có thể bị trễ 1–20 ms khi tải nặng; muốn giữ jitter < 50 µs phải kết hợp `SCHED_FIFO` + `mlockall()` + kernel `PREEMPT_RT`, xem Bài 09).
3. **Bắt lỗi `SIGSEGV` / `SIGABRT` lấy Backtrace trên board không có core dump**:
   - Trên thiết bị nhúng dung lượng Flash nhỏ tắt core dump, có thể cài handler với **`SA_ONSTACK`** + `sigaltstack()` (để bắt được cả lỗi **Stack Overflow**!) và chỉ dùng các hàm an toàn ghi `backtrace_symbols_fd()` trực tiếp ra FD log trước khi `_exit()`.

---

## Tự kiểm tra nhanh

1. Kể 3 lý do kỹ thuật vì sao kỹ sư hệ thống luôn dùng `sigaction()` thay cho `signal()`. Cờ `SA_RESTART` có áp dụng được cho `epoll_wait()` và `nanosleep()` không?
2. Tại sao gọi `printf()` hoặc `malloc()` bên trong Signal Handler có thể làm tiến trình **deadlock vĩnh viễn** dù chương trình chỉ có đúng 1 luồng? Nêu 2 giải pháp đúng chuẩn để tránh lỗi này.
3. So sánh **Standard Signal** và **Real-time Signal (`SIGRTMIN`..`SIGRTMAX`)** khi tiến trình nhận liên tiếp 5 tín hiệu lúc đang bị block trong `sigprocmask()`.
4. Một board Embedded Linux vừa boot lên (chưa có pin RTC) có đồng hồ ở năm 1970, 30 giây sau NTP cập nhật lên năm hiện tại. Điều gì xảy ra nếu `timerfd` hoặc `pthread_cond_timedwait()` của bạn dùng `CLOCK_REALTIME` thay vì `CLOCK_MONOTONIC`?
5. So sánh vòng lặp dùng `nanosleep(10ms)` với `clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, ...)`. Cơ chế nào trong FreeRTOS tương đương với `TIMER_ABSTIME`?

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.07](../07-filesystem-file-io/README.md) · [03.09 →](../09-io-multiplexing-event-driven/README.md)
