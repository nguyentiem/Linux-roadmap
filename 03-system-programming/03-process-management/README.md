# 03.03 · Process Management

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.02](../02-system-call/README.md) · [03.04 →](../04-thread-concurrency/README.md)

> Mã đối chiếu **B03**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · PID, vòng đời và copy-on-write (bài [12](../../02-linux-fundamentals/10-process-thread-signal/README.md), [16](../02-system-call/README.md), [17](../../04-kernel-internals/02-quan-ly-bo-nho/README.md)). **Trọng tâm thực hành** · Quản lý tiến trình con từ C.

## Vì sao một dòng log xuất hiện hai lần sau fork?

Nếu stdout còn giữ chuỗi trong bộ đệm lúc fork, cha và con mỗi bên nhận một bản. Khi cả hai gọi exit, mỗi bên đẩy chuỗi ra một lần. Thử fflush(stdout) trước fork trong chương trình đơn luồng rồi so tệp log.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu bản chất tiến trình Linux (`task_struct`), vòng đời và các trạng thái tiến trình, cơ chế tạo tiến trình (`fork`/`vfork`/`clone`/`exec` + Copy-on-Write), xử lý tiến trình kết thúc (Zombie/Orphan), và cách tổ chức Daemon, Process Group, Session.
> **Liên hệ MCU/FreeRTOS**: Một Task trong FreeRTOS có TCB (`StaticTask_t`) và stack riêng nhưng **dùng chung không gian nhớ** với mọi task khác (tương đương Thread trên Linux). Một **Process** trên Linux nặng hơn và an toàn hơn: nó có không gian địa chỉ ảo riêng (MMU), bảng File Descriptor riêng, và bảng Signal riêng. Nếu một Process bị crash, các Process khác vẫn sống bình thường.

---

## Sơ đồ trực quan: Vòng đời Tiến trình (States) & Cơ chế fork() + Copy-on-Write + exec()

