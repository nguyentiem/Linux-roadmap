# 08.04 · Linux Security & Isolation

[Trang chính](../../README.md) · [Quản trị hệ thống và SRE](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 08.03](../03-xac-thuc-va-mac/README.md) · [08.05 →](../05-hardening-va-ban-va/README.md)

> Mã đối chiếu **B16**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Quyền, capability và cách ly (bài [10](../../02-linux-fundamentals/07-user-va-phan-quyen/README.md), [26](../03-xac-thuc-va-mac/README.md), [36](../09-container-cgroups/README.md)). **Trọng tâm thực hành** · Quản lý quyền trong tiến trình.

## Hạ quyền xong sao vẫn đọc được tệp?

Khi mở thành công tệp thường, tiến trình đã có FD với chế độ đọc. Đổi UID thường không thu hồi FD đó. Trong lab phân biệt kết quả đọc qua FD cũ với mở lại đường dẫn sau khi hạ quyền.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu mô hình bảo vệ nhiều lớp (Defense-in-Depth) của Linux — từ phân quyền tiến trình (UID/Capabilities), phòng thủ khai thác bộ nhớ (ASLR/NX/Canary), kiểm soát truy cập bắt buộc (SELinux/AppArmor/Seccomp) cho đến cô lập tiến trình hoàn chỉnh (Namespaces/Cgroups/Containers). Trên MCU không có MMU, một lỗi tràn buffer có thể chiếm toàn chip ngay lập tức; trên Linux, mục tiêu là **hạn chế tối đa quyền (Least Privilege)** và **khoanh vùng thiệt hại (Containment)** ngay cả khi một dịch vụ bị tấn công chiếm quyền điều khiển.

---

## Sơ đồ trực quan: Phòng thủ Đa tầng (5 Lớp) & Bản chất Cô lập Container trên Linux

