# 03.09 · I/O Multiplexing & Event Driven

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.08](../08-signal-timer/README.md) · [Chọn phần tiếp theo](../../ROADMAP.md)

> Mã đối chiếu **B10**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · I/O và thời gian chờ (bài [08](../../02-linux-fundamentals/05-file-va-luong-du-lieu/README.md), [23](../../04-kernel-internals/08-driver-va-io/README.md), [33](../../05-debugging-performance/04-io-network-performance/README.md)). **Trọng tâm thực hành** · Epoll và xử lý bất đồng bộ.

## Vì sao epoll báo một lần rồi im dù còn dữ liệu?

Với EPOLLET, nếu nhận 100 byte nhưng chỉ đọc 40, 60 byte còn lại có thể không tạo cạnh mới. Dùng socket không chặn và đọc tiếp đến EAGAIN, EOF hoặc lỗi. Thử gửi đúng một đợt để lộ tình huống này.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Nắm vững cơ chế giám sát hàng chục nghìn nguồn I/O trên 1 luồng duy nhất (`select`/`poll`/`epoll`), kiến trúc hướng sự kiện (Reactor/Proactor), cách thống nhất mọi tín hiệu hệ thống vào `epoll` (`eventfd`/`timerfd`/`signalfd`/`inotify`) và đột phá hiệu năng của `io_uring`.
> **Liên hệ FreeRTOS**: Trên MCU/FreeRTOS bạn thường dùng 1 task chặn trên `xQueueReceive` (hoặc `xQueueSelectFromSet`) nhận sự kiện từ ISR/timer/UART; trên Linux, `epoll` + `eventfd`/`timerfd`/`signalfd` chính là cơ chế "QueueSet siêu tốc" ở quy mô hàng trăm nghìn kết nối.

---

## Sơ đồ trực quan: Kiến trúc epoll (Reactor · LT vs ET) & So sánh với Proactor (io_uring)

