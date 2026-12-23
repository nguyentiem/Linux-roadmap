# 02.02 · Linux Fundamentals

[Trang chính](../../README.md) · [Sử dụng Linux](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 02.01](../01-cai-dat-va-lab/README.md) · [02.03 →](../03-terminal-va-shell/README.md)

> Mã đối chiếu **B01**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · User/kernel, shell, quyền và gói (bài [03](../../01-computer-os-fundamentals/03-kien-truc-linux/README.md), [06](../03-terminal-va-shell/README.md), [07](../04-thu-muc-va-file/README.md), [08](../05-file-va-luong-du-lieu/README.md), [10](../07-user-va-phan-quyen/README.md), [11](../08-package-va-thu-vien/README.md)). **Trọng tâm thực hành** · Chọn phần cứng và truy vết syscall.

## Vì sao đọc đồng hồ có thể không thấy syscall?

Nhân có thể cung cấp mã vDSO và trang dữ liệu thời gian cho ứng dụng. Với đồng hồ được hỗ trợ, thư viện đọc ngay trong user space. Vì vậy khi trace chương trình gọi clock_gettime, thiếu dòng tương ứng chưa chứng minh hàm không chạy.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Nắm vững điều kiện phần cứng tối thiểu để chạy được hệ điều hành Linux, kiến trúc phân tầng User/Kernel Space, cách giao tiếp qua Shell, FHS, phân quyền, dòng I/O và quản lý gói phần mềm.
> **Liên hệ MCU/FreeRTOS** · Trên MCU không có MMU, các task thường chia sẻ không gian địa chỉ. Bài này xét Linux có MMU, nơi nhân thiết lập ánh xạ và quyền truy cập cho từng tiến trình. Ứng dụng thường dùng driver qua lời gọi hệ thống. Một số driver cũng cho phép ánh xạ vùng thiết bị vào tiến trình bằng mmap.

---

## Sơ đồ trực quan: Kiến trúc Linux phân tầng & Cấu hình phần cứng tham khảo