![Phòng thủ Đa tầng (5 Lớp) & Bản chất Cô lập Container trên Linux](diagrams/16-security-defense-in-depth.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/16-security-defense-in-depth.drawio.svg`](diagrams/16-security-defense-in-depth.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Cột trái (5 lớp Defense-in-Depth)**: Một tiến trình được bảo vệ nhiều tầng nối tiếp: *Binary Hardening* (ASLR, NX, Canary, RELRO) → *Least Privilege* (UID ≠ 0 + đúng Capabilities) → *Seccomp-BPF* (lọc syscall) → *MAC* (SELinux/AppArmor) → *Read-Only RootFS (`dm-verity`)*.
- **Cột phải (Bản chất Container)**: Docker không phải máy ảo — nó ghép **Namespaces** (cô lập thứ tiến trình *nhìn thấy*) + **Cgroups v2** (giới hạn tài nguyên *dùng được*) + **OverlayFS** + Seccomp/Capabilities, tất cả vẫn chạy chung **một Host Linux Kernel**.

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. UID/GID, File Permissions, Linux Capabilities & Privilege Separation

### Định nghĩa & Cơ chế
- **UID & GID (User ID / Group ID)**:
  Mỗi tiến trình trong `struct cred` không chỉ có 1 UID mà mang **3 định danh UID** (và tương tự cho GID):
  - **Real UID (`ruid`)**: Ai là người khởi chạy tiến trình.
  - **Effective UID (`euid`)**: Quyền thực tế mà kernel dùng để kiểm tra khi tiến trình mở file hay gọi syscall (`euid == 0` là `root`).
  - **Saved Set-User-ID (`suid`)**: Lưu lại `euid` đặc quyền trước đó (ví dụ từ binary gắn bit `setuid` như `/usr/bin/passwd`), cho phép tiến trình tạm hạ đặc quyền (`seteuid(ruid)`) khi làm việc thường và khôi phục lại khi thực sự cần.
- **File Permissions (DAC — Discretionary Access Control)**:
  Mô hình chủ sở hữu truyền thống `rwx` cho `User / Group / Other` cùng 3 bit đặc biệt: **SUID** (`4xxx`, chạy với `euid` của chủ file), **SGID** (`2xxx`), **Sticky Bit** (`1xxx` trên `/tmp`, chỉ chủ file mới được xóa).
- **Linux Capabilities (Nguyên lý Least Privilege)**:
  Thay vì mô hình nhị phân "toàn quyền `root` hoặc không có gì", Linux chia nhỏ đặc quyền `root` thành ~40 **Capabilities** độc lập để cấp đúng quyền tối thiểu cho từng tiến trình non-root:
  - `CAP_NET_BIND_SERVICE`: Cho phép bind cổng < 1024 (như port 80/443) mà không cần chạy `root`.
  - `CAP_NET_ADMIN`: Cấu hình interface mạng, bảng định tuyến, firewall (`ip`, `nft`, VPN daemon).
  - `CAP_SYS_ADMIN`: Rất rộng (mount FS, thao tác namespace, điều khiển kernel) — **thực chất gần tương đương `root`**, cực kỳ hạn chế cấp!
  - Các tập bit capability của tiến trình gồm: *Permitted*, *Effective*, *Inheritable*, *Bounding*, *Ambient* (xem qua `grep Cap /proc/<PID>/status` và giải mã bằng `capsh --decode=<hex>`).
- **Privilege Separation (Tách biệt đặc quyền)**:
  Thiết kế kiến trúc phần mềm tách một dịch vụ lớn thành **2 (hoặc nhiều) tiến trình**: một tiến trình nhỏ, mã nguồn đơn giản giữ đặc quyền tối thiểu (đọc private key, bind port) và một tiến trình worker không đặc quyền xử lý dữ liệu không tin cậy từ mạng (như **OpenSSH `sshd`**, **Nginx master/worker**, **Chromium**).

### Ví dụ minh họa
```bash
# Cấp riêng quyền bind port < 1024 cho web server thay vì chạy bằng root
sudo setcap 'cap_net_bind_service=+ep' /usr/local/bin/my_httpd
getcap /usr/local/bin/my_httpd

# Hoặc cấu hình sạch trực tiếp trong systemd service (chuẩn sản phẩm Embedded Linux)
# [Service]
# User=my_netd
# AmbientCapabilities=CAP_NET_ADMIN CAP_NET_BIND_SERVICE
# CapabilityBoundingSet=CAP_NET_ADMIN CAP_NET_BIND_SERVICE
# NoNewPrivileges=yes
```

### Ngữ cảnh dùng trong thực tế
Trên gateway IoT/router, tuyệt đối không chạy MQTT broker, HTTP server hay Web UI dưới quyền `root`. Tạo user riêng (ví dụ `mqttd`), cấp mỗi `CAP_NET_BIND_SERVICE` nếu cần mở port 443/8883, và đặt `NoNewPrivileges=yes` để ngay cả khi bị khai thác RCE, kẻ tấn công cũng không nâng được quyền qua binary SUID.

### Lưu ý & Bẫy thường gặp
- **Tránh lạm dụng `CAP_SYS_ADMIN` hay `CAP_DAC_OVERRIDE`**: Cấp chúng cho tiến trình đồng nghĩa với việc trao chìa khóa leo thang lên `root` toàn hệ thống.
- Gắn `setcap` trên file binary không được bảo toàn khi copy bằng `cp` thường hoặc qua filesystem không hỗ trợ extended attributes (`xattr` — ví dụ FAT32 hoặc SquashFS build thiếu xattr).

---

</details>

## 2. Cơ chế Phòng thủ Bộ nhớ (ASLR, NX Bit, Stack Canary, RELRO, PIE)

### Định nghĩa & Cơ chế
C/C++ rất dễ phát sinh lỗi hỏng bộ nhớ (stack/heap buffer overflow). Linux phối hợp giữa **Compiler**, **Dynamic Loader** và **Phần cứng MMU** để biến lỗi memory corruption thành crash an toàn thay vì bị chiếm quyền thực thi mã độc (RCE):

| Cơ chế | Tầng thực thi | Bản chất bảo vệ |
|---|---|---|
| **ASLR** (Address Space Layout Randomization) | Kernel (`/proc/sys/kernel/randomize_va_space = 2`) | Ngẫu nhiên hóa địa chỉ nền của Stack, Heap, `mmap`/thư viện `.so` và binary (khi bật **PIE**) mỗi lần chạy → kẻ tấn công không đoán được địa chỉ hàm/gadget để nhảy tới. |
| **PIE** (Position-Independent Executable) | Compiler/Linker (`-fPIE -pie`) | Cho phép bản thân phân đoạn `.text`/`.data` của binary chính cũng được ASLR đặt ở địa chỉ ngẫu nhiên (không cố định ở `0x400000`). |
| **NX Bit** (No-Execute / **W^X**) | Phần cứng MMU (bit NX/XN trên Page Table) | Thực thi nguyên tắc **Write XOR Execute**: vùng ghi được (Stack, Heap) **không thể thực thi**; vùng thực thi (`.text`) **không thể ghi**. Chặn hoàn toàn việc chèn shellcode lên stack rồi nhảy vào chạy. |
| **Stack Canary** | Compiler (`-fstack-protector-strong`) | Chèn một giá trị bí mật ngẫu nhiên (lấy từ `AT_RANDOM`) nằm giữa biến cục bộ và **Return Address** trên stack. Trước lệnh `ret`, hàm kiểm tra canary; nếu bị buffer overflow ghi đè → gọi `__stack_chk_fail()` lập tức abort tiến trình. |
| **RELRO** (Relocation Read-Only) | Linker (`-Wl,-z,relro,-z,now`) | **Full RELRO** giải quyết toàn bộ hàm động ngay lúc nạp rồi khóa bảng **GOT** (Global Offset Table) thành `read-only` → chặn tấn công ghi đè con trỏ hàm trong GOT. |

```
Stack Layout (địa chỉ cao -> thấp):
[ Return Address ]  <-- Mục tiêu của Buffer Overflow
[ Saved RBP / FP ]
[ Stack Canary   ]  <-- Bị ghi đè trước khi chạm Return Address -> __stack_chk_fail()!
[ char buf[64]   ]  <-- Vùng ghi dữ liệu (NX bit = 1: không thể thực thi mã)
```

### Ví dụ minh họa (Biên dịch Hardened Binary & Kiểm tra)
```bash
# Cờ hardening tiêu chuẩn cho sản phẩm Embedded C/C++
gcc -O2 -fstack-protector-strong -D_FORTIFY_SOURCE=2 \
    -fPIE -pie -Wl,-z,relro,-z,now -Wl,-z,noexecstack \
    -o secure_app main.c

# Kiểm tra các lớp bảo vệ thực tế trong file ELF (dùng readelf hoặc checksec)
readelf -l secure_app | grep -E 'GNU_STACK|GNU_RELRO'  # GNU_STACK chỉ có RW (không có E = bật NX)
readelf -h secure_app | grep Type                      # DYN = đã bật PIE
readelf -s secure_app | grep __stack_chk_fail          # có symbol = đã bật Canary
```

### Ngữ cảnh dùng trong thực tế
Các bản build Yocto/Buildroot thương mại (yêu cầu chứng chỉ bảo mật IEC 62443, ISO 21434 ô tô) bật mặc định `security_flags.inc` (Full RELRO + PIE + Stack Protector Strong + Fortify Source) cho toàn bộ gói phần mềm mạng và hệ thống.

### Lưu ý & Bẫy thường gặp
- **Bẫy Stack thực thi ngầm (`GNU_STACK RWE`)**: Chỉ cần **một file `.o` assembly cũ** thiếu dòng `.section .note.GNU-stack,"",@progbits` được link vào, linker có thể biến toàn bộ stack của binary thành **executable**, vô hiệu hóa hoàn toàn NX bit! Luôn kiểm tra bằng `readelf -l` hoặc thêm `-Wl,-z,noexecstack`.
- `-fstack-protector` (bản cũ) chỉ bảo vệ hàm có mảng `char[] ≥ 8 byte`; luôn dùng **`-fstack-protector-strong`** để bao phủ cả struct, mảng kiểu khác và biến lấy địa chỉ.

---

## 3. Mandatory Access Control (SELinux, AppArmor) & Seccomp

### Định nghĩa & Cơ chế
Mô hình DAC truyền thống (UID/Permissions) có điểm yếu chí mạng: nếu tiến trình bị chiếm quyền, nó truy cập được *mọi* file mà user đó sở hữu. Các cơ chế **LSM (Linux Security Modules)** và **Seccomp** bổ sung lớp chính sách bắt buộc do kernel cưỡng chế:

- **SELinux (Security-Enhanced Linux — Label-based MAC)**:
  Mọi đối tượng (tiến trình, file, socket, port) đều gắn một **Security Context (Label)** dạng `user:role:type:level` (ví dụ `system_u:system_r:httpd_t:s0` và file `httpd_sys_content_t`). Chính sách **Type Enforcement** quy định rõ `httpd_t` chỉ được phép đọc `httpd_sys_content_t` — ngay cả khi tiến trình chạy dưới `root`, nó vẫn bị chặn nếu chạm sang file có nhãn khác!
  - Chế độ hoạt động: **`enforcing`** (chặn và ghi log AVC denial), **`permissive`** (chỉ ghi log, không chặn — dùng khi phát triển policy), `disabled`.
- **AppArmor (Path-based MAC)**:
  Thay vì gán nhãn phức tạp vào inode/xattr, AppArmor kiểm soát truy cập trực tiếp dựa trên **đường dẫn file (file path)** và capabilities thông qua các file profile dễ đọc (`/etc/apparmor.d/`). Dễ viết và bảo trì hơn SELinux rất nhiều, phổ biến trên Ubuntu và nhiều hệ thống Embedded Linux.
- **Seccomp (`seccomp-bpf`)**:
  Bộ lọc **System Call** gắn thẳng vào tiến trình bằng chương trình **cBPF** (thông qua `prctl(PR_SET_SECCOMP)` hoặc thư viện `libseccomp`). Giúp thu hẹp mạnh **bề mặt tấn công vào Kernel (Kernel Attack Surface)**: ví dụ một tiến trình parse JSON/video chỉ cần `read`, `write`, `brk`, `exit_group` — mọi syscall lạ khác (`execve`, `socket`, `ptrace`, `io_uring`) sẽ lập tức bị chặn (`EPERM` hoặc giết tiến trình `SIGSYS`).

### Ví dụ minh họa
```c
/* Seccomp-BPF bằng libseccomp: chỉ cho phép các syscall tối thiểu */
#include <seccomp.h>
void apply_sandbox(void) {
    scmp_filter_ctx ctx = seccomp_init(SCMP_ACT_KILL_PROCESS); // mặc định giết nếu gọi syscall lạ
    seccomp_rule_add(ctx, SCMP_ACT_ALLOW, SCMP_SYS(read), 0);
    seccomp_rule_add(ctx, SCMP_ACT_ALLOW, SCMP_SYS(write), 0);
    seccomp_rule_add(ctx, SCMP_ACT_ALLOW, SCMP_SYS(exit_group), 0);
    seccomp_load(ctx);
    seccomp_release(ctx);
}
```
```bash
# Kiểm tra trạng thái SELinux & AppArmor
getenforce && ls -Z /etc/shadow          # SELinux: chế độ + security context
sudo aa-status                           # AppArmor: danh sách profile enforce/complain
# Trên systemd, áp dụng Seccomp cực nhanh không cần sửa code:
# SystemCallFilter=@system-service ~@privileged ~@resources
```

### Ngữ cảnh dùng trong thực tế
- **Android** bắt buộc dùng **SELinux Enforcing** cho mọi ứng dụng và HAL daemon.
- **Systemd services**, trình duyệt (Chrome/Firefox), container runtime (Docker/containerd) dùng **Seccomp-BPF** chặn hơn 40+ syscall nguy hiểm (`kexec_load`, `init_module`, `bpf`, `mount`) để ngăn lỗ hổng 0-day trong kernel bị khai thác từ User Space.

### Lưu ý & Bẫy thường gặp
- **Đừng tắt SELinux/AppArmor ngay khi thấy lỗi `Permission Denied`**: Chuyển sang `permissive`/`complain` mode, đọc log audit (`ausearch -m avc` / `dmesg`) để bổ sung đúng rule tối thiểu thay vì `setenforce 0` vĩnh viễn.
- **Bẫy nâng cấp `glibc` với Seccomp**: Khi cập nhật toolchain/glibc mới, một hàm quen thuộc như `open()` có thể chuyển sang gọi `openat2()`, hay `fork()` chuyển sang `clone3()` — whitelist Seccomp quá cứng sẽ đột ngột giết ứng dụng bằng `SIGSYS`! Phải test hồi quy kỹ mỗi khi nâng cấp BSP.

---

## 4. Namespaces, Cgroups, `chroot`, Container & Docker

### Định nghĩa & Cơ chế
Trong Linux **không có khái niệm "Container" ở tầng Kernel**. Container thực chất chỉ là các tiến trình Linux thông thường được bọc lại bởi sự kết hợp của **Namespaces + Cgroups + Layered FS + Security Policies**:

- **Namespaces (Cô lập tầm nhìn — "Tiến trình nhìn thấy gì")**:
  Kernel ảo hóa các tài nguyên toàn cục thành từng không gian riêng cho nhóm tiến trình (tạo qua `clone()` / `unshare()` / `setns()`):
  - **`pid`**: Cây PID riêng (tiến trình đầu tiên trong container có `PID = 1`).
  - **`net`**: Ngăn xếp mạng riêng (interface `eth0`/`lo`, IP, routing table, firewall/iptables, port độc lập).
  - **`mnt`**: Cây mount filesystem riêng (`/` độc lập).
  - **`uts`**: Hostname và domain name riêng.
  - **`ipc`**: System V IPC và POSIX message queue riêng.
  - **`user`**: Ánh xạ UID/GID độc lập (`root` UID 0 bên trong container tương ứng với một user không đặc quyền UID 100000 bên ngoài host!).
  - **`cgroup`**: Ẩn cấu trúc cây cgroup thật của host.
- **Cgroups (Control Groups — Giới hạn tài nguyên — "Tiến trình được dùng bao nhiêu")**:
  Sử dụng **cgroups v2** (cây phân cấp thống nhất tại `/sys/fs/cgroup/`), ngăn chặn một tiến trình/container làm cạn kiệt tài nguyên toàn hệ thống (noisy neighbor / DoS):
  - **CPU** (`cpu.max`): Giới hạn hạn mức CPU (ví dụ `50000 100000` = tối đa 50% của 1 core).
  - **RAM** (`memory.max`, `memory.high`): Giới hạn RAM tối đa (vượt ngưỡng sẽ kích OOM Killer chỉ trong cgroup đó, không kéo chết dịch vụ khác).
  - **I/O** (`io.max`): Giới hạn IOPS/băng thông đọc-ghi theo thiết bị block.
  - **PIDs** (`pids.max`): Chống tấn công **fork bomb** làm hết bảng tiến trình kernel.
- **`chroot` (và vì sao `chroot` KHÔNG PHẢI security sandbox)**:
  `chroot` chỉ thay đổi thư mục gốc (`/`) của tiến trình. Nó **không cô lập** PID, mạng, thiết bị `/dev`, IPC, hay capabilities. Một tiến trình có quyền `root` bên trong `chroot` có thể thoát ra ngoài (chroot escape) trong vài dòng C đơn giản (tạo thư mục con → `chroot()` vào đó mà không `chdir()` → `chdir("../../..")` ra ngoài root thật của host, hoặc `mknod` tạo node đĩa gốc rồi mount!).
- **Container & Docker (Bản chất kiến trúc)**:
```
+-------------------------------------------------------------------+
|                        Container (Docker / Podman)                |
|  [ Isolation ]  Namespaces (pid, net, mnt, uts, ipc, user, cgroup)|
|  [ Quotas    ]  Cgroups v2 (cpu.max, memory.max, io.max, pids.max)|
|  [ RootFS    ]  OverlayFS (lowerdir read-only image + upperdir rw)|
|  [ Hardening ]  Dropped Capabilities + Seccomp-BPF + AppArmor/SE  |
+-------------------------------------------------------------------+
|                    Shared Linux Kernel (Host OS)                  |
+-------------------------------------------------------------------+
```

### Ví dụ minh họa (Tự tạo mini-container không cần Docker bằng lệnh Linux thuần)
```bash
# 1. Tạo môi trường cô lập pid + net + uts + mnt + user (không cần quyền root!)
unshare --user --map-root-user --pid --fork --uts --net --mount /bin/sh
# Bên trong shell mới: PID là 1, chỉ có loopback 'lo', hostname riêng

# 2. Tạo Cgroup v2 giới hạn 50% CPU, 128 MB RAM và tối đa 64 tiến trình
sudo mkdir /sys/fs/cgroup/my_app
echo "50000 100000"   | sudo tee /sys/fs/cgroup/my_app/cpu.max
echo "134217728"      | sudo tee /sys/fs/cgroup/my_app/memory.max
echo "64"             | sudo tee /sys/fs/cgroup/my_app/pids.max
echo <PID_APP>        | sudo tee /sys/fs/cgroup/my_app/cgroup.procs
```

### Ngữ cảnh dùng trong thực tế
- **Embedded Linux hiện đại** (Edge Gateway, Automotive, Industrial PC): Chạy các ứng dụng bên thứ ba trong Docker/Podman hoặc trực tiếp bằng `systemd` (bản thân systemd hỗ trợ sẵn cgroups v2, namespaces `PrivateNetwork=`, `ProtectSystem=strict`, `DynamicUser=yes` mà không tốn tài nguyên chạy Docker daemon).
- **Network Lab**: Dùng `ip netns add` (Network Namespace) + `veth` pair để mô phỏng hàng chục router/client ngay trên 1 máy Linux duy nhất.

### Lưu ý & Bẫy thường gặp
- **Container KHÔNG phải Virtual Machine (VM)**: Mọi container đều dùng chung **một Linux Kernel duy nhất**. Một lỗ hổng leo thang đặc quyền trong Kernel hoặc cấu hình `--privileged` (mở toàn bộ capabilities và thiết bị `/dev`) sẽ làm sụp đổ hoàn toàn ranh giới cách ly container-host.
- **Tránh chạy tiến trình trong Docker bằng `root` mặc định**: Luôn chỉ định `USER` không đặc quyền trong `Dockerfile`, mount rootfs `--read-only`, và bật `--cap-drop=ALL` rồi chỉ `--cap-add` đúng thứ cần thiết.
- Trên hệ thống Embedded hạn chế RAM/Flash, `dockerd` + containerd có thể tốn 50–100 MB RAM; cân nhắc dùng **Podman** (daemonless) hoặc tận dụng trực tiếp **systemd sandboxing** nhẹ hơn nhiều.

---

## Kinh nghiệm nâng cao & Đào sâu
- **Hardening dịch vụ Embedded Linux chỉ bằng `systemd` (Zero-code Sandboxing)**: Chạy `systemd-analyze security <service>` để chấm điểm rủi ro (0.0–10.0) từng daemon. Chỉ cần thêm các directive như `DynamicUser=yes`, `ProtectSystem=strict`, `PrivateTmp=yes`, `ProtectKernelTunables=yes`, `RestrictAddressFamilies=AF_INET AF_UNIX`, `MemoryDenyWriteExecute=yes` (cưỡng chế W^X ở runtime qua Seccomp) và `SystemCallFilter=` là đã cô lập dịch vụ ngang ngửa một container nhẹ.
- **Cân bằng giữa Hardening và Real-time/Debug**:
  - `ASLR` và `Stack Canary` có overhead gần như bằng 0 → luôn bật ở production.
  - `MemoryDenyWriteExecute=yes` sẽ làm vỡ các runtime dùng JIT (LuaJIT, V8/Node.js, Python ctypes) vì JIT cần cấp trang nhớ vừa ghi vừa thực thi.
  - Cẩn trọng với **User Namespace** trên kernel cũ: nhiều lỗ hổng kernel leo thang quyền khai thác tính năng cho phép user thường tạo `user_ns` để chạm vào code mạng/netfilter vốn trước đây chỉ `root` mới gọi được; nhiều bản Linux nhúng đóng tắt `kernel.unprivileged_userns_clone=0` nếu không dùng rootless container.
- **Kiểm toán tấn công (Attack Surface Minimization)**: Lớp bảo mật mạnh nhất trên Embedded Linux là **thứ không tồn tại thì không thể bị khai thác** — gỡ bỏ `gcc`, `gdb`, `nc`, `curl`, shell không cần thiết trên RootFS production, khóa cổng UART/JTAG, và định kỳ quét CVE cho mọi thư viện động.

---

## Tự kiểm tra nhanh
1. Giải thích sự khác biệt giữa **Real UID**, **Effective UID** và **Saved Set-User-ID**. Vì sao cấp `CAP_NET_BIND_SERVICE` cho tiến trình non-root an toàn hơn rất nhiều so với chạy tiến trình đó bằng `root` hoặc cấp `CAP_SYS_ADMIN`?
2. Kẻ tấn công tìm được lỗ hổng **Stack Buffer Overflow** trong một daemon C của bạn. Trình bày cụ thể cách **Stack Canary**, **NX Bit**, **ASLR/PIE** và **Full RELRO** lần lượt ngăn chặn từng kỹ thuật khai thác.
3. So sánh **SELinux**, **AppArmor** và **Seccomp-BPF**. Trong một hệ thống thực tế, vì sao người ta thường dùng kết hợp Seccomp với SELinux/AppArmor thay vì chỉ chọn một?
4. Vì sao `chroot` **không được coi là một security sandbox**, và điều gì khiến một **Container (Docker)** cô lập tốt hơn `chroot` nhưng vẫn yếu hơn về mặt cách ly so với một **Virtual Machine**?
5. Bạn đang chạy 3 ứng dụng quan trọng trên một board Embedded Linux 512 MB RAM (không dùng Docker). Làm thế nào dùng **Cgroups v2** để đảm bảo một ứng dụng bị memory leak hoặc fork bomb không thể kéo sập 2 ứng dụng còn lại?

---

[Trang chính](../../README.md) · [Quản trị hệ thống và SRE](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 08.03](../03-xac-thuc-va-mac/README.md) · [08.05 →](../05-hardening-va-ban-va/README.md)