![edfasd](diagrams/03-process-lifecycle-cow.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/03-process-lifecycle-cow.drawio.svg`](diagrams/03-process-lifecycle-cow.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên (Biểu đồ trạng thái)**: Tiến trình di chuyển liên tục giữa `R` (Running/Ready) và 2 kiểu ngủ: `S` (ngủ chờ sự kiện, nhận được signal) và `D` (ngủ không ngắt được trong kernel I/O — không thể `kill -9`). Khi thoát sẽ vào `Z` (Zombie) cho tới khi tiến trình cha gọi `waitpid()`.
- **Nửa dưới trái (Copy-on-Write)**: Ngay sau `fork()`, cha và con dùng chung khung RAM vật lý ở chế độ **Read-Only** nên không tốn thời gian sao chép toàn bộ RAM. Chỉ khi một bên *ghi*, MMU mới kích hoạt Page Fault để tách riêng đúng trang 4 KB đó.
- **Nửa dưới phải (`execve()`)**: Thay mới toàn bộ vùng nhớ ELF (Text/Data/Heap/Stack) nhưng **giữ nguyên PID** và các FD không có cờ `FD_CLOEXEC`.

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. Program vs Process, PCB, `task_struct`, PID & PPID

### Định nghĩa & Cơ chế
- **Program**: Thực thể **tĩnh** nằm trên đĩa (file ELF chứa mã máy và dữ liệu khởi tạo).
- **Process**: Thực thể **động** — một phiên bản đang thực thi của Program, bao gồm không gian địa chỉ ảo (`.text`, `.data`, Heap, Stack), trạng thái thanh ghi CPU, bảng File Descriptor mở, biến môi trường, và quyền hạn (UID/GID). Một Program có thể chạy đồng thời thành nhiều Process độc lập.
- **PCB (Process Control Block) & `struct task_struct`**: Trong Linux Kernel, PCB được hiện thực bởi cấu trúc dữ liệu khổng lồ **`struct task_struct`** (`<linux/sched.h>`), chứa mọi siêu dữ liệu để quản lý một tiến trình/luồng:
  - Định danh (`pid`, `tgid`), trạng thái (`__state`), thông tin lập lịch (`prio`, `sched_entity`).
  - Con trỏ tới bảng trang bộ nhớ (`mm_struct`), bảng file mở (`files_struct`), bảng signal (`signal_struct`), hệ thống file (`fs_struct`).
  - Liên kết cây tiến trình (`parent`, `real_parent`, danh sách `children`, `sibling`).
- **PID (Process ID) & PPID (Parent Process ID)**:
  - **PID**: Số nguyên dương duy nhất định danh tiến trình. Tiến trình User Space đầu tiên do Kernel khởi chạy là `init` / `systemd` có **PID 1** (không bao giờ được chết, nếu chết Kernel Panic).
  - **PPID**: PID của tiến trình cha đã sinh ra nó. Mọi tiến trình trên Linux tạo thành một **cây tiến trình** duy nhất có gốc là PID 1 (xem bằng `pstree -p`).

### Ví dụ minh họa
```c
#include <stdio.h>
#include <unistd.h>

int main(void) {
    printf("My PID = %d, Parent PPID = %d\n", getpid(), getppid());
    return 0;
}
```
```bash
# Xem cây tiến trình và thông tin PCB xuất ra qua /proc
pstree -p
cat /proc/$$/status | grep -E "Name|State|Pid|PPid|Threads"
```

### Ngữ cảnh dùng trong thực tế
- Phân tách kiến trúc hệ thống nhúng thành các tiến trình độc lập (vd: `network_mgr`, `sensor_svc`, `ota_agent`) để lỗi bộ nhớ ở module mạng không làm sập module điều khiển phần cứng cốt lõi.

### Lưu ý & Bẫy thường gặp
- **PID tái sử dụng (PID wrap-around)**: Giới hạn mặc định nằm ở `/proc/sys/kernel/pid_max` (32768 hoặc 4194304). Khi tiến trình cũ chết và bị thu dọn, PID đó có thể được cấp lại cho tiến trình khác → gửi `kill(old_pid, SIGTERM)` mà không chắc nó còn sống có thể giết nhầm tiến trình mới (Linux 5.3+ giải quyết bằng `pidfd_open()`).

---

## 2. Process Lifecycle, Process States & Context Switching

### Định nghĩa & Cơ chế
Trong vòng đời (Created → Ready → Running → Blocked/Stopped → Terminated), tiến trình Linux chuyển đổi giữa các trạng thái hiển thị qua cột `STAT` của lệnh `ps` / `top`:

```
              fork()/clone()
                    │
                    ▼
          ┌───► [ R: Running / Runnable ] ◄───┐
          │        │         │        │       │
   wake up│   sleep│    I/O  │ SIGSTOP│       │SIGCONT
          │        ▼         ▼        ▼       │
          ├── [ S: Interruptible ]  [ T: Stopped ]
          └── [ D: Uninterruptible ]
                       │
                    exit()
                       ▼
              [ Z: Zombie ] ──wait()──► [ X: Dead ]
```

| Mã trạng thái | Tên | Ý nghĩa & Đặc điểm |
|---|---|---|
| **`R`** | Running / Runnable | Đang chạy trên CPU hoặc đang nằm trong runqueue chờ scheduler cấp CPU |
| **`S`** | Interruptible Sleep | Đang ngủ chờ sự kiện (socket, pipe, `sleep()`, mutex). **Có thể** đánh thức sớm bằng Signal |
| **`D`** | Uninterruptible Sleep | Đang ngủ sâu trong Kernel chờ phần cứng/I/O đĩa/NFS. **KHÔNG thể đánh thức hay giết kể cả `kill -9`** cho tới khi I/O hoàn tất! |
| **`T`** | Stopped / Traced | Tạm dừng bởi `SIGSTOP`/`SIGTSTP` (`Ctrl+Z`) hoặc đang bị debugger (`gdb`/`strace`) dừng (`t`) |
| **`Z`** | Zombie (Defunct) | Đã chạy xong, giải phóng hầu hết RAM/FD, nhưng vẫn giữ lại `task_struct` và exit code chờ cha gọi `wait()` |
| **`X`** | Dead | Đang bị xóa hoàn toàn khỏi hệ thống (gần như không bao giờ kịp thấy trong `ps`) |

- **Context Switching**: Quá trình Kernel tạm dừng tiến trình A và chuyển CPU sang chạy tiến trình B:
  1. Lưu toàn bộ thanh ghi CPU (PC, SP, thanh ghi đa dụng, FPU/NEON) của A vào kernel stack / `task_struct`.
  2. Chuyển thanh ghi bảng trang MMU (**CR3** trên x86, **TTBR0** trên ARM64) sang `mm_struct` của B.
  3. Nạp lại thanh ghi của B và tiếp tục thực thi.
  - **Chi phí ẩn (Indirect Cost)**: Ngoài vài trăm chu kỳ lưu/nạp thanh ghi, đổi bảng trang làm **TLB miss** và **L1/L2 CPU Cache lạnh (cold cache)** — đây mới là chi phí lớn nhất của Context Switch giữa hai Process khác nhau.

### Ví dụ minh họa
```bash
# Theo dõi số lần context switch tự nguyện (voluntary: chờ I/O) và bị cưỡng ép (nonvoluntary: hết timeslice)
grep ctxt /proc/<pid>/status
# voluntary_ctxt_switches:    1204
# nonvoluntary_ctxt_switches: 18

# Tìm các tiến trình đang bị kẹt ở trạng thái D hoặc Z
ps -eo pid,ppid,stat,wchan:20,comm | grep -E " [DZ]"
```

### Ngữ cảnh dùng trong thực tế
- Khi thiết bị Embedded có NFS mount bị rớt mạng hoặc driver SPI/eMMC bị treo DMA, tiến trình đọc file sẽ kẹt vĩnh viễn ở trạng thái **`D`**. Soi cột `wchan` (Wait Channel) hoặc `/proc/<pid>/stack` giúp chỉ thẳng tên hàm trong Kernel nơi tiến trình đang bị kẹt.

### Lưu ý & Bẫy thường gặp
- **`kill -9` không giết được tiến trình trạng thái `D` và `Z`**:
  - Trạng thái `D`: Kernel không xử lý signal cho tới khi syscall rời khỏi uninterruptible wait.
  - Trạng thái `Z`: Tiến trình đã chết rồi! Muốn dọn Zombie phải gửi signal/sửa code của **tiến trình cha (PPID)** (hoặc giết tiến trình cha để PID 1 dọn hộ).

---

</details>

## 3. `fork()`, `vfork()`, `clone()`, `exec()` Family & Copy-on-Write (CoW)

### Định nghĩa & Cơ chế
Khác với Windows (`CreateProcess` làm 1 bước), Unix/Linux tách việc tạo tiến trình mới thành 2 bước độc lập: **nhân bản (`fork`)** rồi **thay thế mã thực thi (`exec`)**. Giữa 2 bước đó, tiến trình con có thể tự do chỉnh sửa FD (`dup2` cho pipe/redirection), đổi thư mục, hạ quyền UID mà không ảnh hưởng cha.

- **`fork()`**: Nhân bản tiến trình cha tạo ra con. Gọi 1 lần, **trả về 2 lần**: trả về `0` trong tiến trình con, trả về `child_pid > 0` trong tiến trình cha (hoặc `-1` nếu lỗi).
- **Copy-on-Write (CoW)**: `fork()` *không* copy toàn bộ RAM vật lý của cha (sẽ cực chậm và lãng phí nếu con lập tức gọi `exec()`). Thay vào đó, Kernel chỉ copy bảng trang (Page Table) và đánh dấu tất cả các trang dữ liệu chung giữa cha và con thành **Read-Only**. Chỉ khi cha hoặc con thực hiện thao tác **ghi**, MMU kích hoạt Page Fault → Kernel lúc đó mới cấp phát một trang vật lý mới và copy đúng trang 4 KB đó.
- **`vfork()`**: Phiên bản cổ (từ thời chưa có CoW) tạo con dùng chung hẳn không gian địa chỉ với cha và **treo tiến trình cha** cho đến khi con gọi `exec()` hoặc `_exit()`. Cực kỳ nguy hiểm (con sửa biến stack hay gọi `return` sẽ phá hỏng stack của cha); chỉ còn hữu ích trên hệ thống **no-MMU Linux** (uClinux) hoặc dùng `posix_spawn()` thay thế.
- **`clone()`**: Syscall gốc cấp thấp bên dưới Linux. Thực chất trong glibc hiện đại, cả `fork()`, `vfork()` và `pthread_create()` đều gọi xuống `clone()`/`clone3()` với các bộ cờ khác nhau:
  - Tạo Process (`fork`): không chia sẻ bộ nhớ/FD.
  - Tạo Thread (`pthread_create`): bật `CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD`.
  - Tạo Container (Docker): dùng cờ `CLONE_NEWPID | CLONE_NEWNET | CLONE_NEWNS` (Linux Namespaces).
- **`exec()` family**: Nạp chương trình mới **đè hoàn toàn** lên vùng nhớ (`.text`, `.data`, Heap, Stack) của tiến trình hiện tại nhưng **giữ nguyên PID**, PPID và các FD không có cờ `FD_CLOEXEC`. Nếu thành công, `exec()` *không bao giờ quay về*.

| Hàm | Truyền tham số | Tự tìm trong `PATH`? | Truyền `envp` riêng? |
|---|---|---|---|
| `execl(path, arg0, ..., NULL)` | Danh sách (`l` = list) | Không | Không |
| `execlp(file, arg0, ..., NULL)` | Danh sách (`l`) | Có (`p` = PATH) | Không |
| `execv(path, argv)` | Mảng (`v` = vector) | Không | Không |
| `execvp(file, argv)` | Mảng (`v`) | Có (`p`) | Không |
| `execve(path, argv, envp)` | Mảng (`v`) — **Syscall thật** | Không | Có (`e` = env) |

### Ví dụ minh họa
```c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/wait.h>

int main(void) {
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 1;
    }
    if (pid == 0) {
        /* Tiến trình con */
        char *args[] = {"ls", "-la", "/tmp", NULL};
        execvp("ls", args);
        perror("execvp failed"); /* Chỉ chạy tới đây nếu exec lỗi */
        _exit(127);              /* PHẢI dùng _exit(), không dùng exit() */
    }
    /* Tiến trình cha */
    int status = 0;
    waitpid(pid, &status, 0);
    if (WIFEXITED(status))
        printf("Child %d exited with code %d\n", pid, WEXITSTATUS(status));
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- Viết supervisor/watchdog trên thiết bị nhúng: cha quản lý cấu hình, gọi `fork()` + `execve()` để khởi chạy worker, giám sát nếu worker crash thì tự khởi động lại.
- Trên thiết bị RAM nhỏ (64–128 MB) khi ứng dụng chính đã chiếm 70% RAM: gọi `fork()` có thể thất bại với `ENOMEM` (nếu tắt memory overcommit) ngay cả khi sắp gọi `exec()` → giải pháp thực tế là dùng **`posix_spawn()`** (dùng `vfork` an toàn bên dưới trong glibc).

### Lưu ý & Bẫy thường gặp
- **Bẫy double-flush `stdio` buffer sau `fork()`**: Nếu gọi `printf("hello")` (chưa có `\n` hoặc redirect file nên vẫn nằm trong buffer User Space) rồi `fork()`, cả cha lẫn con đều copy buffer đó và cùng in `"hello"` 2 lần! Luôn `fflush(NULL)` trước `fork()`, và dùng `_exit()` trong con nếu `exec` lỗi.
- **FD leak qua `exec()`**: Mọi file/socket mở trước `fork()` mặc định vẫn mở trong chương trình mới sau `exec()`. Luôn mở FD với cờ **`O_CLOEXEC`** / **`SOCK_CLOEXEC`** để Kernel tự đóng chúng khi `exec()`.
- **`fork()` trong chương trình đa luồng (Multi-threaded)**: Cực kỳ nguy hiểm! Sau `fork()`, tiến trình con *chỉ còn duy nhất luồng gọi `fork()`*; mọi mutex đang bị các luồng khác giữ trong cha sẽ bị khóa vĩnh viễn trong con → deadlock nếu con gọi `malloc()` hay `printf()`. Trong app đa luồng, giữa `fork()` và `exec()` chỉ được gọi các hàm **Async-Signal-Safe**.

---

## 4. `wait()`, `waitpid()`, `exit()`, `_exit()`, Zombie & Orphan

### Định nghĩa & Cơ chế
- **`exit(status)` (thư viện C)** vs **`_exit(status)` (syscall `_exit`/`exit_group`)**:
  - `exit()`: Chạy các handler đăng ký qua `atexit()`, **flush và đóng toàn bộ `stdio` stream** (`stdout`, `FILE*`), rồi mới gọi `_exit()`.
  - `_exit()`: Nhảy thẳng vào Kernel chấm dứt tiến trình ngay lập tức, **không** flush buffer User Space, không chạy destructor C++/atexit.
- **`wait(&status)` & `waitpid(pid, &status, options)`**: Thu hồi (reap) tiến trình con đã kết thúc và đọc mã thoát qua macro `WIFEXITED(st)` / `WEXITSTATUS(st)` (thoát bình thường) hoặc `WIFSIGNALED(st)` / `WTERMSIG(st)` (bị giết bởi signal).
  - `waitpid(-1, &status, WNOHANG)`: Non-blocking — kiểm tra có con nào chết không, nếu chưa thì trả `0` ngay (dùng trong vòng lặp hoặc `SIGCHLD` handler).
- **Zombie Process (`Z`)**: Con đã gọi `exit()` nhưng cha **chưa** gọi `wait()`/`waitpid()`. Tuy không tốn RAM dữ liệu nhưng nó vẫn chiếm 1 slot PID và 1 `task_struct` trong Kernel. Nếu tiến trình server liên tục sinh con mà quên `wait()`, bảng PID sẽ cạn kiệt (`fork` trả lỗi `EAGAIN`).
- **Orphan Process**: Cha chết trước con. Con trở thành mồ côi và được Kernel tự động gán lại `PPID` (reparenting) cho tiến trình **subreaper** gần nhất (đăng ký bằng `prctl(PR_SET_CHILD_SUBREAPER, 1)`) hoặc mặc định về **PID 1 (`init`/`systemd`)**. PID 1 luôn gọi `wait()` định kỳ nên Orphan không bao giờ trở thành Zombie lâu dài.

### Ví dụ minh họa
Tránh Zombie hoàn toàn bằng 1 trong 2 cách chuẩn:
```c
/* Cách 1: Không quan tâm exit code của con -> nhờ Kernel tự dọn (POSIX.1-2001) */
signal(SIGCHLD, SIG_IGN);

/* Cách 2: Cần đọc exit code -> bắt SIGCHLD và gom hết con bằng vòng lặp WNOHANG */
static void sigchld_handler(int sig) {
    (void)sig;
    int saved_errno = errno;
    while (waitpid(-1, NULL, WNOHANG) > 0) {
        /* Phải dùng vòng while vì nhiều SIGCHLD có thể bị gộp thành 1! */
    }
    errno = saved_errno;
}
```

### Ngữ cảnh dùng trong thực tế
- Container (Docker/Podman): Nếu đặt một app thường (không biết gọi `wait()`) làm PID 1 bên trong container, các tiến trình con mồ côi sẽ tích tụ thành hàng nghìn Zombie! Đó là lý do cần dùng `--init` (`tini`/`dumb-init`) làm PID 1 trong container.

### Lưu ý & Bẫy thường gặp
- Trong `SIGCHLD` handler, **phải dùng `while (waitpid(-1, &st, WNOHANG) > 0)`** thay vì gọi `wait()` một lần duy nhất, vì Standard Signal không xếp hàng (2 con chết gần cùng lúc có thể chỉ phát sinh 1 lần `SIGCHLD`).

---

## 5. Daemon Process, Process Group (PGID), Session (SID) & Controlling Terminal

### Định nghĩa & Cơ chế
Để quản lý Job Control trong shell (`Ctrl+C`, `Ctrl+Z`, background `&`), Linux nhóm tiến trình thành 2 cấp phân cấp:

```
Session (SID = 1000, gắn với 1 Controlling Terminal /dev/pts/0)
 ├── Process Group 1000 (Background):  [ bash (PID 1000, leader) ]
 └── Process Group 1050 (Foreground):  [ cat (PID 1050, leader) ] | [ grep (PID 1051) ]
                                        ▲
                      Nhấn Ctrl+C gửi SIGINT tới TOÀN BỘ Foreground PGID 1050!
```

- **Process Group (`PGID`)**: Tập hợp một hoặc nhiều tiến trình liên quan (ví dụ các lệnh nối nhau trong 1 pipeline `cmd1 | cmd2`). Gửi `kill(-pgid, SIGTERM)` sẽ gửi tín hiệu tới *toàn bộ* tiến trình trong group.
- **Session (`SID`)**: Tập hợp một hoặc nhiều Process Group, thường gắn với tối đa 1 **Controlling Terminal (CTTY)** (vd UART `/dev/ttyS0` hoặc SSH `/dev/pts/0`). Khi terminal đóng/rớt kết nối SSH, Kernel gửi **`SIGHUP`** tới session leader.
- **`setsid()`**: Tạo một Session mới hoàn toàn và Process Group mới với `SID = PGID = PID`, đồng thời **tách rời khỏi Controlling Terminal cũ**. (Lưu ý: `setsid()` sẽ lỗi nếu tiến trình hiện tại đang là Process Group Leader — đó là lý do phải `fork()` trước rồi để cha thoát).
- **Daemon Process**: Tiến trình chạy ngầm liên tục không có Controlling Terminal (`?` trong cột `TTY` của `ps`), thường có PPID = 1, ghi log qua `syslog` hoặc `journald`.

**Quy trình tạo Daemon cổ điển (Double-Fork)**:
1. `fork()` lần 1 → cha thoát (con không còn là PG leader, sẵn sàng gọi `setsid()`).
2. `setsid()` → tạo session mới, cắt đứt Controlling Terminal.
3. `fork()` lần 2 → cha (session leader) thoát. Con không phải session leader nên **không bao giờ vô tình chiếm lại Controlling Terminal** khi `open("/dev/tty...", O_RDWR)` mà quên cờ `O_NOCTTY`.
4. `umask(0)` và `chdir("/")` (tránh khóa thư mục mount point khiến không `umount` được).
5. Đóng các FD cũ và chuyển hướng FD 0, 1, 2 (`stdin`/`stdout`/`stderr`) sang `/dev/null`.

### Ví dụ minh họa
```c
#include <fcntl.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>

void daemonize(void) {
    pid_t pid = fork();
    if (pid < 0) _exit(1);
    if (pid > 0) _exit(0);            /* 1. Cha thoát */

    if (setsid() < 0) _exit(1);       /* 2. Session mới, tách CTTY */

    pid = fork();
    if (pid < 0) _exit(1);
    if (pid > 0) _exit(0);            /* 3. Không còn là session leader */

    umask(0);
    if (chdir("/") < 0) _exit(1);     /* 4. Không giữ thư mục đang mount */

    int devnull = open("/dev/null", O_RDWR);
    if (devnull >= 0) {
        dup2(devnull, STDIN_FILENO);  /* 5. Redirect 0, 1, 2 vào /dev/null */
        dup2(devnull, STDOUT_FILENO);
        dup2(devnull, STDERR_FILENO);
        if (devnull > 2) close(devnull);
    }
}
```

### Ngữ cảnh dùng trong thực tế
- Trên hệ thống Embedded Linux chạy **BusyBox init / SysVinit**, viết daemon dịch vụ (như MQTT client, Modbus gateway) dùng hàm `daemonize()` hoặc `daemon(0, 0)` của glibc.
- Trên hệ thống hiện đại dùng **`systemd`** (Yocto mặc định dùng systemd): **KHÔNG NÊN tự double-fork**! Hãy chạy tiến trình ở foreground (`Type=simple` hoặc `Type=notify` với `sd_notify`), để `systemd` trực tiếp quản lý cgroups, restart, thu thập log `stdout`/`stderr` và PID chính xác.

### Lưu ý & Bẫy thường gặp
- **Bẫy giữ thư mục làm việc trên USB/SD card**: Nếu daemon chạy từ `/mnt/sdcard` mà quên `chdir("/")`, khi người dùng gọi `umount /mnt/sdcard` hệ thống sẽ báo `target is busy` mãi mãi.
- **Bẫy đóng FD 0, 1, 2 mà không trỏ vào `/dev/null`**: Nếu chỉ `close(0); close(1); close(2);`, file đầu tiên daemon mở sau đó (vd file database hoặc socket) sẽ chiếm FD `0`, `1`, hoặc `2`! Khi một thư viện vô tình gọi `printf()`/`perror()`, nó sẽ ghi rác trực tiếp vào file database hoặc socket đó!

---

## Kinh nghiệm nâng cao & Đào sâu
- **Tối ưu tạo tiến trình với `clone3()` & `pidfd`**: Trên Linux hiện đại (5.3+), `pidfd` đại diện cho một tiến trình bằng File Descriptor. Bạn có thể đẩy `pidfd` vào `epoll_wait()` để chờ nhiều tiến trình con thoát mà không cần đụng vào `SIGCHLD` handler phức tạp, đồng thời triệt tiêu 100% lỗi race condition PID reuse.
- **Linux `cgroups` v2 và `OOM` bảo vệ dịch vụ nhúng**: Trong một hệ thống có nhiều Process, quản lý vòng đời không chỉ là `fork`/`wait`. Bạn có thể nhóm các process vào các `cgroup` (qua systemd `MemoryMax=`, `CPUQuota=`) để đảm bảo một tiến trình camera bị rò rỉ RAM sẽ bị OOM Killer giết trong phạm vi giới hạn của nó mà không ảnh hưởng đến tiến trình điều khiển thời gian thực.
- **Phân biệt `tgid` và `pid` trong Kernel**: Bên trong Linux Kernel, `task_struct->pid` thực chất là ID của từng **Thread (TID)**, còn cái mà User Space gọi là **PID** (qua `getpid()`) thực chất là `task_struct->tgid` (Thread Group ID — bằng `pid` của luồng chính). Đó là lý do Linux gọi cả Process lẫn Thread là *task*.

---

## Tự kiểm tra nhanh
1. Tại sao `fork()` có thể nhân bản một tiến trình đang chiếm 500 MB RAM trong chưa đầy 1 ms? Điều gì xảy ra ngay khi tiến trình con sửa đổi 1 biến toàn cục sau `fork()`?
2. Tiến trình của bạn bị kẹt ở trạng thái `D` và một tiến trình khác ở trạng thái `Z`. Tại sao `kill -9` đều vô tác dụng với cả hai, và cách xử lý đúng cho từng trường hợp là gì?
3. Giải thích 2 lý do tại sao trong quy trình tạo Daemon cổ điển phải gọi `fork()` hai lần (trước và sau `setsid()`), và tại sao phải trỏ FD 0, 1, 2 vào `/dev/null` thay vì chỉ `close()` chúng?
4. Tại sao trong tiến trình con sau `fork()`, nếu `execve()` thất bại thì bắt buộc phải gọi `_exit()` thay vì `exit()`?
5. Tại sao trong một ứng dụng đa luồng (multi-threaded), gọi `fork()` rồi tiếp tục gọi `malloc()` hoặc `printf()` trong tiến trình con lại có nguy cơ gây Deadlock cực cao?

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.02](../02-system-call/README.md) · [03.04 →](../04-thread-concurrency/README.md)
