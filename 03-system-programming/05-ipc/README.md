# 03.05 · Inter-Process Communication (IPC)

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.04](../04-thread-concurrency/README.md) · [03.06 →](../06-memory-management/README.md)

> Mã đối chiếu **B05**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

[Lab pipe và EOF](labs/README.md) · [Mã nguồn C](examples/pipe.c) · [Bài tập có lời giải](exercises.md)

**Ôn nhanh** · Pipe và tín hiệu (bài [08](../../02-linux-fundamentals/05-file-va-luong-du-lieu/README.md), [12](../../02-linux-fundamentals/10-process-thread-signal/README.md)). **Trọng tâm thực hành** · Chọn IPC và quản lý đầu đọc, ghi.

## Sao đọc hết dữ liệu mà read vẫn chờ?

Sau fork, tiến trình đọc có thể còn giữ bản sao đầu ghi. Khi pipe rỗng, chỉ cần một đầu ghi còn mở thì EOF chưa tới. Đóng bản sao thừa ở cả hai phía rồi kiểm tra read trả 0 sau byte cuối.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Trên MCU/FreeRTOS, mọi task dùng chung một không gian địa chỉ vật lý nên truyền dữ liệu qua con trỏ hoặc `xQueueSend()` rất đơn giản. Trên Linux, mỗi process bị cô lập trong Virtual Address Space riêng nhờ MMU — muốn trao đổi dữ liệu hoặc đồng bộ giữa các process, bắt buộc phải đi qua cơ chế **IPC** do kernel điều phối. Bài học này giúp bạn chọn đúng cơ chế IPC theo băng thông, độ trễ và topology trong hệ thống Embedded Linux & Networking.

---

## Sơ đồ trực quan: Bản đồ cơ chế IPC Linux & Đường đi dữ liệu Copy vs Zero-Copy

