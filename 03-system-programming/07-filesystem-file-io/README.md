# 03.07 · File System & File I/O

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.06](../06-memory-management/README.md) · [03.08 →](../08-signal-timer/README.md)

> Mã đối chiếu **B07**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Inode, chuyển hướng và lưu trữ (bài [07](../../02-linux-fundamentals/04-thu-muc-va-file/README.md), [08](../../02-linux-fundamentals/05-file-va-luong-du-lieu/README.md), [21](../../08-system-administration/01-storage-filesystem/README.md)). **Trọng tâm thực hành** · Phân biệt FD và open file description.

## Vì sao đọc bằng FD thứ hai lại mất byte đầu?

dup tạo số mô tả mới cùng tham chiếu trạng thái mở, kể cả vị trí đọc. Với tệp ABC vừa mở, đọc một byte từ bản gốc rồi một byte từ bản sao sẽ được A rồi B. Mở riêng hai lần thì được A rồi A.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Trên MCU/FreeRTOS, mỗi ngoại vi UART, SPI, Flash hay SD card có bộ hàm HAL riêng biệt. Trên Linux, triết lý **"Everything Is a File"** thống nhất gần như toàn bộ tài nguyên (file thường, thiết bị UART/I2C/GPIO, socket, pipe, thông số kernel) dưới một giao diện chung qua **File Descriptor** và **VFS**. Bài học này đi sâu từ kiến trúc 3 tầng FD–Open File–Inode đến các mô hình I/O hiện đại và cách chọn Filesystem chịu mất điện đột ngột trên Embedded Linux.

---

## Sơ đồ trực quan: Kiến trúc VFS 3 tầng (FD → Open File Description → Inode) & Đường đi I/O qua Page Cache