![Kiến trúc epoll (Reactor · LT vs ET) & So sánh với Proactor (io_uring)](diagrams/10-epoll-reactor-iouring.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/10-epoll-reactor-iouring.drawio.svg`](diagrams/10-epoll-reactor-iouring.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trái (Reactor Pattern với `epoll`)**: Mọi nguồn sự kiện (Socket, Netlink, `timerfd`, `signalfd`, `eventfd`, `inotify`) đều đăng ký vào cây Red-Black của `epoll`. Khi có sự kiện, driver đẩy vào Ready List để `epoll_wait()` trả về chỉ `k` FD sẵn sàng trong `O(k)`. Chọn **Level Triggered** cho an toàn mặc định, hoặc **Edge Triggered** (`O_NONBLOCK` + loop đọc cạn đến `EAGAIN`) khi tối ưu tải lớn.
- **Nửa phải (Proactor Pattern với `io_uring`)**: User và Kernel dùng chung 2 Ring Buffer (SQ và CQ) qua `mmap`. Ứng dụng nộp hàng loạt yêu cầu I/O (kể cả File I/O đĩa) rồi lấy kết quả hoàn tất từ CQ mà gần như không tốn chi phí syscall (đặc biệt ở chế độ `SQPOLL`).

---
## 1. `select()`, `poll()`, `epoll` — Level Triggered (LT) vs Edge Triggered (ET)

### Định nghĩa & Cơ chế
Thay vì tạo 1 thread cho mỗi kết nối (tốn RAM stack + chi phí context switch → bài toán **C10K**), **I/O Multiplexing** cho phép 1 thread theo dõi tập hợp nhiều File Descriptor (FD) và chỉ thức dậy khi ít nhất 1 FD sẵn sàng đọc/ghi/lỗi.

| Tiêu chí | `select()` | `poll()` | `epoll` |
|---|---|---|---|
| Giới hạn FD | **`FD_SETSIZE = 1024`** (cố định trong bitmap `fd_set`) | Không giới hạn cứng (mảng `struct pollfd`) | Không giới hạn cứng (giới hạn bởi `ulimit -n`) |
| Cơ chế truyền tập FD | Copy toàn bộ bitmap user ↔ kernel **mỗi lần gọi** | Copy toàn bộ mảng `pollfd` user ↔ kernel **mỗi lần gọi** | Đăng ký 1 lần vào kernel qua `epoll_ctl()` |
| Cấu trúc dữ liệu kernel | Mảng/bitmap duyệt tuần tự | Mảng duyệt tuần tự | **Red-Black Tree** (quản lý tập FD đăng ký, O(log N)) + **Ready List** (doubly-linked list chứa FD sẵn sàng) |
| Độ phức tạp kiểm tra kết quả | **O(max_fd)** mỗi lần thức dậy | **O(N)** duyệt toàn bộ N FD | **O(K)** chỉ duyệt K FD thực sự có sự kiện |
| Hiệu năng khi N lớn (10k+ FD, ít FD active) | Rất kém | Kém | **O(1)** chờ & trả về, cực nhanh |

- **3 hàm cốt lõi của `epoll`**:
  1. `epoll_create1(EPOLL_CLOEXEC)`: Tạo thực thể epoll (trả về `epfd`).
  2. `epoll_ctl(epfd, op, fd, &ev)`: Thêm (`EPOLL_CTL_ADD`), sửa (`MOD`), xóa (`DEL`) một FD vào Red-Black Tree của `epfd`, đồng thời đăng ký callback `ep_poll_callback` vào wait queue của FD đó. Khi phần cứng/kernel có dữ liệu, callback tự đẩy FD vào **Ready List**.
  3. `epoll_wait(epfd, events, maxevents, timeout)`: Chỉ kiểm tra Ready List; nếu có thì copy K phần tử ra user space.

- **Level Triggered (LT) vs Edge Triggered (ET)**:
  - **LT (mặc định)**: Miễn là buffer còn dữ liệu chưa đọc (hoặc còn chỗ trống để ghi), `epoll_wait()` **vẫn tiếp tục báo** sự kiện ở lần gọi tiếp theo. An toàn, dễ code (giống `select`/`poll`).
  - **ET (`EPOLLET`)**: Chỉ báo **đúng 1 lần** khi trạng thái chuyển tiếp (ví dụ buffer từ rỗng → có dữ liệu mới đến).
    - **Quy tắc bắt buộc với ET**: FD **phải** đặt ở chế độ **non-blocking (`O_NONBLOCK`)** và mỗi lần nhận sự kiện **phải lặp `read()`/`write()` đến khi cạn sạch** (hàm trả về `-1` với `errno == EAGAIN` hoặc `EWOULDBLOCK`). Nếu chỉ đọc 1 phần rồi quay lại `epoll_wait()`, dữ liệu còn thừa sẽ bị kẹt vĩnh viễn cho tới khi có gói mới đến!

### Ví dụ minh họa — Vòng lặp `epoll` Edge-Triggered chuẩn
```c
#include <sys/epoll.h>
#include <fcntl.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>

static int set_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL, 0);
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}