![Bản đồ cơ chế IPC Linux & Đường đi dữ liệu Copy vs Zero-Copy](diagrams/05-ipc-comparison-zerocopy.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/05-ipc-comparison-zerocopy.drawio.svg`](diagrams/05-ipc-comparison-zerocopy.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Góc trên trái (IPC sao chép 2 lần)**: Pipe, FIFO, Message Queue và Unix Domain Socket sao chép dữ liệu từ User A → Kernel Buffer → User B; đổi lại Kernel tự lo đồng bộ và cô lập an toàn.
- **Góc trên phải (Shared Memory Zero-Copy)**: Hai tiến trình cùng `mmap()` một vùng RAM vật lý (`/dev/shm`) nên **0 lần copy dữ liệu**, nhưng lập trình viên *bắt buộc tự đồng bộ* bằng Named Semaphore, Robust Mutex hoặc Lock-free Ring Buffer + `eventfd`.
- **Hàng dưới (`sendfile`/`splice` & POSIX vs SysV)**: Với luồng dữ liệu lớn (Disk → Socket), `sendfile()` truyền thẳng từ Kernel Page Cache ra NIC mà không kéo dữ liệu lên User Space; luôn ưu tiên **POSIX IPC** cho dự án mới.

---
## 1. Pipe, FIFO và Message Queue

### Định nghĩa & Cơ chế
- **Anonymous Pipe (`pipe()`, `pipe2()`)**: Kênh byte-stream **một chiều (unidirectional)** nằm hoàn toàn trong buffer kernel (~64 KB mặc định trên Linux). Trả về 2 FD: `fd[0]` (đọc) và `fd[1]` (ghi). Chỉ dùng được giữa các process có quan hệ cha-con (hoặc chung tổ tiên) nhờ kế thừa FD qua `fork()`.
  - Ghi kích thước $\le$ `PIPE_BUF` (POSIX tối thiểu 512B, Linux là 4096B) được đảm bảo **atomic** (không bị xen kẽ byte khi nhiều writer cùng ghi).
  - Đóng hết đầu ghi → đầu đọc trả về `0` (EOF). Đóng hết đầu đọc → đầu ghi nhận tín hiệu `SIGPIPE` (mặc định làm chết process) hoặc lỗi `EPIPE`.
- **Named Pipe / FIFO (`mkfifo()`)**: Về bản chất giống hệt Anonymous Pipe trong kernel, nhưng có **tên đường dẫn trên filesystem** (inode đặc biệt loại `p`, không lưu dữ liệu xuống đĩa). Cho phép các process **không có quan hệ huyết thống** giao tiếp với nhau.
  - `open()` trên FIFO ở chế độ blocking sẽ **treo** cho đến khi đầu đối diện cũng mở (mở `O_RDONLY` chờ `O_WRONLY` và ngược lại).
- **Message Queue**: Kênh truyền theo **ranh giới thông điệp (message-oriented)** có **độ ưu tiên (priority)** — không cần tự parse frame như byte-stream của pipe.
  - **POSIX Message Queue (`mq_open`, `mq_send`, `mq_receive`, `mq_notify`, `mq_unlink`)**: Tên dạng `/ten_queue` (mount ảo ở `/dev/mqueue`), trên Linux trả về `mqd_t` chính là một **File Descriptor** nên tích hợp trực tiếp được vào `epoll`/`poll`. Tin nhắn ưu tiên cao nhất luôn được đọc trước.
  - **System V Message Queue (`msgget`, `msgsnd`, `msgrcv`, `msgctl`)**: Định danh bằng key (`ftok()`), chọn đọc theo `mtype` (linh hoạt filter theo loại bản tin), nhưng **không phải FD** nên khó dùng trong event loop hiện đại.

| Cơ chế | Ranh giới dữ liệu | Quan hệ Process | Hướng | Tích hợp `epoll` |
|---|---|---|---|---|
| Anonymous Pipe | Byte stream | Cha - con | 1 chiều | Có |
| Named Pipe (FIFO) | Byte stream | Bất kỳ (cùng máy) | 1 chiều | Có |
| POSIX MQ (`mq_*`) | Message + Priority | Bất kỳ (cùng máy) | N:M | Có (Linux-specific) |
| SysV MQ (`msg*`) | Message + `mtype` | Bất kỳ (cùng máy) | N:M | Không |

### Ví dụ minh họa
```c
/* POSIX Message Queue: gửi & nhận bản tin có priority (link với -lrt) */
#include <fcntl.h>
#include <mqueue.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    struct mq_attr attr = { .mq_maxmsg = 8, .mq_msgsize = 128 };
    mqd_t mq = mq_open("/sensor_q", O_CREAT | O_RDWR, 0660, &attr);

    const char *msg = "TEMP=42.5C";
    mq_send(mq, msg, strlen(msg) + 1, /*prio=*/10);

    char buf[128];
    unsigned int prio = 0;
    ssize_t n = mq_receive(mq, buf, sizeof(buf), &prio);
    if (n > 0) printf("Recv [prio=%u]: %s\n", prio, buf);

    mq_close(mq);
    mq_unlink("/sensor_q"); /* Xóa tên khỏi hệ thống */
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- **Anonymous Pipe**: Shell pipeline (`dmesg | grep eth0`), parent thu `stdout`/`stderr` của child CLI tool (ví dụ daemon gọi `wpa_cli` hoặc `ip`).
- **FIFO**: Log collector đơn giản, hoặc debug interface cho daemon nhúng nhận lệnh text từ shell (`echo "dump" > /run/app.fifo`).
- **POSIX MQ**: Tương đương gần nhất với `xQueue` của FreeRTOS khi chuyển kiến trúc firmware đa task sang đa process có bản tin ưu tiên (ví dụ cảnh báo lỗi phần cứng ưu tiên cao hơn telemetry thường).

### Lưu ý & Bẫy thường gặp
- **Bẫy `SIGPIPE`**: Luôn `signal(SIGPIPE, SIG_IGN)` (hoặc `MSG_NOSIGNAL` với socket) trong daemon, nếu không một client đóng pipe đột ngột sẽ làm crash toàn bộ server.
- **Rò rỉ tài nguyên kernel**: POSIX MQ có tính chất **kernel persistence** — nếu process crash trước khi gọi `mq_unlink()`, queue vẫn tồn tại trong `/dev/mqueue` cho đến khi reboot hoặc xóa thủ công.
- **Giới hạn hệ thống**: `mq_open()` trả `EINVAL` nếu `mq_maxmsg` vượt `/proc/sys/fs/mqueue/msg_max` (mặc định chỉ 10!).

---

## 2. Shared Memory, Memory-Mapped File và Zero-copy

### Định nghĩa & Cơ chế
Mọi cơ chế pipe/MQ/socket đều phải **copy 2 lần** (User A → Kernel buffer → User B). Khi truyền video frame, audio PCM hay gói tin tốc độ cao, chi phí copy + syscall là nút thắt cổ chai.

```
[Pipe/Socket - 2 copies]  Process A --(copy)--> Kernel Buffer --(copy)--> Process B
[Shared Memory - 0 copy]  Process A --(VA_A)--> [ Physical RAM Pages ] <--(VA_B)-- Process B
```

- **Shared Memory (POSIX `shm_open` + `ftruncate` + `mmap`)**:
  - Tạo đối tượng vùng nhớ trong `tmpfs` (thường gắn ở `/dev/shm/<name>`), mở rộng kích thước bằng `ftruncate()`, sau đó mỗi process gọi `mmap(..., PROT_READ|PROT_WRITE, MAP_SHARED, fd, 0)`.
  - Kernel ánh xạ **cùng các Physical Page** vào Page Table của nhiều process khác nhau (Virtual Address ở mỗi process có thể khác nhau!). Đây là cơ chế IPC **nhanh nhất**, tốc độ ngang truy cập RAM trực tiếp, nhưng **không đi kèm đồng bộ** — lập trình viên tự lo synchronization.
- **Memory-Mapped File**: Giống Shared Memory nhưng `fd` là file thật trên đĩa (ext4, flash) thay vì `shm_open()`. Thay đổi trên vùng nhớ `MAP_SHARED` sẽ tự động được kernel đồng bộ xuống đĩa qua Page Cache (hoặc cưỡng bức bằng `msync()`).
- **Zero-copy**: Tập hợp kỹ thuật tránh copy dữ liệu giữa kernel space và user space (hoặc tránh CPU tham gia copy):
  - `sendfile(out_fd, in_fd, offset, count)`: Chuyển dữ liệu trực tiếp trong kernel từ file Page Cache sang socket buffer (không đi qua user buffer); kết hợp với NIC hỗ trợ **Scatter-Gather DMA** thì thực sự 0 bản copy bằng CPU.
  - `splice(fd_in, ..., fd_out, ...)`: Chuyển trang bộ nhớ (chỉ đổi con trỏ page reference) giữa 2 FD với điều kiện **ít nhất một đầu là pipe**.
  - `vmsplice()`: Ghim (map) vùng nhớ user-space vào pipe buffer không copy.
  - **DMA / Ring Buffer**: Trong Embedded (V4L2 camera, ALSA audio, AF_XDP, `dma-buf`), phần cứng DMA ghi trực tiếp vào vùng RAM vật lý chia sẻ (ring buffer), user process và kernel/process khác chỉ trao đổi **chỉ số (index)** hoặc **dmabuf FD**.

### Ví dụ minh họa
```c
/* POSIX Shared Memory writer (link với -lrt) */
#include <fcntl.h>
#include <stdint.h>
#include <sys/mman.h>
#include <unistd.h>

typedef struct { uint32_t seq; float temp; } Telemetry;

int main(void) {
    int fd = shm_open("/telem_shm", O_CREAT | O_RDWR, 0660);
    ftruncate(fd, sizeof(Telemetry)); /* BẮT BUỘC: kích thước ban đầu = 0 */

    Telemetry *t = mmap(NULL, sizeof(Telemetry),
                        PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd); /* Đóng FD không làm mất ánh xạ mmap */

    t->temp = 36.8f;
    __atomic_store_n(&t->seq, 1, __ATOMIC_RELEASE);

    munmap(t, sizeof(Telemetry));
    return 0;
}
```
```c
/* Zero-copy gửi file firmware qua TCP socket */
off_t off = 0;
ssize_t sent = sendfile(sock_fd, file_fd, &off, file_size);
```

### Ngữ cảnh dùng trong thực tế
- **Camera / AI Pipeline trên SoC (Jetson, i.MX8, RK3588)**: Capture daemon đọc frame V4L2 vào `dma-buf`/Shared Memory, gửi metadata nhỏ (buffer index + timestamp) qua Unix Socket cho inference process và RTSP streamer.
- **HTTP/OTA Server nhúng**: Dùng `sendfile()` để truyền image firmware hàng chục MB mà RAM chiếm dụng gần như không đổi.

### Lưu ý & Bẫy thường gặp
- **Quên `ftruncate()` → `SIGBUS`**: `shm_open()` tạo object kích thước 0 byte; truy cập vùng `mmap()` vượt kích thước thực của file gây tín hiệu `SIGBUS` ngay lập tức (không phải `SIGSEGV`).
- **Tuyệt đối không lưu con trỏ tuyệt đối (raw pointer) trong Shared Memory**: Địa chỉ ảo trả về bởi `mmap()` ở mỗi process là khác nhau (do ASLR). Chỉ lưu **offset** tính từ đầu vùng nhớ.
- **Kích thước `/dev/shm`**: Trên Embedded Linux RAM nhỏ, `/dev/shm` thường giới hạn 50% RAM — luôn kiểm tra `df -h /dev/shm`.

---

## 3. Signal, `eventfd`, Unix Domain Socket và TCP/UDP Socket

### Định nghĩa & Cơ chế
- **Signal**: Cơ chế thông báo bất đồng bộ siêu nhẹ (chỉ mang số tín hiệu `SIGTERM`, `SIGUSR1`... hoặc thêm 1 word payload với Real-time Signal `sigqueue()`). Không dùng để truyền dữ liệu lớn (chi tiết xem Bài 08).
- **`eventfd()`**: Tạo một File Descriptor chứa **bộ đếm 64-bit không dấu (`uint64_t`)** nằm trong kernel — rất giống **Task Notification** trong FreeRTOS.
  - `write(efd, &val, 8)` cộng dồn `val` vào counter; nếu counter > 0, `efd` trở nên readable trong `epoll`.
  - `read(efd, &val, 8)` trả về tổng counter và reset về 0 (hoặc giảm đi 1 nếu tạo với cờ `EFD_SEMAPHORE`).
  - Nhẹ hơn pipe rất nhiều (chỉ tốn 1 FD thay vì 2 FD và không cấp phát buffer 64 KB).
- **Unix Domain Socket (`AF_UNIX` / `AF_LOCAL`)**: Socket **hai chiều (full-duplex)** cục bộ trong cùng máy, bỏ qua hoàn toàn tầng TCP/IP (không tính checksum, không routing, không phân mảnh IP), đạt thông lượng rất cao.
  - Hỗ trợ 3 kiểu:
    - `SOCK_STREAM`: Byte-stream tin cậy, hướng kết nối (như TCP nội bộ).
    - `SOCK_DGRAM`: Datagram giữ ranh giới thông điệp, **tin cậy** trên cùng máy (khác UDP mạng có thể rớt gói).
    - `SOCK_SEQPACKET`: Kết hợp cả hai — hướng kết nối (có `listen`/`accept`) **và** giữ nguyên ranh giới bản tin theo thứ tự (rất ưa chuộng cho IPC RPC).
  - Hỗ trợ **Abstract Namespace** trên Linux (`sun_path[0] = '\0'`, không tạo file rác trên filesystem, tự hủy khi đóng socket cuối cùng).
  - **Ancillary Data (`SCM_RIGHTS` / `SCM_CREDENTIALS`)**: Cho phép **truyền File Descriptor** (socket, memfd, dma-buf FD) và xác thực `PID/UID/GID` của peer qua `sendmsg()`/`recvmsg()`. Đây là tính năng độc nhất mà pipe/TCP không làm được.
- **TCP/UDP Socket (`AF_INET`, `AF_INET6`)**: Giao tiếp qua network stack (cùng máy qua loopback `127.0.0.1` hoặc xuyên mạng giữa các node/container). Đổi lại overhead cao hơn `AF_UNIX`, nhưng dễ mở rộng phân tán (distributed).

### Ví dụ minh họa
```c
/* Gửi 1 File Descriptor (fd_to_send) qua Unix Domain Socket bằng SCM_RIGHTS */
#include <sys/socket.h>
#include <string.h>

int send_fd(int unix_sock, int fd_to_send) {
    char dummy = 'F';
    struct iovec iov = { .iov_base = &dummy, .iov_len = 1 };
    union {
        char buf[CMSG_SPACE(sizeof(int))];
        struct cmsghdr align;
    } cmsg_u = {0};

    struct msghdr msg = {
        .msg_iov = &iov, .msg_iovlen = 1,
        .msg_control = cmsg_u.buf, .msg_controllen = sizeof(cmsg_u.buf),
    };
    struct cmsghdr *cmsg = CMSG_FIRSTHDR(&msg);
    cmsg->cmsg_level = SOL_SOCKET;
    cmsg->cmsg_type  = SCM_RIGHTS;
    cmsg->cmsg_len   = CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(cmsg), &fd_to_send, sizeof(int));

    return (sendmsg(unix_sock, &msg, 0) == 1) ? 0 : -1;
}
```

### Ngữ cảnh dùng trong thực tế
- **`AF_UNIX`**: Xương sống IPC của hầu hết daemon Linux hiện đại (`systemd`, `D-Bus`, `Docker`, `Wayland`, `wpa_supplicant`). Dùng `SCM_RIGHTS` trong kiến trúc **privilege separation**: process root mở thiết bị/port 80 rồi truyền FD cho worker chạy user không đặc quyền.
- **`eventfd`**: Đánh thức `epoll_wait()` đang ngủ từ một thread khác hoặc từ process chia sẻ FD sau `fork()`/`SCM_RIGHTS` (hoặc kết hợp với Shared Memory Ring Buffer để báo "có dữ liệu mới").

### Lưu ý & Bẫy thường gặp
- **Stale socket file**: Với `AF_UNIX` gắn path (như `/run/svc.sock`), nếu server crash, file socket vẫn còn trên đĩa khiến lần khởi động sau `bind()` lỗi `EADDRINUSE` → cần `unlink(path)` trước `bind()` (hoặc dùng abstract socket / `systemd` socket activation).
- **Abstract namespace bảo mật kém hơn**: Không chịu quyền file (chmod/chown), bất kỳ process nào cùng network namespace đều connect được → phải tự kiểm tra `SO_PEERCRED`.

---

## 4. POSIX IPC, System V IPC và IPC Synchronization

### Định nghĩa & Cơ chế
Linux hỗ trợ song song hai họ IPC cổ điển và hiện đại:

| Tiêu chí | System V IPC (`shmget`/`semget`/`msgget`) | POSIX IPC (`shm_open`/`sem_open`/`mq_open`) |
|---|---|---|
| Định danh | `key_t` (tạo từ `ftok()` dễ đụng độ) | Tên đường dẫn `/name` trực quan |
| Giao diện | API dị biệt, tách rời khỏi VFS/FD | Gần với File API (`mmap`, `close`, `fstat`) |
| Tích hợp `epoll` | Không | Có (POSIX MQ trên Linux) |
| Kiểm tra/Dọn dẹp | Lệnh `ipcs`, `ipcrm` | File trực tiếp ở `/dev/shm`, `/dev/mqueue` |
| Độ phức tạp Semaphore | Mảng semaphore (phức tạp, khởi tạo không atomic) | Đơn giản, khởi tạo atomic trong `sem_open()` |
| Khuyến nghị dự án mới | Chỉ dùng khi maintain code legacy | **Ưu tiên hàng đầu** (cùng `AF_UNIX` & `memfd`) |

**IPC Synchronization (Đồng bộ liên tiến trình)**:
Khi dùng Shared Memory, các process cần cơ chế khóa/báo hiệu hoạt động xuyên biên giới process:
1. **Named Semaphore (`sem_open("/mysem", ...)`)** hoặc **Unnamed Semaphore đặt trong Shared Memory** (`sem_init(sem_ptr, /*pshared=*/1, init_val)`). Dễ dùng cho mô hình Producer-Consumer.
2. **Process-Shared Mutex (`PTHREAD_PROCESS_SHARED`)**: Đặt `pthread_mutex_t` (và `pthread_cond_t`) ngay trong vùng Shared Memory, khởi tạo với `pthread_mutexattr_setpshared(&attr, PTHREAD_PROCESS_SHARED)`.
   - **Cực kỳ quan trọng**: Phải bật thêm `PTHREAD_MUTEX_ROBUST` (`pthread_mutexattr_setrobust`). Nếu process đang giữ lock bị `SIGKILL` chết đột ngột, process kế tiếp gọi `pthread_mutex_lock()` sẽ nhận mã `EOWNERDEAD` thay vì treo vĩnh viễn (deadlock toàn hệ thống), từ đó khôi phục trạng thái và gọi `pthread_mutex_consistent()`.
3. **Futex & Lock-Free Ring Buffer**:
   - Bên dưới `pthread_mutex` và `sem_t` trên Linux đều là **futex (Fast Userspace Mutex)**: trường hợp không tranh chấp (uncontended) chỉ dùng lệnh atomic trong user-space (~vài ns, **0 syscall**); chỉ gọi `futex()` syscall ngủ trong kernel khi thực sự có tranh chấp.
   - Với luồng dữ liệu 1 Producer - 1 Consumer (SPSC) tốc độ cao trong Shared Memory, dùng **Lock-Free SPSC Ring Buffer** dựa trên `head`/`tail` atomic với **acquire-release memory ordering** — hoàn toàn không lock, không syscall, không sợ process giữ lock bị crash làm kẹt deadlock.

### Ví dụ minh họa
```c
/* Khởi tạo Process-Shared Robust Mutex đặt trong Shared Memory */
#include <pthread.h>
#include <errno.h>

void init_shared_mutex(pthread_mutex_t *mtx) {
    pthread_mutexattr_t attr;
    pthread_mutexattr_init(&attr);
    pthread_mutexattr_setpshared(&attr, PTHREAD_PROCESS_SHARED);
    pthread_mutexattr_setrobust(&attr, PTHREAD_MUTEX_ROBUST);
    pthread_mutex_init(mtx, &attr);
    pthread_mutexattr_destroy(&attr);
}

void safe_lock(pthread_mutex_t *mtx) {
    int rc = pthread_mutex_lock(mtx);
    if (rc == EOWNERDEAD) {
        /* Process giữ lock trước đó đã chết! Sửa nhất quán dữ liệu rồi xác nhận */
        pthread_mutex_consistent(mtx);
    }
}
```

### Ngữ cảnh dùng trong thực tế
- **SPSC Lock-Free Ring Buffer + `eventfd`**: Pattern vàng cho Embedded Linux độ trễ thấp (audio/video/telemetry). Producer ghi payload vào ring buffer với `memory_order_release`, chỉ gọi `write(efd)` khi consumer đang ngủ (kiểm tra cờ atomic) → tiết kiệm tối đa syscall.
- **Robust Mutex**: Cơ sở dữ liệu cấu hình chia sẻ giữa các service (ví dụ CLI config tool và routing daemon cùng truy cập bảng cấu hình trong shm).

### Lưu ý & Bẫy thường gặp
- **Bẫy quên `PTHREAD_MUTEX_ROBUST`**: Trong hệ thống nhiều process, một process bị OOM Killer giết khi đang giữ mutex thường sẽ làm **tất cả process khác treo vĩnh viễn**.
- **ABI / Compiler alignment**: Khi hai process biên dịch riêng rẽ (hoặc khác ngôn ngữ C/C++/Rust) dùng chung struct trong Shared Memory, luôn dùng fixed-width types (`uint32_t`, `int64_t`), kiểm tra `static_assert(sizeof(...))` và tránh padding phụ thuộc compiler.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Ma trận chọn IPC chuẩn Senior**:
   - Control plane / RPC / truyền FD / nhiều client: **`AF_UNIX` (`SOCK_SEQPACKET` hoặc `SOCK_STREAM`)**.
   - Data plane băng thông lớn (video, radar, bulk buffer): **`memfd_create()` (hoặc `shm_open`) + truyền FD qua `SCM_RIGHTS` + Lock-Free Ring Buffer + `eventfd`**.
   - Đa máy / container độc lập: **TCP/UDP** (hoặc gRPC/MQTT trên TCP).
2. **`memfd_create()` + File Sealing (`F_ADD_SEALS`)**: Hiện đại hơn `shm_open()` vì không tạo tên rác trong `/dev/shm`, truyền trực tiếp FD qua `AF_UNIX`. Hỗ trợ seal `F_SEAL_SHRINK` ngăn đầu gửi thu nhỏ file đột ngột gây `SIGBUS` cho đầu nhận — cực kỳ quan trọng về bảo mật khi IPC giữa các process có mức độ tin cậy khác nhau (Wayland dùng kỹ thuật này).
3. **Debug IPC thực chiến**:
   - Xem socket Unix đang lắng nghe & FD đang mở: `ss -xap`, `lsof -U`, `ls -l /proc/<pid>/fd`.
   - Kiểm tra rò rỉ IPC kernel: `ls -lh /dev/shm /dev/mqueue` và `ipcs -a`.
   - Đo xem IPC có đang gây context switch/copy quá mức: `perf stat -e cs,migrations ./app` và `strace -c -p <pid>`.

---

## Tự kiểm tra nhanh

1. Tại sao ghi vào pipe lớn hơn `PIPE_BUF` (4096B) từ nhiều writer có thể làm hỏng dữ liệu, trong khi ghi $\le$ `PIPE_BUF` thì an toàn?
2. Bạn dùng `shm_open()` + `mmap()` để truyền struct chứa `char *name` giữa hai process — lỗi gì sẽ xảy ra ở process đọc và cách sửa đúng là gì?
3. So sánh ưu/nhược điểm của `AF_UNIX` (`SOCK_SEQPACKET`) so với `POSIX Message Queue` và `TCP loopback` cho một daemon điều khiển thiết bị trên Embedded Linux.
4. Điều gì xảy ra nếu một process đang giữ `PTHREAD_PROCESS_SHARED` mutex bị `kill -9`? Cơ chế nào giúp process còn lại không bị deadlock vĩnh viễn?
5. Giải thích vì sao kết hợp **Shared Memory Ring Buffer + `eventfd`** lại vượt trội hơn việc gửi toàn bộ dữ liệu trực tiếp qua pipe/socket trong pipeline xử lý ảnh 60 FPS.

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.04](../04-thread-concurrency/README.md) · [03.06 →](../06-memory-management/README.md)