![Kiến trúc Linux phân tầng & Cấu hình phần cứng tham khảo](diagrams/01-linux-architecture-hw.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/01-linux-architecture-hw.drawio.svg`](diagrams/01-linux-architecture-hw.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nhìn từ dưới lên (Hardware → Kernel → User)**: 6 khối màu vàng minh họa một bo mạch điển hình. MMU dịch địa chỉ và kiểm tra quyền theo bảng trang do nhân thiết lập.
- **Đường đi System Call (mũi tên đỏ)**: Ứng dụng C/C++ hoặc Shell không chạm thẳng driver mà đi qua wrapper của `glibc`/`musl` → nạp syscall number → lệnh trap (`SVC #0` / `SYSCALL`) vào đúng subsystem trong Kernel.
- **Đường tắt vDSO (mũi tên tím đứt nét)**: Các hàm gọi cực dày như `clock_gettime()` đọc thẳng trang nhớ Read-Only do Kernel ánh xạ sẵn vào User Space để tránh tốn hàng trăm nanosecond chuyển mức đặc quyền.

---
<a id="phan-cung"></a>

## 0. Cấu hình phần cứng tham khảo để chạy Linux

### Chọn bo mạch cho bài thực hành
Không phải vi điều khiển (MCU) nào cũng chạy được Linux. Để chạy **Linux tiêu chuẩn (có MMU)**, phần cứng (thường gọi là **MPU / Application SoC**) cần được đánh giá theo sáu mục dưới đây. Các dung lượng chỉ là ví dụ. Hãy đo kích thước ảnh và lượng RAM cao nhất khi chạy tải thực tế, kể cả lúc cập nhật.

| Thành phần phần cứng | Cấu hình minh họa | Lý do kỹ thuật trong Linux |
|---|---|---|
| **1. Kiến trúc CPU (ISA) & Privilege Modes** | CPU **32-bit hoặc 64-bit** thuộc kiến trúc được kernel hỗ trợ (`ARM Cortex-A`, `ARM64`, `RISC-V`, `x86/x86_64`, `MIPS`...); có tối thiểu **2 mức đặc quyền phần cứng** (User/Kernel) và **lệnh nguyên tử (Atomic instructions)** (`LDREX/STREX`, `CAS`/`LSE`, `LR/SC`). | Linux không hỗ trợ 8-bit/16-bit MCU (AVR, PIC, MSP430). Cần chế độ đặc quyền để ngăn User Space thực thi lệnh hệ thống/chạm phần cứng, và lệnh atomic để xây dựng spinlock/mutex trong kernel. |
| **2. MMU (Memory Management Unit)** | **Bắt buộc cho Linux tiêu chuẩn** (phân biệt rõ nhất giữa MCU như Cortex-M và MPU như Cortex-A). | Dịch địa chỉ ảo → vật lý (Paging), phân tách không gian bộ nhớ giữa các process, hỗ trợ `fork()` + Copy-on-Write, Demand Paging và nạp Shared Library (`.so`). |
| **3. Bộ nhớ RAM (DRAM / SRAM ngoài)** | Ví dụ **~8–16 MB** (kernel cắt gọn tối đa + BusyBox + `musl`); có thể dự trù **64–128 MB** (256–512 MB+ nếu có GUI/Qt/Container). | Khác MCU chạy XIP trực tiếp từ Flash nhỏ, nhiều bo nạp kernel vào RAM và cần RAM cho Page Tables, Page Cache, Heap/Stack nhiều tiến trình. |
| **4. Lưu trữ không bay hơi (Storage)** | Ví dụ **8–16 MB** (SPI NOR Flash cho hệ siêu tối giản); thực tế sản phẩm có OTA A/B cần **64–256 MB NAND** hoặc **≥ 4 GB eMMC / SD card**. | Chứa Bootloader (SPL + U-Boot), Kernel Image (`zImage`/`Image`), Device Tree (`.dtb`) và Root Filesystem (SquashFS/UBIFS/ext4). |
| **5. Hardware Timer & Interrupt Controller** | Có **System/High-Res Hardware Timer** (vd ARM Generic Timer) và **Interrupt Controller** (vd ARM GIC, RISC-V PLIC/CLINT). | Timer cung cấp nhịp cho preemptive scheduler (`tick`/`hrtimer`), đo thời gian; bộ điều khiển ngắt phân phối, ưu tiên và định tuyến IRQ đa nhân (SMP). |
| **6. Cơ chế Boot & Serial Console (UART)** | **Boot ROM** + **SRAM nội** (đủ nạp SPL để khởi tạo DDR controller); **UART** (tối thiểu 1 cổng TX/RX). | DRAM ngoài không tự chạy khi vừa cấp nguồn — Boot ROM nạp SPL vào SRAM nội để cấu hình RAM rồi mới nạp U-Boot/Kernel. UART thường được dùng để xem boot log (`earlycon`), điều khiển U-Boot và bring-up. |

### So sánh nhanh: MCU (FreeRTOS) vs MPU/SoC (Embedded Linux)

| Tiêu chí | MCU (STM32F4/H7, ESP32, nRF52) | Embedded Linux SoC (i.MX6ULL, Allwinner V3s/T113, AM335x, RPi) |
|---|---|---|
| Lõi CPU điển hình | ARM Cortex-M0/M3/M4/M7, Xtensa | ARM Cortex-A7/A53/A55, RISC-V C906/U74 |
| Bảo vệ bộ nhớ | Không có hoặc **MPU** (bảo vệ vùng phẳng) | **MMU** đầy đủ (Virtual Memory + Paging) |
| RAM / Flash điển hình | Vài chục KB – 1 MB SRAM / 128 KB – 2 MB Flash | 64 MB – 4 GB DDR / 16 MB Flash – 32 GB eMMC |
| Thời gian khởi động | Vài ms | Vài trăm ms (tối ưu) đến vài giây – vài chục giây |
| Ngữ cảnh mạnh nhất | Real-time cứng, siêu tiết kiệm pin, BOM rẻ | Networking phức tạp, TLS, đa tiến trình, GUI, AI/Camera, bảo mật cao |

### Ví dụ kiểm tra phần cứng trên hệ thống Linux đang chạy
```bash
lscpu | grep -E "Architecture|Model name|CPU\(s\)"   # Kiến trúc CPU & số nhân
free -h                                              # Dung lượng RAM khả dụng
lsblk                                                # Thiết bị lưu trữ (eMMC, SD, NVMe)
cat /proc/interrupts | head -n 10                    # Interrupt controller (GIC/APIC) & timer IRQ
dmesg | grep -iE "MMU|Memory:|uart|serial" | head    # Log khởi tạo RAM, MMU, UART lúc boot
```

### Ngữ cảnh dùng trong thực tế
- **Chọn chip cho sản phẩm mới**: Khi yêu cầu có Ethernet/Wi-Fi + TLS/MQTT + OTA an toàn + web server/giao diện → chọn MPU chạy Linux (vd Allwinner T113/V3s có sẵn 64–128 MB DDR tích hợp bên trong chip dạng SIP giúp giảm độ phức tạp đi dây mạch PCB DDR). Ngược lại, cảm biến dùng pin chạy nhiều năm hoặc điều khiển động cơ chu kỳ µs → chọn MCU + FreeRTOS (hoặc kết hợp SoC dị thể kiểu **i.MX8M / STM32MP1**: Cortex-A chạy Linux + Cortex-M chạy FreeRTOS trên cùng 1 chip).

### Lưu ý & Bẫy thường gặp
- **Ngoại lệ Linux không cần MMU (`CONFIG_MMU=n` / uClinux)**: Một số nền tảng hỗ trợ Linux không MMU. Khi đó không thể dựa vào bảng trang để tách tiến trình hay dùng fork theo cơ chế copy-on-write. Cần kiểm tra hỗ trợ của kernel, thư viện và ứng dụng cho từng bo.
- **Đừng chỉ nhìn thông số phần cứng — hãy kiểm tra Mainline Linux & BSP Support**: Một SoC cấu hình mạnh nhưng SDK kernel cũ rích (vd kernel 4.9 đóng mã nguồn, thiếu driver mainline) sẽ khiến chi phí maintain, vá lỗi bảo mật và nâng cấp về sau tăng gấp nhiều lần.

---

## 1. Linux Architecture, Kernel Space vs User Space & System Call

### Định nghĩa & Cơ chế
Kiến trúc Linux chia làm 3 lớp chính, được bảo vệ bằng mức đặc quyền phần cứng (CPU Privilege Levels: ARM `EL0`/`EL1`, x86 `Ring 3`/`Ring 0`):

```
+-------------------------------------------------------------+
| User Space (EL0 / Ring 3) — Không gian địa chỉ ảo riêng     |
|  [Ứng dụng C/C++]  [Shell / Bash]  [Daemons]                |
|        |                 |                                  |
|  [Thư viện chuẩn: glibc / musl]  (wrapper: open, read...)   |
+========|=================|==================================+
         | System Call (lệnh SVC trên ARM / SYSCALL trên x86)
+========v=================v==================================+
| Kernel Space (EL1 / Ring 0) — Toàn quyền truy cập phần cứng |
|  [Syscall Interface]                                        |
|  [VFS] [Process Sched] [Memory Mgmt] [Network Stack]        |
|  [Device Drivers: GPIO, I2C, SPI, Ethernet, DMA...]         |
+-------------------------------------------------------------+
| Hardware: CPU, MMU, RAM, Flash, Peripherals                 |
+-------------------------------------------------------------+
```

- **User Space**: Nơi chạy ứng dụng, shell, thư viện (`glibc`/`musl`). Truy cập trang không hợp lệ có thể dẫn tới SIGSEGV. Nếu ghi vượt biên mảng nhưng vẫn nằm trong trang được phép ghi, MMU không phát hiện được lỗi logic đó.
- **Kernel Space**: Chạy nhân Linux (monolithic kernel) và driver. Một lỗi truy cập con trỏ ở đây gây **Kernel Panic** (treo toàn hệ thống, tương đương HardFault trên MCU).
- **System Call (Syscall)**: Cổng giao tiếp duy nhất và an toàn từ User Space vào Kernel Space. Ứng dụng thường gọi hàm wrapper trong C library (vd `write()`), thư viện nạp số hiệu syscall (syscall number) vào thanh ghi (ARM64: `x8`, x86-64: `rax`) và thực thi lệnh trap (`svc #0` / `syscall`) để CPU chuyển sang chế độ đặc quyền.

| Đặc điểm | Function Call thường | System Call |
|---|---|---|
| Chuyển mức đặc quyền CPU | Không (vẫn ở EL0/Ring 3) | Có (EL0 → EL1 → EL0) |
| Chi phí (latency) | Vài chu kỳ CPU (~ns) | Hàng trăm ns đến µs (save context, flush pipeline/KPTI) |
| Không gian bộ nhớ | Chung stack/heap tiến trình | Chuyển sang Kernel Stack, copy dữ liệu (`copy_from_user`) |

### Ví dụ minh họa
Gọi syscall trực tiếp không qua wrapper `write()`, và theo dõi syscall của một lệnh bằng `strace`:

```c
#define _GNU_SOURCE
#include <unistd.h>
#include <sys/syscall.h>

int main(void) {
    const char msg[] = "Hello via raw syscall\n";
    /* Tương đương write(1, msg, sizeof(msg) - 1) */
    syscall(SYS_write, STDOUT_FILENO, msg, sizeof(msg) - 1);
    return 0;
}
```

```bash
# Soi toàn bộ syscall khi thực thi chương trình (cực kỳ hữu ích khi debug)
strace -e trace=openat,read,write ./a.out
```

### Ngữ cảnh dùng trong thực tế
- Khi chương trình trên board Embedded lỗi "Permission denied" hoặc "No such file or directory" mà không in rõ file nào, chạy `strace` giúp thấy ngay syscall `openat()` nào thất bại và mã `errno` trả về.
- Tối ưu hiệu năng I/O: gom nhiều lần ghi nhỏ thành 1 lần `write()` lớn (buffering) để giảm số lần chuyển đổi User ↔ Kernel.

### Lưu ý & Bẫy thường gặp
- **Nhầm lẫn C library call và Syscall**: `printf()`, `fopen()`, `malloc()` là hàm User Space (glibc); chúng *có thể* gọi syscall (`write`, `openat`, `brk`/`mmap`) bên dưới nhưng không phải gọi 1-1.
- Một số syscall thường xuyên như `gettimeofday()`, `clock_gettime()` được tối ưu qua **vDSO** (virtual Dynamic Shared Object) — kernel map sẵn trang nhớ đọc-only chứa thời gian vào User Space để tránh tốn chi phí trap.

---

<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 2. Shell, Bash, Linux Commands & Shell Scripting

### Định nghĩa & Cơ chế
- **Shell**: Chương trình thông dịch lệnh (command interpreter) chạy ở User Space, nhận chuỗi lệnh từ người dùng/script, phân tích cú pháp, gọi `fork()` + `exec()` để chạy các binary tương ứng.
- **Bash (Bourne-Again SHell)**: Shell phổ biến nhất trên desktop/server Linux (hỗ trợ array, `[[ ]]`, process substitution). Trên Embedded Linux siêu nhẹ (BusyBox), shell mặc định thường là **ash** hoặc **dash** (tuân chuẩn **POSIX `/bin/sh`** — không có tính năng mở rộng của Bash).
- **Linux Commands**: Gồm 2 loại:
  - *Built-in* (`cd`, `export`, `echo`, `exit`): Chạy trực tiếp trong tiến trình shell (vì `cd` cần đổi thư mục làm việc của chính shell đó).
  - *External binary* (`/bin/ls`, `/usr/bin/grep`, hoặc symlink tới `/bin/busybox`). Kiểm tra bằng `type <cmd>`.
- **Shell Scripting**: Tự động hóa quy trình build, khởi động dịch vụ, kiểm tra phần cứng trên target.

### Ví dụ minh họa
Script kiểm tra sức khỏe dịch vụ Embedded (viết chuẩn POSIX `/bin/sh` hoặc Bash an toàn):

```bash
#!/usr/bin/env bash
set -euo pipefail   # -e: dừng khi lỗi; -u: báo lỗi biến chưa khai báo; pipefail: bắt lỗi trong pipe

readonly LOG_DIR="/var/log/sensor"
readonly TARGET_IFACE="${1:-eth0}"   # Tham số $1, mặc định là eth0

if [[ ! -d "$LOG_DIR" ]]; then
    mkdir -p "$LOG_DIR"
fi

# Kiểm tra giao diện mạng có link UP hay không
if ip link show "$TARGET_IFACE" 2>/dev/null | grep -q "state UP"; then
    printf '[OK] %s is UP\n' "$TARGET_IFACE"
else
    printf '[ERR] %s is DOWN\n' "$TARGET_IFACE" >&2
    exit 1
fi
```

Các nhóm lệnh cốt lõi kỹ sư Embedded dùng hàng ngày:
- Hệ thống & phần cứng: `uname -a`, `dmesg -T`, `lscpu`, `free -h`, `df -h`, `lsblk`, `lsusb`, `lspci`.
- File & tìm kiếm: `find /etc -name "*.conf"`, `grep -rn "eth0" /etc/`, `awk`, `sed`, `tar -czf`, `dd`, `hexdump -C`.
- Tiến trình & mạng: `ps aux`, `top`/`htop`, `ss -tulpn`, `ip addr`, `ip route`, `ping`.

### Ngữ cảnh dùng trong thực tế
- Viết init script (`/etc/init.d/`), script OTA update, script test dây chuyền sản xuất (factory test: kiểm tra UART, GPIO, Wi-Fi, lưu log).
- Viết wrapper script trong CI/CD build Yocto/Buildroot.

### Lưu ý & Bẫy thường gặp
- **Bashism trên BusyBox**: Viết `#!/bin/sh` nhưng dùng `[[ ]]` hoặc mảng `arr=(a b)` sẽ chạy được trên PC (nếu `/bin/sh` trỏ tới bash) nhưng **chết ngay** trên board nhúng chạy BusyBox `ash`. Luôn test với `shellcheck` hoặc viết thuần POSIX nếu target không cài Bash.
- **Quên ngoặc kép `"$var"`**: Khi biến chứa dấu cách hoặc rỗng, lệnh `rm -rf $DIR/*` có thể biến thành `rm -rf /*` (thảm họa). Luôn bao biến bằng `"$var"`.

---

## 3. Filesystem Hierarchy (FHS), Users, Groups & Permissions

### Định nghĩa & Cơ chế
Linux không có ổ `C:\`, `D:\`. Mọi phân vùng (Flash, SD card, RAM disk, NFS) đều được gắn (**mount**) vào một cây thư mục duy nhất gốc `/` theo chuẩn **FHS (Filesystem Hierarchy Standard)**:

| Thư mục | Vai trò cốt lõi | Ghi chú Embedded |
|---|---|---|
| `/bin`, `/sbin` | Binary thiết yếu cho user / root (`sh`, `ls`, `mount`, `init`) | Thường chứa symlink tới `busybox` |
| `/usr` | Ứng dụng, thư viện (`/usr/bin`, `/usr/lib`, `/usr/include`) | Có thể đặt trên phân vùng Read-Only (SquashFS) |
| `/etc` | File cấu hình hệ thống (`passwd`, `fstab`, `network/`) | Cần writable hoặc overlayfs nếu lưu config |
| `/dev` | Device nodes đại diện phần cứng (`/dev/ttyS0`, `/dev/i2c-1`, `/dev/mtd0`) | Quản lý bởi `devtmpfs` + `udev`/`mdev` |
| `/proc` | Pseudo-FS (RAM) xuất thông tin Kernel & Process (`/proc/cpuinfo`, `/proc/<pid>/maps`) | Không tốn dung lượng Flash |
| `/sys` | Pseudo-FS (`sysfs`) xuất cây thiết bị, driver, GPIO, thermal, power | Giao tiếp cấu hình driver từ user space |
| `/var`, `/tmp` | Dữ liệu thay đổi (log, spool) và file tạm | `/tmp` thường mount `tmpfs` (RAM) tránh mòn Flash |
| `/lib` | Shared libraries cốt lõi & kernel modules (`/lib/modules/<ver>`) | Nơi chứa `ld-linux*.so` và `libc.so` |
| `/boot`, `/mnt`, `/opt` | Kernel image/DTB; điểm mount tạm; phần mềm hãng thứ 3 | |

- **Users & Groups**: Định danh bằng số nguyên **UID** và **GID** (lưu trong `/etc/passwd`, `/etc/group`, mật khẩu hash trong `/etc/shadow`). `UID 0` là `root` (toàn quyền). Mỗi tiến trình mang *Real UID*, *Effective UID (EUID)* (dùng để kernel kiểm tra quyền truy cập), và *Saved UID*.
- **Permissions (9 bit cơ bản + 3 bit đặc biệt)**:
  - Cơ bản: `r` (4), `w` (2), `x` (1) chia cho 3 nhóm **User (u) / Group (g) / Others (o)**. Với *thư mục*, `r` là liệt kê tên file, `w` là tạo/xóa file trong đó, `x` là quyền đi qua (`cd`/truy cập inode bên trong).
  - **SUID (`4000`, `rwsr-xr-x`)**: Khi thực thi file có SUID, EUID của tiến trình đổi thành chủ sở hữu file (vd `/usr/bin/passwd` chạy với quyền `root` để sửa `/etc/shadow`).
  - **SGID (`2000`, `rwxr-sr-x`)**: Trên file thực thi → chạy với EGID của group file. Trên *thư mục* → file mới tạo bên trong tự thừa hưởng group của thư mục đó.
  - **Sticky bit (`1000`, `rwxrwxrwt`)**: Trên thư mục công cộng như `/tmp`, mọi user đều tạo được file nhưng *chỉ chủ sở hữu file (hoặc root)* mới xóa/đổi tên được file của mình.
  - **umask**: Mặt nạ trừ bit quyền mặc định khi tạo file mới. File mặc định bắt đầu từ `0666`, thư mục từ `0777`. Công thức: `mode = default & ~umask`. Ví dụ `umask 0022` → file mới là `0644` (`rw-r--r--`), thư mục mới là `0755` (`rwxr-xr-x`).

### Ví dụ minh họa
```bash
# Cấp quyền đọc/ghi serial port cho user bình thường mà không cần sudo
sudo usermod -aG dialout devuser

# Tạo thư mục chia sẻ nhóm: mọi file tạo trong đó thuộc group "embedded"
sudo mkdir -p /opt/shared
sudo chgrp embedded /opt/shared
sudo chmod 2775 /opt/shared      # 2 = SGID, 775 = rwxrwxr-x

# Kiểm tra umask và quyền file thực tế
umask                            # vd: 0022
ls -ld /tmp /usr/bin/passwd
# drwxrwxrwt ... /tmp            (t = Sticky bit + x)
# -rwsr-xr-x ... /usr/bin/passwd (s = SUID + x)
```

### Ngữ cảnh dùng trong thực tế
- Nguyên tắc **Least Privilege** trên sản phẩm IoT/Gateway: không chạy daemon ứng dụng dưới quyền `root`; tạo user riêng (`appuser`), gán vào các group thiết bị cần thiết (`gpio`, `i2c`, `dialout`) thông qua `udev rules`.
- Trên Flash (eMMC/NAND), mount `/` dạng Read-Only (`ro`), chỉ mở `tmpfs` cho `/tmp`, `/run` và một phân vùng riêng cho `/data` để tránh hỏng filesystem khi mất điện đột ngột.

### Lưu ý & Bẫy thường gặp
- **Bẫy `chmod 777`**: Giải quyết lỗi quyền bằng `chmod 777` mở toang lỗ hổng bảo mật; ngoài ra SSH sẽ *từ chối* dùng private key nếu quyền rộng hơn `600`.
- **SUID trên shell script**: Linux Kernel **bỏ qua bit SUID trên script** (`#!/bin/sh`) để chống lỗ hổng race condition/injection; SUID chỉ có tác dụng trên binary ELF.
- Chữ `S`/`T` viết HOA trong `ls -l` (vd `rwSr-xr-x`) nghĩa là có bật SUID/Sticky nhưng **thiếu bit `x`** ở bên dưới → thường là cấu hình sai.

---

## 4. Environment Variables, Standard Streams, Redirection & Pipeline

### Định nghĩa & Cơ chế
- **Environment Variables**: Tập các cặp `KEY=VALUE` nằm ở đỉnh stack của tiến trình, truyền từ tiến trình cha sang con khi `fork()`/`exec()`. Ví dụ cốt lõi: `PATH` (thứ tự tìm binary), `LD_LIBRARY_PATH` (đường dẫn tìm `.so`), `HOME`, `ARCH`, `CROSS_COMPILE`.
  - Biến shell nội bộ (`FOO=1`) chỉ tồn tại trong shell hiện tại; dùng `export FOO=1` để đẩy vào môi trường truyền cho tiến trình con.
- **Standard Streams (3 File Descriptor mở sẵn cho mọi tiến trình)**:
  - `stdin` (**FD 0**): Luồng nhập chuẩn (mặc định: bàn phím/terminal).
  - `stdout` (**FD 1**): Luồng xuất dữ liệu chuẩn (mặc định: terminal, **line-buffered** nếu nối terminal, **fully-buffered** nếu redirect ra file/pipe!).
  - `stderr` (**FD 2**): Luồng xuất lỗi (mặc định: **unbuffered** để lỗi hiển thị ngay cả khi chương trình crash).
- **Redirection**: Shell dùng syscall `open()` + `dup2()` để trỏ lại FD 0, 1, 2 sang file hoặc FD khác trước khi `exec()`.
- **Pipeline (`cmd1 | cmd2`)**: Tạo một kernel buffer (anonymous pipe, mặc định 64 KB trên Linux) nối `stdout` của `cmd1` trực tiếp vào `stdin` của `cmd2`. Hai lệnh chạy **đồng thời**, tự động điều tiết tốc độ (backpressure: pipe đầy thì `cmd1` ngủ, pipe rỗng thì `cmd2` ngủ).

### Ví dụ minh họa
```bash
# 1. Truyền biến môi trường chỉ cho 1 lệnh duy nhất (không làm bẩn shell hiện tại)
ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- make -j$(nproc)

# 2. Redirection chuẩn: tách stdout và stderr, hoặc gộp cả hai
./sensor_app > out.log 2> err.log        # tách riêng
./sensor_app > all.log 2>&1              # ĐÚNG: trỏ FD 1 vào all.log trước, rồi FD 2 vào nơi FD 1 đang trỏ
./sensor_app 2>&1 > all.log              # SAI: FD 2 trỏ ra màn hình cũ, sau đó mới đổi FD 1!

# 3. Đọc log kernel liên tục, lọc lỗi I2C, vừa in màn hình vừa ghi file
dmesg -w | grep --line-buffered -i "i2c" | tee i2c_debug.log
```

### Ngữ cảnh dùng trong thực tế
- Chạy daemon dưới `systemd` hoặc container: ghi log ra `stdout`/`stderr` thay vì tự xoay file log, để hệ thống ngoài thu thập.
- Phân tích log hàng trăm MB trên board nhúng bằng chuỗi pipe (`zcat app.log.gz | awk '/ERR/ {print $4}' | sort | uniq -c | sort -nr | head`) mà không tốn RAM đọc hết file.

### Lưu ý & Bẫy thường gặp
- **Bẫy buffering của `stdout` trong Pipe**: Khi viết app C dùng `printf("temp=%d\n", t);` rồi pipe sang `grep` hoặc redirect vào file, `stdout` chuyển từ line-buffered sang fully-buffered (4 KB) → người dùng thấy log **không in ra** dù app vẫn đang chạy. Khắc phục: gọi `fflush(stdout)`, `setvbuf(stdout, NULL, _IOLBF, 0)`, hoặc chạy qua `stdbuf -oL`.
- **Thứ tự `> file 2>&1`**: Shell xử lý redirection từ trái sang phải. Ghi ngược `2>&1 > file` là lỗi kinh điển.

---

## 5. Package Management

### Định nghĩa & Cơ chế
Package Manager giải quyết việc đóng gói binary + config + script cài đặt, quản lý **dependency tree**, chữ ký số xác thực và nâng cấp/gỡ bỏ sạch sẽ.

| Hệ sinh thái | Định dạng gói | Low-level tool | High-level tool (tự giải dependency) | Ngữ cảnh phổ biến |
|---|---|---|---|---|
| **Debian / Ubuntu** | `.deb` | `dpkg` | `apt` / `apt-get` | Host dev PC, Raspberry Pi, Jetson |
| **RHEL / Fedora** | `.rpm` | `rpm` | `dnf` (trước là `yum`) | Enterprise Linux, một số hệ thống Yocto cấu hình `PACKAGE_CLASSES = "package_rpm"` |
| **Embedded Linux** | `.ipk` (cấu trúc giống `.deb`) | — | `opkg` | OpenWrt, Yocto/OpenEmbedded tối giản |

*Lưu ý*: Trên nhiều hệ thống Embedded Linux sản xuất (Buildroot, Yocto tối ưu dung lượng), **không cài sẵn package manager** trên target để tiết kiệm Flash và khóa chặt phiên bản firmware; cập nhật phần mềm dùng cơ chế **A/B OTA image** (RAUC, Mender, SWUpdate) thay vì `apt upgrade`.

### Ví dụ minh họa
```bash
# Debian/Ubuntu (Host dev)
sudo apt update && sudo apt install -y build-essential gdb-multiarch
dpkg -L libssl-dev            # Xem gói này đã cài những file nào ở đâu
dpkg -S /usr/include/stdio.h  # Tra ngược file này thuộc gói nào

# OpenWrt / Yocto target dùng opkg
opkg update
opkg install tcpdump strace
opkg files tcpdump

# Fedora / RHEL
sudo dnf install -y gcc-c++ strace
rpm -qf /usr/bin/gcc          # Tra ngược file thuộc gói RPM nào
```

### Ngữ cảnh dùng trong thực tế
- Trên host Linux, dùng `dpkg -S` / `apt-file search` để tìm gói `-dev` chứa header bị thiếu khi biên dịch cross-toolchain hoặc kernel (`libncurses-dev`, `libssl-dev`, `bison`, `flex`).
- Trên router OpenWrt hay thiết bị phát triển nội bộ dùng Yocto, dựng local HTTP feed server và dùng `opkg` để đẩy nhanh gói ứng dụng `.ipk` lên board khi dev thay vì flash lại toàn bộ image.

### Lưu ý & Bẫy thường gặp
- **Không dùng `apt`/`opkg` cập nhật từng gói lẻ ở môi trường production IoT** nếu không có cơ chế rollback: mất điện giữa chừng khi đang giải nén `libc` có thể làm brick thiết bị (khác hoàn toàn A/B partition atomic update).
- Trên Debian/Ubuntu, gói thư viện runtime (`libfoo`) và gói header phát triển (`libfoo-dev`) tách riêng — thiếu header khi biên dịch là do chưa cài gói `-dev` (hoặc `-devel` trên RPM).

---

</details>

## Kinh nghiệm nâng cao & Đào sâu
- **Chi phí thực sự của Syscall & Spectre/Meltdown (KPTI)**: Trên CPU hiện đại, cơ chế bảo vệ Kernel Page Table Isolation (KPTI) khiến mỗi syscall phải đổi bảng trang nhớ và làm suy giảm TLB hit rate. Đây là lý do các ứng dụng hiệu năng cực cao sinh ra `io_uring`, `vDSO`, và `eBPF` để giảm thiểu tần suất chuyển ngữ cảnh User ↔ Kernel.
- **Capabilities thay vì Root toàn phần**: Linux chia nhỏ quyền `root` thành hàng chục **Linux Capabilities** (`CAP_NET_BIND_SERVICE` để mở port < 1024, `CAP_SYS_NICE` để đặt độ ưu tiên RT, `CAP_NET_RAW` để mở raw socket). Thay vì bật SUID root cho binary, hãy gán đúng capability cần thiết bằng `setcap cap_net_raw+ep ./my_sniffer`.
- **Không nên nhầm `BusyBox` là một shell đơn thuần**: BusyBox là một **multi-call binary** duy nhất (khoảng ~1 MB) gộp hơn 300 tiện ích (`sh`, `ls`, `mount`, `vi`, `udhcpc`...). Khi bạn gọi `/bin/ls` (là symlink tới `/bin/busybox`), BusyBox đọc `argv[0]` để quyết định chạy hàm `ls_main()`. Hiểu điều này giải thích vì sao các tùy chọn lệnh trên board nhúng bị cắt giảm so với GNU Coreutils trên Ubuntu.

---

## Tự kiểm tra nhanh
1. Tại sao một vi điều khiển ARM Cortex-M4 (512 KB Flash, 128 KB RAM) không chạy được Linux tiêu chuẩn? Nêu ít nhất 4 thành phần phần cứng điển hình của một SoC chạy Linux và giải thích vai trò của từng thành phần.
2. Tại sao một lỗi dereference con trỏ `NULL` trong ứng dụng User Space chỉ làm crash riêng tiến trình đó, còn trong Kernel Module lại làm treo cả board? Cơ chế phần cứng nào đứng sau sự bảo vệ này?
3. Giải thích sự khác biệt giữa `./app > log.txt 2>&1` và `./app 2>&1 > log.txt`, và tại sao `printf()` không thấy xuất hiện ngay lập tức khi redirect vào file hoặc pipe?
4. Trên một thư mục có quyền `drwxrwxrwt` và một file thực thi có quyền `-rwsr-xr-x`, chữ `t` và `s` có ý nghĩa cụ thể gì? Tại sao Linux bỏ qua bit SUID trên Bash script?
5. Một script viết bằng Bash chạy ngon trên PC Ubuntu nhưng báo lỗi cú pháp khi chạy trên board Embedded dùng BusyBox. Nguyên nhân thường gặp nhất là gì và phòng tránh ra sao?
6. Khi nào nên dùng `opkg`/`apt` trên thiết bị Embedded và khi nào nên loại bỏ hoàn toàn package manager để dùng cập nhật image A/B?

---

[Trang chính](../../README.md) · [Sử dụng Linux](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 02.01](../01-cai-dat-va-lab/README.md) · [02.03 →](../03-terminal-va-shell/README.md)