void epoll_et_loop(int listen_fd) {
    int epfd = epoll_create1(EPOLL_CLOEXEC);
    set_nonblocking(listen_fd);

    struct epoll_event ev = { .events = EPOLLIN | EPOLLET, .data.fd = listen_fd };
    epoll_ctl(epfd, EPOLL_CTL_ADD, listen_fd, &ev);

    struct epoll_event events[64];
    for (;;) {
        int n = epoll_wait(epfd, events, 64, -1);
        if (n < 0) {
            if (errno == EINTR) continue; // Bị ngắt bởi signal -> gọi lại
            perror("epoll_wait"); break;
        }
        for (int i = 0; i < n; i++) {
            int fd = events[i].data.fd;
            if (events[i].events & (EPOLLERR | EPOLLHUP)) {
                close(fd); continue;
            }
            // Với ET: BẮT BUỘC vòng lặp đọc cạn đến EAGAIN
            char buf[4096];
            for (;;) {
                ssize_t r = read(fd, buf, sizeof(buf));
                if (r > 0) {
                    /* xử lý r bytes */
                } else if (r == 0) {
                    close(fd); break; // EOF: peer đã đóng kết nối
                } else {
                    if (errno == EAGAIN || errno == EWOULDBLOCK) break; // Đã đọc cạn
                    if (errno == EINTR) continue;
                    perror("read"); close(fd); break;
                }
            }
        }
    }
}
```

### Ngữ cảnh dùng trong thực tế
- Gateway IoT / MQTT Broker / Nginx / Redis: 1 process xử lý hàng chục nghìn socket TCP + UART + Netlink mà dùng < 10 MB RAM.
- `poll()` vẫn rất hữu ích cho daemon nhỏ (< 20 FD) cần tính khả chuyển POSIX cao (chạy cả Linux, BSD, QNX).

### Lưu ý & Bẫy thường gặp
- **Regular file không hoạt động với `epoll`**: `epoll_ctl` trên file thường (ext4) trả về `EPERM` vì file trên đĩa luôn được coi là "sẵn sàng" (read/write trên regular file vẫn có thể block chờ disk I/O). Muốn async disk I/O thực sự, phải dùng thread pool hoặc **`io_uring`**.
- **Bẫy `EPOLLOUT` ở chế độ LT**: Socket mới mở hầu như lúc nào cũng ghi được. Nếu đăng ký `EPOLLOUT` liên tục ở LT, `epoll_wait` sẽ quay vòng 100% CPU (**busy loop**). Chỉ đăng ký `EPOLLOUT` khi `write()` gặp `EAGAIN`, và gỡ bỏ ngay khi đã gửi hết hàng đợi.
- **Starvation trong ET**: Nếu 1 socket gửi dữ liệu liên tục không ngừng, vòng lặp "đọc cạn đến `EAGAIN`" có thể chiếm trọn Event Loop, làm đói các FD khác → nên đặt giới hạn số byte/lượt đọc mỗi tick rồi tự đánh dấu xử lý tiếp.

---

## 2. Event Loop, Reactor Pattern & Proactor Pattern

### Định nghĩa & Cơ chế
- **Event Loop**: Vòng lặp trung tâm (thường 1 thread/core) chạy vô hạn: *Chờ sự kiện → Phân phối tới handler → Xử lý non-blocking nhanh → Quay lại chờ*.
- **Reactor Pattern (Synchronous I/O Multiplexing — Readiness-based)**:
  - Dùng `epoll` / `kqueue` (`libevent`, `libuv`, `Boost.Asio` trên Linux cũ, Nginx).
  - Kernel chỉ báo **"FD đã SẴN SÀNG để đọc/ghi"**. Ứng dụng vẫn phải tự gọi syscall `read()`/`write()` đồng bộ để copy dữ liệu giữa kernel và user buffer.
  ```
  [App] --register(fd)--> [Demultiplexer (epoll)]
                              │ (fd readable)
                              ▼
                          [Dispatcher] --> [Handler: tự gọi read() / write()]
  ```
- **Proactor Pattern (Asynchronous I/O — Completion-based)**:
  - Dùng **`io_uring`** (Linux), Windows IOCP.
  - Ứng dụng gửi sẵn yêu cầu **"Hãy đọc N byte vào buffer X"** xuống kernel rồi làm việc khác. Kernel tự thực hiện toàn bộ thao tác I/O + copy vào buffer X, sau đó chỉ báo **"Thao tác đã HOÀN TẤT (completion) với kết quả R bytes"**.
  ```
  [App] --submit(READ, fd, buf)--> [Kernel Async Engine (io_uring)]
                                         │ (DMA / copy xong vào buf)
                                         ▼
  [App] <--completion(result=R)--- [Completion Queue] --> [Handler xử lý dữ liệu đã nằm sẵn trong buf]
  ```

### Ví dụ minh họa — Cấu trúc Event Loop theo Reactor với Dispatcher
```c
typedef void (*io_cb_t)(int fd, uint32_t events, void *ctx);

struct watcher {
    int fd;
    io_cb_t cb;
    void *ctx;
};