![Kiến trúc VFS 3 tầng (FD → Open File Description → Inode) & Đường đi I/O qua Page Cache](diagrams/07-filesystem-file-io.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/07-filesystem-file-io.drawio.svg`](diagrams/07-filesystem-file-io.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên (Mô hình VFS 3 tầng)**: `fd 3` và `fd 4` (tạo bởi `dup(3)`) trỏ vào **cùng Open File Description #1** nên dùng chung con trỏ vị trí đọc `f_pos`; ngược lại `fd 5` (gọi `open()` lần 2) tạo **OFD #2 riêng** với `f_pos` độc lập dù cùng trỏ tới một `Inode`.
- **Nửa dưới (Đường đi ghi qua Page Cache)**: Gọi `write()` chỉ đẩy dữ liệu vào **Page Cache (RAM)** rồi trả về ngay. Dữ liệu chỉ thực sự an toàn trước sự cố mất điện sau khi gọi `fsync()`/`fdatasync()` xuống eMMC/NAND (hoặc đi đường tắt `O_DIRECT` bỏ qua Page Cache).

---
## 1. Everything Is a File, FD, FD Table, Open File Description và Inode

### Định nghĩa & Cơ chế
- **Everything Is a File**: Ứng dụng dùng chung bộ system call (`open`, `read`, `write`, `ioctl`, `close`, `poll`/`epoll`) để làm việc với file đĩa, thiết bị phần cứng (`/dev/ttyS0`, `/dev/i2c-1`), pipe, socket hay dữ liệu kernel (`/proc`, `/sys`).
- **Kiến trúc 3 tầng trong Kernel** (cực kỳ quan trọng khi học `dup()`, `fork()`, `lseek()`):
  1. **Per-Process FD Table** (`files_struct` trong `task_struct`): Bảng riêng của mỗi tiến trình, ánh xạ số nguyên **File Descriptor (FD)** (`0` = stdin, `1` = stdout, `2` = stderr, `3, 4...`) + cờ **`FD_CLOEXEC`** tới một Open File Description.
  2. **System-wide Open File Table — Open File Description (`struct file`)**: Tạo mới mỗi lần gọi `open()`. Chứa **file offset hiện tại** (`f_pos`), status flags (`O_RDONLY`, `O_NONBLOCK`, `O_APPEND`), reference count và con trỏ `f_op` (`file_operations`).
  3. **System-wide Inode Table (`struct inode`)**: Đại diện cho đối tượng file thật sự trên filesystem (mỗi file duy nhất 1 inode): lưu metadata (quyền, UID/GID, kích thước, timestamps, link count) và vị trí các data block.

```
Process A FD Table        Open File Description (struct file)      Inode (struct inode)
+----+-----------+        +-------------------------------+        +--------------------+
| 3  |  CLOEXEC  |------->| offset=100, O_RDWR, refcnt=2  |------->| ino=4210, size=... |
| 4  | (dup of 3)|------->| (dùng chung offset & flags!)  |        | data blocks [...]  |
+----+-----------+        +-------------------------------+        +--------------------+
                                                                             ^
Process B FD Table        +-------------------------------+                  |
| 3  | (open mới)|------->| offset=0,   O_RDONLY, refcnt=1|------------------+
+----+-----------+        +-------------------------------+
```
- **Hệ quả cốt lõi**:
  - Sau `dup()`/`dup2()` hoặc sau `fork()`, hai FD trỏ vào **cùng một Open File Description** → **dùng chung file offset** và status flags (`O_NONBLOCK`).
  - Hai lần gọi `open()` độc lập trên cùng đường dẫn tạo **hai Open File Description riêng** (offset độc lập) nhưng trỏ vào **cùng một Inode**.

### Ví dụ minh họa
```bash
# Quan sát FD đang mở, offset và flags của một process
ls -l /proc/$$/fd
cat /proc/$$/fdinfo/0
```

### Ngữ cảnh dùng trong thực tế
- Shell redirect (`cmd > log.txt 2>&1`): dùng `dup2(fd_log, 1)` và `dup2(1, 2)` khiến `stdout` và `stderr` dùng chung 1 offset → log ghi nối tiếp nhau không đè lên nhau.

### Lưu ý & Bẫy thường gặp
- **FD Leak**: Mỗi process có giới hạn `ulimit -n` (thường 1024 mặc định). Quên `close()` trong nhánh xử lý lỗi khiến daemon nhận lỗi `EMFILE` ("Too many open files") và ngừng nhận kết nối sau vài giờ/ngày chạy.

---

## 2. Inode, Dentry và Virtual File System (VFS)

### Định nghĩa & Cơ chế
- **Virtual File System (VFS)**: Lớp trừu tượng hướng đối tượng trong Linux Kernel nằm giữa system call interface và các filesystem cụ thể (`ext4`, `UBIFS`, `FAT32`, `NFS`, `procfs`). Nhờ VFS, `read(fd, ...)` chỉ gọi hàm ảo `file->f_op->read_iter(...)` mà không cần biết dữ liệu nằm trên ổ SSD, NAND Flash hay mạng.
- **4 đối tượng cốt lõi của VFS**:
  - `super_block`: Đại diện một filesystem đã được mount (loại FS, block size, root dentry).
  - `inode`: Đại diện metadata + nội dung một file/thư mục. **Inode KHÔNG chứa tên file**!
  - `dentry` (Directory Entry): Đối tượng trong RAM nối **tên đường dẫn (path component)** tới một `inode`, tạo thành cây thư mục. Toàn bộ cache này gọi là **dcache** — giúp phân giải đường dẫn `/etc/network/interfaces` siêu nhanh mà không phải đọc lại đĩa.
  - `file`: Open File Description đại diện cho phiên mở file của process.

### Ví dụ minh họa
```bash
# Xem thông tin Inode của file (inode number, link count, blocks, timestamps)
stat /etc/hostname
df -i /                 # Kiểm tra tổng số inode còn trống trên phân vùng
```

### Ngữ cảnh dùng trong thực tế
- Hiểu VFS là bước đệm trực tiếp để viết **Character Device Driver**: driver chỉ cần đăng ký bảng hàm `struct file_operations` (`.open`, `.read`, `.write`, `.unlocked_ioctl`, `.mmap`, `.poll`) vào VFS.

### Lưu ý & Bẫy thường gặp
- **"No space left on device" dù `df -h` còn 50% dung lượng**: Hệ thống đã **cạn sạch Inode** (`df -i` báo 100%) do hàng triệu file log/cache siêu nhỏ!

---

## 3. Các System Call I/O Cốt Lõi

### Định nghĩa & Cơ chế
- **`open(path, flags, mode)`**: Mở/tạo file, luôn trả về FD nhỏ nhất còn trống. Luôn truyền thêm cờ **`O_CLOEXEC`** (để FD tự đóng khi gọi `exec()`, tránh rò rỉ FD sang tiến trình con).
- **`read(fd, buf, count)` / `write(fd, buf, count)`**: Đọc/ghi tối đa `count` byte tại vị trí offset hiện tại rồi tự tăng offset.
  - **Short read / Short write**: `read()`/`write()` **không đảm bảo** xử lý đủ `count` byte trong 1 lần gọi (nhất là với socket, pipe, UART, hoặc khi bị signal cắt ngang) → **bắt buộc viết vòng lặp** đọc/ghi cho đủ.
  - **`EINTR`**: Nếu một signal tới trong khi syscall đang block (không đặt `SA_RESTART`), syscall trả `-1` với `errno == EINTR` → phải retry vòng lặp.
- **`close(fd)`**: Xóa mục trong FD Table, giảm refcnt của Open File Description; khi refcnt về 0 thì giải phóng `struct file` và gọi hàm `.release` của driver.
- **`lseek(fd, offset, whence)`**: Di chuyển file offset (`SEEK_SET`, `SEEK_CUR`, `SEEK_END`). Không áp dụng cho pipe/socket/FIFO (trả lỗi `ESPIPE`).
- **`ioctl(fd, request, ...)`**: Kênh điều khiển "out-of-band" gửi lệnh cấu hình đặc thù tới driver không diễn đạt được bằng `read`/`write` (ví dụ: đặt tốc độ baud UART `TCSETS`, chọn địa chỉ slave I2C `I2C_SLAVE`, cấu hình khung hình V4L2).
- **`dup(oldfd)` / `dup2(oldfd, newfd)`**: Nhân bản FD trỏ chung Open File Description. `dup2()` đóng `newfd` (nếu đang mở) và gán `oldfd → newfd` một cách **atomic** (dùng `dup3()` trên Linux nếu cần gắn luôn `O_CLOEXEC`).

### Ví dụ minh họa
```c
/* Pattern chuẩn Senior: write_all xử lý cả short write lẫn EINTR */
#include <errno.h>
#include <unistd.h>

ssize_t write_all(int fd, const void *buf, size_t len) {
    const unsigned char *p = buf;
    size_t total = 0;
    while (total < len) {
        ssize_t n = write(fd, p + total, len - total);
        if (n < 0) {
            if (errno == EINTR) continue; /* Bị signal cắt ngang -> thử lại */
            return -1;                    /* Lỗi thật sự */
        }
        total += (size_t)n;
    }
    return (ssize_t)total;
}
```
```c
/* Dùng ioctl cấu hình địa chỉ thiết bị I2C từ userspace */
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <sys/ioctl.h>

int fd = open("/dev/i2c-1", O_RDWR | O_CLOEXEC);
if (fd >= 0 && ioctl(fd, I2C_SLAVE, 0x48) == 0) {
    /* Sẵn sàng read()/write() tới cảm biến địa chỉ 0x48 */
}
```

### Ngữ cảnh dùng trong thực tế
- Giao tiếp ngoại vi Linux userspace (`spidev`, `i2c-dev`, `termios`/UART, `chardev GPIO v2`, `CAN socket`, `ethtool`).

### Lưu ý & Bẫy thường gặp
- **Bẫy đa luồng với `lseek()` + `read()`/`write()`**: Hai thread dùng chung FD sẽ tranh chấp (race) file offset → dùng **`pread()` / `pwrite()`** (truyền offset tường minh, atomic, không sửa `f_pos`).
- **Bẫy kiểm tra lỗi `close()`**: Với NFS hoặc ghi file buffered quan trọng, lỗi ghi đĩa trễ có thể chỉ được báo khi gọi `close()` hoặc `fsync()`.

---

## 4. Các Mô Hình I/O: Buffered/Unbuffered, Blocking/Non-blocking, Sync/Async

### Định nghĩa & Cơ chế
Cần phân biệt rạch ròi 3 trục khái niệm hay bị nhầm lẫn nhất trong Linux I/O:

| Trục phân loại | Nhánh A | Nhánh B | Điểm khác biệt bản chất |
|---|---|---|---|
| **Buffering** | **Buffered I/O (`stdio` `FILE*`: `fread`/`fprintf`)** | **Unbuffered I/O (`read`/`write` syscall) & `O_DIRECT`** | `stdio` gom dữ liệu trong **user-space buffer** để giảm số syscall; syscall `read`/`write` vẫn qua **Page Cache** kernel; mở bằng **`O_DIRECT`** mới bỏ qua luôn Page Cache (đọc/ghi thẳng đĩa). |
| **Waiting** | **Blocking I/O (mặc định)** | **Non-blocking I/O (`O_NONBLOCK`)** | Blocking ngủ tiến trình nếu chưa có dữ liệu; `O_NONBLOCK` trả về ngay lập tức với `-1` và `errno == EAGAIN`/`EWOULDBLOCK` để kết hợp `epoll`. |
| **Completion** | **Synchronous I/O** (`read`/`write`, `O_SYNC`, `O_DSYNC`) | **Asynchronous I/O** (POSIX AIO `aio_*`, **`io_uring`**) | Sync: caller đợi dữ liệu xong mới đi tiếp (`O_SYNC` ép đợi tới khi dữ liệu + metadata xuống hẳn phần cứng lưu trữ). Async: nộp yêu cầu rồi làm việc khác, nhận thông báo khi kernel hoàn tất. |

- **POSIX AIO (`aio_read`/`aio_write`)**: Trên glibc Linux thực chất mô phỏng bằng **thread pool ẩn trong user-space**, hiệu năng kém và không mở rộng tốt.
- **`io_uring` (Linux 5.1+)**: Kiến trúc Asynchronous I/O hiện đại dùng **2 ring buffer chia sẻ (Shared Memory)** giữa User và Kernel: **Submission Queue (SQ)** và **Completion Queue (CQ)**. Nộp hàng loạt yêu cầu (file I/O, socket, timeout) trong 1 lần gọi `io_uring_enter()` (thậm chí **0 syscall** ở chế độ `SQPOLL`), giảm mạnh context switch và vượt trội cả `epoll` + thread pool cho I/O cường độ cao.

### Ví dụ minh họa
```c
/* Bật O_NONBLOCK cho một FD (ví dụ UART hoặc socket) mà không làm mất flags cũ */
#include <fcntl.h>

int set_nonblock(int fd) {
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags < 0) return -1;
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
```

### Ngữ cảnh dùng trong thực tế
- **`O_NONBLOCK` + `epoll`**: Tiêu chuẩn vàng cho mọi network daemon và bộ thu thập dữ liệu đa cảm biến (UART/CAN/TCP trên 1 event loop).
- **`O_DIRECT`**: Cơ sở dữ liệu (SQLite WAL/PostgreSQL) hoặc ghi video liên tục vào thẻ SD/NVMe muốn tự quản lý cache, tránh làm tràn Page Cache đẩy ứng dụng khác ra khỏi RAM.

### Lưu ý & Bẫy thường gặp
- **Bẫy trộn lẫn `stdio` (`FILE*`) với `read()`/`write()` trên cùng FD**: Buffer user-space của `stdio` làm lệch offset thực trong kernel → mất hoặc đảo thứ tự dữ liệu. Phải `fflush()` trước khi chuyển, hoặc dùng duy nhất 1 tầng.
- **`O_NONBLOCK` KHÔNG có tác dụng trên regular file đĩa!** Trên Linux, đọc/ghi regular file luôn sẵn sàng ngay trong `epoll` và vẫn có thể block khi chờ đĩa/flash — muốn async file I/O thật sự phải dùng **`io_uring`** (hoặc worker thread riêng).
- **`O_DIRECT` yêu cầu alignment nghiêm ngặt**: Địa chỉ buffer, kích thước đọc/ghi và offset phải căn chỉnh theo kích thước sector đĩa (thường 512B hoặc 4096B), nếu không lỗi `EINVAL`.

---

## 5. Page Cache, `fsync()`, `fdatasync()` và File Locking

### Định nghĩa & Cơ chế
- **Page Cache**: Vùng RAM kernel dùng để cache dữ liệu đọc/ghi từ block device. Khi gọi `write()`, kernel thường chỉ chép dữ liệu vào Page Cache, đánh dấu trang là **dirty** và trả về thành công ngay (rất nhanh!). Các kernel thread nền (**writeback / flusher**) mới ghi dần dirty pages xuống đĩa sau vài giây (hoặc khi vượt ngưỡng `vm.dirty_ratio`).
- **Đảm bảo bền vững khi mất điện đột ngột (Power-Loss Safety)**:
  - **`fsync(fd)`**: Ép ghi toàn bộ dirty data **VÀ toàn bộ metadata** (kích thước, timestamps `mtime`, block pointers) xuống tận thiết bị lưu trữ vật lý rồi mới trả về.
  - **`fdatasync(fd)`**: Chỉ ép ghi dữ liệu và **metadata tối thiểu cần thiết để đọc lại được dữ liệu** (ví dụ kích thước file nếu tăng), bỏ qua cập nhật `mtime`/`atime` → nhanh hơn `fsync()` (giảm 1 lần ghi đĩa), lý tưởng cho ghi log/database append.
  - **Cực kỳ quan trọng**: Khi tạo file mới hoặc `rename()` thay thế file cấu hình, phải **`fsync()` cả FD của thư mục cha (parent directory)** để chắc chắn directory entry mới cũng đã xuống đĩa!
- **File Locking** (Trên Linux mặc định đều là **Advisory Lock** — các tiến trình phải cùng tự giác kiểm tra khóa; Mandatory Lock đã bị deprecate):
  - **`flock(fd, LOCK_EX | LOCK_NB)`**: Khóa toàn bộ file, gắn với **Open File Description (`struct file`)**. Nếu `fork()` hoặc `dup()`, cha-con dùng chung khóa; chỉ nhả khóa khi **tất cả** FD trỏ tới Open File Description đó đóng lại.
  - **`fcntl(fd, F_SETLK, &fl)` (POSIX Record Lock)**: Khóa được theo **dải byte (byte-range)**, hoạt động cả qua NFS, nhưng có một **bẫy kinh điển**: khóa gắn với cặp `(PID, inode)` — **chỉ cần đóng BẤT KỲ FD nào trong cùng process mở tới file đó** (kể cả FD mở bởi thư viện khác!) là **toàn bộ khóa POSIX trên file đó bị giải phóng ngay lập tức**! Linux bổ sung **`F_OFD_SETLK`** (Open File Description lock) để khắc phục lỗi thiết kế này.

### Ví dụ minh họa
```c
/* Pattern cập nhật file cấu hình AN TOÀN MẤT ĐIỆN (Atomic Config Update) */
int save_config_atomic(const char *dir, const char *tmp_path,
                       const char *final_path, const void *data, size_t len) {
    int fd = open(tmp_path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    if (fd < 0) return -1;
    if (write_all(fd, data, len) < 0 || fsync(fd) < 0) { close(fd); return -1; }
    close(fd);

    if (rename(tmp_path, final_path) < 0) return -1; /* Atomic trong cùng FS */

    int dfd = open(dir, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dfd >= 0) { fsync(dfd); close(dfd); } /* Bền vững metadata thư mục! */
    return 0;
}
```

### Ngữ cảnh dùng trong thực tế
- **Embedded Gateway / Router**: Tránh tình trạng mất điện giữa chừng khi đang ghi `/etc/app.conf` làm file biến thành 0 byte (brick thiết bị ở lần reboot sau). Luôn dùng pattern `write temp → fsync(file) → rename → fsync(dir)`.
- **PID Lock File (`/run/my_daemon.pid`)**: Dùng `flock()` đảm bảo tại một thời điểm chỉ có duy nhất một thực thể daemon đang chạy.

### Lưu ý & Bẫy thường gặp
- **Lạm dụng `fsync()` trên Flash**: Gọi `fsync()` trên từng dòng log nhỏ gây **Write Amplification** khủng khiếp và mài mòn eMMC/SD nhanh gấp trăm lần → nên gom batch theo chu kỳ hoặc ghi log vào RAM (`tmpfs`) rồi sync định kỳ/khi có lỗi.

---

## 6. Hard Link, Symbolic Link, Mount/Unmount và `/proc`, `/sys`, `/dev`

### Định nghĩa & Cơ chế
- **Hard Link (`ln src dst` / `link()`)**: Tạo thêm một **directory entry mới trỏ thẳng vào cùng số Inode** và tăng `link count` lên 1. Dữ liệu chỉ thật sự bị xóa khi `link count == 0` **VÀ** không còn process nào đang giữ FD mở tới inode đó. *Hạn chế*: không vượt ranh giới filesystem khác nhau, không link thư mục (tránh vòng lặp cây).
- **Symbolic Link / Symlink (`ln -s target link` / `symlink()`)**: Là một **inode riêng biệt** chứa chuỗi đường dẫn tới đích. Vượt được ranh giới filesystem, trỏ được tới thư mục, nhưng có thể trở thành **dangling link** (link hỏng) nếu đích bị xóa.
- **Mount & Unmount (`mount`, `umount`)**: Gắn cây thư mục của một filesystem (thiết bị block, MTD, `tmpfs`, NFS) vào một thư mục hiện hữu gọi là **mount point** trong cây VFS toàn cục. `umount` sẽ báo `EBUSY` nếu có process đang `cd` trong đó hoặc giữ FD mở (dùng `fuser -m` / `lsof` kiểm tra; `umount -l` chỉ làm lazy unmount gỡ khỏi namespace trước, chờ FD đóng mới giải phóng hẳn).
- **3 Virtual Filesystem cốt lõi của Linux**:
  - **`/proc` (`procfs`)**: Thông tin process (`/proc/<pid>/maps`, `fd`, `status`, `oom_score_adj`), thông tin kernel (`/proc/meminfo`, `/proc/interrupts`, `/proc/cmdline`) và tinh chỉnh tham số kernel runtime (`/proc/sys/...` qua `sysctl`).
  - **`/sys` (`sysfs`)**: Xuất toàn bộ **Linux Device Model** (bus, device, driver, class, kobject) theo cấu trúc chặt chẽ (1 file = 1 giá trị) — dùng để kiểm tra/điều khiển phần cứng (GPIO, PWM, LED, thermal, network interface, power management).
  - **`/dev` (`devtmpfs`)**: Chứa **device nodes** (character device `c`, block device `b` với cặp số `Major:Minor` ánh xạ tới driver), do kernel + `udev`/`mdev` tự động tạo khi phần cứng được probe hoặc hotplug.

### Ví dụ minh họa
```bash
# Kiểm tra thiết bị đang mount và kiểm soát phần cứng qua sysfs / procfs
mount | column -t
cat /sys/class/net/eth0/carrier          # 1 = cắm cáp có link, 0 = mất link
cat /proc/interrupts | grep -i eth       # Đếm số ngắt IRQ của NIC
ls -l /dev/ttyS0 /dev/mmcblk0            # Xem loại c/b và Major, Minor
```

### Ngữ cảnh dùng trong thực tế
- **OTA Update không gián đoạn**: Cập nhật thư viện hoặc binary bằng cách đổi symlink nguyên tử hoặc mount chuyển phân vùng A/B.
- **Debug nóng trong Embedded**: Khi một file log lớn bị `rm` nhưng dung lượng đĩa không giảm (`df` vẫn đầy) → tiến trình vẫn giữ FD mở (inode chưa xóa), tìm bằng `ls -l /proc/*/fd | grep deleted`.

---

## 7. Filesystem cho Embedded Linux: `ext4`, `tmpfs`, `SquashFS` và `UBIFS`

### Định nghĩa & Cơ chế
Thiết bị nhúng có 3 đặc thù khắc nghiệt hơn PC: **mất điện đột ngột bất cứ lúc nào**, **bộ nhớ Flash có số chu kỳ ghi/xóa hữu hạn (wear)** và **RAM/Flash hạn chế**. Chọn sai filesystem sẽ dẫn tới hỏng hệ thống ngoài hiện trường.

| Filesystem | Môi trường lưu trữ | Quyền | Nén | Chống mất điện & Đặc điểm chính |
|---|---|---|---|---|
| **`ext4`** | Block device có FTL (eMMC, SD, NVMe, SSD) | R/W | Không | Có **Journaling** (mặc định `data=ordered`: bảo vệ cấu trúc FS nhanh khi reboot). Không tự làm wear-leveling vì tin vào chip FTL bên trong eMMC/SD. |
| **`tmpfs`** | **RAM** (và swap nếu có) | R/W | Không | Tốc độ RAM siêu nhanh, kích thước cấp phát động theo dữ liệu thực (giới hạn `size=`), **mất sạch khi tắt nguồn**. Không gây mòn Flash! |
| **`SquashFS`** | Block device hoặc MTD (NOR/NAND) | **Read-Only** | **Rất cao** (LZ4/Zstd/XZ) | **Bất khả xâm phạm trước mất điện** (vì không bao giờ ghi), dung lượng nhỏ, nạp nhanh (LZ4). Chuẩn vàng cho RootFS nhúng. |
| **`UBIFS`** | **Raw NAND/NOR Flash** (chạy trên tầng **UBI / MTD**) | R/W | Có (LZO/Zstd) | Thiết kế riêng cho Raw Flash (không có FTL): tầng UBI lo **wear leveling toàn chip** + **bad block management**; UBIFS dùng cấu trúc log/tree **power-loss tolerant** tự nhiên. |

### Ví dụ minh họa
```bash
# Cấu trúc /etc/fstab tiêu chuẩn của một thiết bị Embedded Linux bền bỉ:
# 1. RootFS Read-Only (SquashFS hoặc ext4 mount ro) -> không bao giờ hỏng khi rút điện
# 2. /tmp, /var/log, /run gắn tmpfs -> ghi thoải mái không mòn Flash
# 3. /data phân vùng riêng (ext4 hoặc UBIFS) cho cấu hình/dữ liệu người dùng
mount -t tmpfs -o size=32M,noexec,nosuid tmpfs /var/log
mount -t overlay overlay -o lowerdir=/ro_root,upperdir=/data/upper,workdir=/data/work /mnt
```

### Ngữ cảnh dùng trong thực tế
- **Router OpenWrt / Camera IP / IoT Gateway**: Dùng **`SquashFS` (Read-Only RootFS) + `OverlayFS`** xếp chồng một phân vùng R/W nhỏ (`UBIFS` trên Raw NAND hoặc `ext4` trên eMMC) cho cấu hình thay đổi; mọi file tạm/log đưa vào **`tmpfs`**. Nhờ vậy thiết bị rút điện đột ngột 10.000 lần vẫn boot bình thường và có nút Factory Reset chỉ bằng cách xóa lớp upper!

### Lưu ý & Bẫy thường gặp
- **Tuyệt đối KHÔNG format `ext4` trực tiếp lên Raw NAND Flash**: Raw NAND không có bộ điều khiển FTL; `ext4` sẽ ghi liên tục vào khu vực superblock/journal cố định khiến block Flash đó hỏng chỉ sau vài tuần. Phải dùng **MTD → UBI → UBIFS**.
- **eMMC/SD mất điện vẫn hỏng `ext4`**: Dù `ext4` có journaling bảo vệ cấu trúc FS, các thẻ SD rẻ tiền có bộ đệm ghi nội bộ mất điện có thể hỏng bảng FTL. Luôn mount `noatime` (tránh ghi mỗi lần đọc file!), cân nhắc `ro` cho rootfs và dùng thẻ/eMMC chuẩn công nghiệp (pSLC, power-loss protection).

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Giảm ghi mòn Flash (Flash Wear Mitigation)**:
   - Kiểm tra lượng ghi thực tế của từng tiến trình bằng `iotop` hoặc `/proc/<pid>/io` (`write_bytes`).
   - Mount phân vùng dữ liệu với `noatime,commit=60` (tùy mức chấp nhận mất dữ liệu tối đa 60s), đưa `journald` về `Storage=volatile` (RAM) và chỉ flush log quan trọng/lỗi xuống Flash.
   - Đọc chỉ số sức khỏe eMMC bằng `mmc extcsd read /dev/mmcblk0` (xem `EXT_CSD_DEVICE_LIFE_TIME_EST_TYP_A/B`).
2. **Hiểu đường đi thực của một lệnh `read()`/`write()`**:
   `User Buffer → syscall trap → VFS (vfs_read) → Filesystem (ext4_file_read_iter) → Page Cache (hit thì copy_to_user luôn; miss thì phát BIO) → Block Layer (I/O Scheduler: mq-deadline/bfq/none) → Storage Driver (mmc/nvme) → DMA → Phần cứng`.
3. **File Descriptor cho hệ thống bảo mật**: Luôn dùng `openat()` kết hợp `O_CLOEXEC | O_NOFOLLOW` khi thao tác đường dẫn từ đầu vào không tin cậy để chống tấn công TOCTOU symlink race.

---

## Tự kiểm tra nhanh

1. Sau khi tiến trình gọi `fd2 = dup(fd1)` rồi gọi `lseek(fd1, 50, SEEK_SET)`, vị trí đọc tiếp theo của `fd2` là `0` hay `50`? Nếu thay `dup()` bằng một lần gọi `open()` thứ hai trên cùng file thì kết quả ra sao?
2. Tại sao hàm `read()` trên socket hoặc UART có thể trả về ít hơn số byte yêu cầu hoặc trả về `-1` với `EINTR` mà đó **không phải lỗi chết người**?
3. Giải thích sự khác nhau giữa `fflush()`, `fsync()` và `fdatasync()`. Vì sao để cập nhật file cấu hình an toàn khi mất điện đột ngột, chỉ gọi `fsync()` trên file mới là **chưa đủ**?
4. Tại sao cờ `O_NONBLOCK` giúp ích cho socket/pipe nhưng lại không ngăn `read()` trên regular file bị block bởi đĩa? Công nghệ Linux hiện đại nào giải quyết triệt để Async I/O cho cả file và socket?
5. Một thiết bị Embedded Linux dùng **Raw NAND Flash** (không có chip FTL) và yêu cầu chịu rút điện đột ngột liên tục: bạn sẽ thiết kế phân vùng RootFS, `/var/log` và `/data` bằng những filesystem nào? Giải thích lý do.

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.06](../06-memory-management/README.md) · [03.08 →](../08-signal-timer/README.md)