// Đăng ký watcher vào epoll qua ev.data.ptr (thay vì ev.data.fd)
void reactor_add(int epfd, struct watcher *w, uint32_t mask) {
    struct epoll_event ev = { .events = mask, .data.ptr = w };
    epoll_ctl(epfd, EPOLL_CTL_ADD, w->fd, &ev);
}

// Trong event loop:
// struct watcher *w = (struct watcher *)events[i].data.ptr;
// w->cb(w->fd, events[i].events, w->ctx);
```

### Ngữ cảnh dùng trong thực tế
- **Multi-Reactor (One Loop Per Thread)**: Kiến trúc chuẩn cho server hiệu năng cao (Nginx, Envoy, Netty): mở N thread = số CPU core, mỗi thread chạy 1 `epoll` loop riêng, chia kết nối bằng `SO_REUSEPORT` hoặc round-robin từ acceptor → không cần mutex khóa giữa các luồng I/O.
- **Embedded System Daemon**: Kiến trúc đơn luồng (single-threaded Event Loop) loại bỏ hoàn toàn race condition và deadlock; tác vụ nặng (như giải mã ảnh, flash firmware) đẩy sang Worker Thread Pool và báo kết quả ngược về Event Loop qua `eventfd`.

### Lưu ý & Bẫy thường gặp
- **Tội lỗi số 1 trong Event Loop**: Gọi hàm blocking (`sleep()`, `getaddrinfo()`, `fsync()`, `mutex` bị giữ lâu) bên trong callback → đóng băng toàn bộ hàng nghìn kết nối khác đang chờ trên cùng loop!
- **Use-after-free với `ev.data.ptr`**: Trong 1 batch `epoll_wait()` trả về nhiều sự kiện, callback của sự kiện `i` có thể đóng và `free(watcher_j)` của sự kiện `j` nằm sau trong cùng mảng `events[]` → khi vòng lặp chạy tới `j` sẽ truy cập bộ nhớ đã giải phóng! Giải pháp: đánh dấu xóa trì hoãn (deferred free cuối vòng lặp).

---

## 3. Thống nhất mọi sự kiện về `epoll`: `eventfd`, `timerfd`, `signalfd`, `inotify`

### Định nghĩa & Cơ chế
Triết lý **"Everything is a File"** cho phép Linux biến mọi nguồn sự kiện phi-socket thành File Descriptor để đưa chung vào **một `epoll_wait()` duy nhất** — tránh race condition khi trộn lẫn signal handler, timer callback và socket I/O:

| API | Mục đích | Cơ chế dữ liệu khi đọc (`read`) |
|---|---|---|
| **`eventfd()`** | Đánh thức Event Loop từ thread/process khác (tương tự Task Notification trong FreeRTOS) | Bộ đếm `uint64_t` (8 byte). `write()` cộng dồn giá trị; `read()` lấy tổng và reset về 0 (hoặc trừ 1 nếu có cờ `EFD_SEMAPHORE`). Nhẹ hơn `pipe()` nhiều lần (chỉ 1 FD). |
| **`timerfd_create()`** | Timer định kỳ hoặc one-shot chính xác theo `CLOCK_MONOTONIC` | Cài đặt bằng `timerfd_settime()`. Khi hết hạn, FD trở nên readable; `read()` trả về `uint64_t` số lần timer đã hết hạn (expiration count). |
| **`signalfd()`** | Nhận tín hiệu (`SIGINT`, `SIGTERM`, `SIGCHLD`) **đồng bộ** trong Event Loop, loại bỏ bẫy Async-Signal Safety | Phải **block signal trước** bằng `sigprocmask(SIG_BLOCK)`. Khi signal tới, `read()` trả về `struct signalfd_siginfo`. |
| **`inotify_init1()`** | Giám sát thay đổi filesystem (sửa file config, tạo/xóa thiết bị/file trong thư mục) | Thêm đích bằng `inotify_add_watch()`. `read()` trả về chuỗi `struct inotify_event` có độ dài thay đổi (kèm tên file). |

### Ví dụ minh họa — Gom 4 nguồn sự kiện vào 1 `epoll` loop
```c
#include <sys/epoll.h>
#include <sys/eventfd.h>
#include <sys/timerfd.h>
#include <sys/signalfd.h>
#include <sys/inotify.h>
#include <signal.h>
#include <unistd.h>
#include <stdint.h>
#include <stdio.h>

int main(void) {
    int epfd = epoll_create1(EPOLL_CLOEXEC);

    // 1. eventfd: dùng để worker thread báo xong việc (write uint64_t = 1)
    int efd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);

    // 2. timerfd: nhịp heartbeat mỗi 1 giây
    int tfd = timerfd_create(CLOCK_MONOTONIC, TFD_NONBLOCK | TFD_CLOEXEC);
    struct itimerspec ts = { .it_interval = {1, 0}, .it_value = {1, 0} };
    timerfd_settime(tfd, 0, &ts, NULL);

    // 3. signalfd: bắt SIGINT/SIGTERM an toàn trong event loop
    sigset_t mask;
    sigemptyset(&mask);
    sigaddset(&mask, SIGINT);
    sigaddset(&mask, SIGTERM);
    sigprocmask(SIG_BLOCK, &mask, NULL); // BẮT BUỘC block trước!
    int sfd = signalfd(-1, &mask, SFD_NONBLOCK | SFD_CLOEXEC);

    // 4. inotify: theo dõi file cấu hình thay đổi để hot-reload
    int ifd = inotify_init1(IN_NONBLOCK | IN_CLOEXEC);
    inotify_add_watch(ifd, "/etc/myapp.conf", IN_CLOSE_WRITE | IN_MOVE_SELF);

    int fds[] = { efd, tfd, sfd, ifd };
    for (int i = 0; i < 4; i++) {
        struct epoll_event ev = { .events = EPOLLIN, .data.fd = fds[i] };
        epoll_ctl(epfd, EPOLL_CTL_ADD, fds[i], &ev);
    }

    struct epoll_event evs[8];
    for (;;) {
        int n = epoll_wait(epfd, evs, 8, -1);
        for (int i = 0; i < n; i++) {
            int fd = evs[i].data.fd;
            if (fd == tfd) {
                uint64_t exp; read(tfd, &exp, sizeof(exp));
                puts("[timerfd] Heartbeat 1s");
            } else if (fd == sfd) {
                struct signalfd_siginfo si; read(sfd, &si, sizeof(si));
                printf("[signalfd] Nhận signal %u -> thoát sạch!\n", si.ssi_signo);
                return 0;
            } else if (fd == efd) {
                uint64_t cnt; read(efd, &cnt, sizeof(cnt));
            } else if (fd == ifd) {
                char buf[1024] __attribute__((aligned(__alignof__(struct inotify_event))));
                read(ifd, buf, sizeof(buf));
                puts("[inotify] Config thay đổi -> reload!");
            }
        }
    }
}
```

### Ngữ cảnh dùng trong thực tế
- **Daemon quản lý thiết bị nhúng (`systemd`, `connman`, Network Manager)**: Dùng đúng mẫu trên — `timerfd` cho watchdog/retry backoff, `signalfd` cho graceful shutdown, `inotify` cho hot-reload `/etc/*.conf`, `eventfd` để nhận thông báo từ luồng phụ, cùng `Netlink` socket theo dõi link Ethernet.

### Lưu ý & Bẫy thường gặp
- **Bẫy `inotify` với editor (`vim`, `sed -i`)**: Các trình soạn thảo thường lưu file bằng cách ghi ra file tạm rồi `rename()` đè lên file cũ → **inode thay đổi**, watch trên file cũ bị vô hiệu! Giải pháp thực tế: watch **thư mục cha** (`/etc`) và lọc theo tên file trong `ev->name`.
- **Quên `sigprocmask(SIG_BLOCK)` trước `signalfd()`**: Signal vẫn kích hoạt default handler và giết tiến trình trước khi `signalfd` kịp nhận. Đặc biệt trong chương trình đa luồng, phải block signal ở **main thread trước khi gọi `pthread_create()`** để mọi thread con đều thừa hưởng mask.
- **Quên `read()` trên `timerfd` ở chế độ LT**: Nếu không đọc 8 byte từ `timerfd`, nó sẽ liên tục báo `EPOLLIN` làm CPU 100%.

---

## 4. `io_uring`: Thế hệ Async I/O mới của Linux

### Định nghĩa & Cơ chế
`epoll` vẫn có 2 điểm nghẽn lớn: (1) vẫn cần nhiều syscall (`epoll_wait` + hàng loạt `read`/`write` — tốn chi phí chuyển mode và Spectre/Meltdown mitigations); (2) không hỗ trợ async cho regular file I/O. **`io_uring`** (từ Linux 5.1) giải quyết triệt để bằng mô hình **Proactor thực thụ** dựa trên 2 **Ring Buffer chia sẻ qua `mmap()`** giữa User Space và Kernel Space:

```
User Space                                       Kernel Space
  │                                                   │
  ├─ ghi SQE (Submission Queue Entry) ──► [ SQ Ring ] ──► tiêu thụ & thực thi async
  │                                       (lock-free)      (socket, disk, timer...)
  │                                                           │
  ◄── đọc CQE (Completion Queue Entry) ◄─ [ CQ Ring ] ◄───────┘ ghi kết quả (res, user_data)
```

- **Giảm Syscall mạnh mẽ**:
  - **Batching**: User đẩy hàng chục/hàng trăm SQE (read, write, accept, sendmsg, openat, fsync...) vào SQ Ring rồi chỉ gọi **1 syscall duy nhất** `io_uring_enter()` để submit tất cả và chờ completion.
  - **`IORING_SETUP_SQPOLL` (Zero-Syscall I/O)**: Kernel tạo sẵn một kernel thread polling liên tục SQ Ring. Ứng dụng chỉ cần ghi SQE và cập nhật tail pointer bằng memory barrier — **không cần gọi bất kỳ syscall nào** khi hệ thống bận!
- **Tối ưu bộ nhớ nâng cao**:
  - **Fixed Buffers (`io_uring_register_buffers`)**: Pin sẵn vùng nhớ vào kernel 1 lần, tránh chi phí map/unmap và kiểm tra page table mỗi lần I/O.
  - **Fixed Files (`io_uring_register_files`)**: Tham chiếu FD qua index mảng đã đăng ký, bỏ qua chi phí atomic refcount (`fget`/`fput`) trên FD table.
  - **Multishot (`IORING_ACCEPT_MULTISHOT`, `IORING_RECV_MULTISHOT`) + Provided Buffer Rings**: Gửi 1 SQE duy nhất để nhận liên tiếp nhiều kết nối/gói tin mà không cần re-arm.

### Ví dụ minh họa — Đọc file bất đồng bộ bằng `liburing`
```c
// Biên dịch: gcc demo_uring.c -luring -o demo_uring
#include <liburing.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    struct io_uring ring;
    io_uring_queue_init(32, &ring, 0); // Tạo SQ/CQ 32 entries

    int fd = open("/etc/hostname", O_RDONLY);
    char buf[128] = {0};

    // 1. Lấy 1 SQE và điền yêu cầu đọc (chưa có syscall)
    struct io_uring_sqe *sqe = io_uring_get_sqe(&ring);
    io_uring_prep_read(sqe, fd, buf, sizeof(buf) - 1, 0);
    io_uring_sqe_set_data(sqe, (void *)0x1234); // Tag định danh request

    // 2. Submit toàn bộ batch và chờ ít nhất 1 CQE (1 syscall duy nhất)
    io_uring_submit_and_wait(&ring, 1);

    // 3. Thu hoạch kết quả từ CQ Ring (không cần syscall)
    struct io_uring_cqe *cqe;
    io_uring_wait_cqe(&ring, &cqe);
    if (cqe->res >= 0) {
        printf("Đọc %d bytes (tag=%p): %s", cqe->res, io_uring_cqe_get_data(cqe), buf);
    }
    io_uring_cqe_seen(&ring, cqe); // Advance CQ head pointer

    close(fd);
    io_uring_queue_exit(&ring);
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- Cơ sở dữ liệu hiệu năng cao (RocksDB, ScyllaDB), storage NVMe, proxy/networking tốc độ cao (10G/100G), và thiết bị ghi hình/telemetry tốc độ cao (NVMe logging trên hệ thống tự hành/công nghiệp) cần thông lượng IOPS cực đại với CPU thấp.

### Lưu ý & Bẫy thường gặp
- **Bảo mật & Container**: `io_uring` có bề mặt tấn công kernel rộng nên Docker/Android/một số kernel distro chặn syscall `io_uring_setup` qua `seccomp` hoặc `sysctl kernel.io_uring_disabled`. Hãy kiểm tra kernel version (nên dùng **Linux 5.15+ / 6.1+**) và policy bảo mật của sản phẩm trước khi chọn.
- **Vòng đời Buffer trong Proactor**: Vì kernel ghi vào `buf` *bất đồng bộ* sau khi `submit()`, `buf` **tuyệt đối không được giải phóng hoặc ra khỏi scope stack** trước khi nhận CQE tương ứng (hoặc hủy xong bằng `IORING_OP_ASYNC_CANCEL`).
- **`SQPOLL` tốn 100% 1 lõi CPU** trong khoảng `sq_thread_idle` nếu liên tục có request — không phù hợp cho thiết bị nhúng dùng pin hoặc SoC ít lõi.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Vấn đề "Thundering Herd" với `epoll` trên nhiều thread/process**:
   - Nếu nhiều worker cùng gọi `epoll_wait()` trên chung 1 `listen_fd`, khi có 1 kết nối mới, kernel có thể đánh thức hàng loạt worker nhưng chỉ 1 worker `accept()` thành công.
   - Cách xử lý chuẩn: dùng cờ **`EPOLLEXCLUSIVE`** (chỉ đánh thức 1 waiter) khi đăng ký `listen_fd`, hoặc tốt hơn là mở mỗi worker 1 socket riêng với **`SO_REUSEPORT`** để kernel tự băm phân tải ngay từ tầng TCP/IP.
2. **Tránh `EPOLLONESHOT` bị quên re-arm**:
   - Khi nhiều worker thread chia sẻ **cùng 1 `epfd`**, ngay cả ở chế độ ET, 2 thread có thể cùng lúc xử lý 1 socket nếu dữ liệu mới đến trong lúc thread 1 chưa đọc xong. Bắt buộc dùng **`EPOLLONESHOT`**: kernel tự vô hiệu hóa FD sau khi giao cho 1 thread; thread đó xử lý xong phải gọi `epoll_ctl(MOD)` để kích hoạt lại.
3. **Đo độ trễ Event Loop thực chiến**:
   - Ghi lại timestamp `clock_gettime(CLOCK_MONOTONIC)` ngay trước và sau khi xử lý batch trong Event Loop để theo dõi **loop lag**. Nếu `loop_lag > 10 ms`, kiểm tra ngay bằng `strace -T` hoặc `perf record -g` xem callback nào đang gây block hoặc tốn CPU bất thường.

---

## Tự kiểm tra nhanh

1. **Hiệu năng nội tại**: Tại sao `epoll_wait()` đạt độ phức tạp O(K) còn `poll()` là O(N), và cấu trúc dữ liệu nào trong kernel giúp `epoll` làm được điều này?
2. **Edge Triggered**: Điều gì xảy ra nếu dùng `EPOLLET` trên socket ở chế độ blocking và bạn chỉ gọi `read()` 1 lần duy nhất (1024 byte) khi trong socket buffer đang có 4096 byte?
3. **So sánh kiến trúc**: Phân biệt điểm khác nhau bản chất giữa **Reactor (`epoll`)** và **Proactor (`io_uring`)** về thời điểm dữ liệu được copy vào user buffer và quy tắc quản lý vòng đời buffer.
4. **Thống nhất sự kiện**: Tại sao dùng `signalfd` trong `epoll` loop lại an toàn hơn signal handler truyền thống, và bước bắt buộc nào phải làm trước khi tạo `signalfd`?

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.08](../08-signal-timer/README.md) · [Chọn phần tiếp theo](../../ROADMAP.md)
