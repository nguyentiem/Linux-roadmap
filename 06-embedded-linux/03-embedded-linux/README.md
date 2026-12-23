# 06.03 · Embedded Linux

[Trang chính](../../README.md) · [Embedded Linux và BSP](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 06.02](../02-linux-device-driver/README.md) · [06.04 →](../04-track-b-embedded-linux-bsp/README.md)

> Mã đối chiếu **B14**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Boot, init và rootfs (bài [14](../../02-linux-fundamentals/11-boot-va-shutdown/README.md), [15](../../02-linux-fundamentals/12-systemd-va-cuu-ho/README.md), [38](../01-build-kernel/README.md)). **Trọng tâm thực hành** · Tích hợp ảnh cho bo mạch.

## Đã có /init sao vẫn báo thiếu tệp?

Nếu /init là script bắt đầu bằng #!/bin/sh, nhân còn phải mở trình thông dịch. Trong thư mục giải nén initramfs, kiểm tra cả /bin/sh và đích liên kết BusyBox. Thiếu đích khiến script tồn tại nhưng không chạy được.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Làm chủ toàn bộ vòng đời một hệ thống Embedded Linux từ lúc cấp nguồn (Boot ROM → SPL → U-Boot → Kernel → RootFS/Init), cách xây dựng ảnh hệ điều hành bằng Buildroot/Yocto, quản lý bộ nhớ Flash, cho tới thiết kế sản phẩm bền bỉ thực tế (OTA A/B, Secure Boot, Watchdog). Nếu MCU boot trực tiếp từ Flash nội vào `main()` trong vài mili-giây, thì SoC Embedded Linux phải trải qua chuỗi nạp nhiều tầng để khởi tạo DDR, nạp Kernel, giải nén RootFS và khởi chạy Userspace.

---

## Sơ đồ trực quan: Chuỗi Boot Embedded Linux (Boot ROM → PID 1) & Kiến trúc OTA A/B + Secure Boot

![Chuỗi Boot Embedded Linux (Boot ROM → PID 1) & Kiến trúc OTA A/B + Secure Boot](diagrams/14-embedded-boot-sequence-ota.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/14-embedded-boot-sequence-ota.drawio.svg`](diagrams/14-embedded-boot-sequence-ota.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Hàng trên (6 chặng khởi động + Chain of Trust)**: **Boot ROM** đọc boot-strap nạp **SPL** vào SRAM nội để khởi tạo **DDR** → nạp **U-Boot** vào RAM → nạp **Kernel + DTB (FIT ký số)** → chạy **Initramfs** kiểm tra toàn vẹn → `switch_root` sang **RootFS / PID 1** (`BusyBox`/`systemd`).
- **Góc dưới trái (OTA A/B + Watchdog Rollback)**: Bản cập nhật ghi vào Slot dự phòng (B) trong khi Slot A đang chạy; khi thử boot Slot B nếu treo/lỗi, **Hardware Watchdog** tự reset và U-Boot phát hiện `bootcount` vượt ngưỡng sẽ quay về Slot A an toàn.
- **Góc dưới phải (Raw NAND vs eMMC)**: Raw NAND *bắt buộc* đi qua tầng **MTD → UBI → UBIFS** để xử lý bad block & wear leveling; eMMC có sẵn FTL nên dùng trực tiếp **SquashFS (RO) + ext4 (`/data`)**.

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. Boot Sequence, Bootloader, Kernel Image & Device Tree

### Định nghĩa & Cơ chế
Chuỗi khởi động chuẩn trên SoC ARM/RISC-V gồm 4 giai đoạn nối tiếp (mỗi giai đoạn chỉ làm nhiệm vụ tối thiểu để nạp giai đoạn kế tiếp):
```
[Power On] -> Boot ROM (On-chip ROM, immutable)
                 | Đọc boot pins/eFuse, nạp SPL vào SRAM nội (vài chục KB)
                 v
              SPL / TPL (Secondary/Tertiary Program Loader)
                 | Khởi tạo clock, PMIC, DDR Controller -> có hàng trăm MB RAM
                 v
              U-Boot (Main Bootloader trong DDR)
                 | Khởi tạo eMMC/Flash/Ethernet, đọc env, nạp Kernel + DTB vào DDR
                 v
              Linux Kernel -> Mount RootFS -> PID 1 (Init)
```
- **Boot ROM**: Mã nạp cứng trong silicon SoC. Đọc chân bootstrap hoặc eFuse để chọn nguồn boot (eMMC, SD, SPI NOR, NAND, USB DFU), xác thực chữ ký bước đầu (nếu bật Secure Boot) và nạp SPL vào **Internal SRAM** (vì lúc này DRAM ngoài chưa dùng được).
- **SPL (Secondary Program Loader) / TPL**: Phiên bản thu gọn cực nhỏ của U-Boot (hoặc TF-A BL2 trên ARM64). Do SRAM quá nhỏ (~32–256 KB) không chứa nổi U-Boot đầy đủ, SPL chỉ cấu hình Clock + DDR timing rồi nạp U-Boot chính vào DDR. Nếu SRAM quá nhỏ hơn nữa, thêm tầng **TPL** trước SPL.
- **Bootloader (U-Boot)**: Hỗ trợ shell tương tác qua UART, nạp ảnh từ Flash/eMMC/TFTP/NFS, thiết lập `bootargs` (kernel command line), cập nhật phân vùng và nhảy vào Kernel.
- **Kernel Image**:
  - `Image`: Ảnh kernel thô không nén (phổ biến trên ARM64; có thể nén thành `Image.gz`).
  - `zImage`: Ảnh tự giải nén (phổ biến trên ARM32).
  - `uImage`: Định dạng cũ có header 64-byte của U-Boot (`mkimage`).
  - **FIT (Flattened Image Tree, `.itb`)**: Định dạng hiện đại dùng cú pháp giống Device Tree để đóng gói chung **Kernel + nhiều DTB + Initramfs + chữ ký RSA/ECDSA** trong một file duy nhất.
- **Device Tree (DTB)**: U-Boot nạp file `.dtb` vào RAM, có thể chỉnh sửa động (thêm `bootargs`, địa chỉ MAC, dung lượng RAM vào node `/chosen` và `/memory`), rồi truyền **địa chỉ vật lý của DTB qua thanh ghi CPU** cho Kernel (ARM32: `r2`, ARM64: `x0`, RISC-V: `a1`).

### Ví dụ minh họa (Lệnh boot trên U-Boot console)
```bash
# Đặt kernel command line (serial console + rootfs trên phân vùng 2 của eMMC)
setenv bootargs "console=ttymxc0,115200 root=/dev/mmcblk0p2 rootwait rw"
# Nạp FIT image từ phân vùng 1 vào DDR rồi boot (tự chọn kernel + DTB trong FIT)
ext4load mmc 0:1 0x48000000 /boot/fitImage
bootm 0x48000000
# Hoặc boot riêng Image + DTB trên ARM64:
# booti <kernel_addr> <initrd_addr|'-'> <fdt_addr>
```

### Ngữ cảnh dùng trong thực tế
Trong quá trình bring-up board, kỹ sư BSP dùng U-Boot nạp Kernel/DTB qua mạng (**TFTP**) và mount RootFS qua **NFS** để lặp chu kỳ sửa–build–test trong vài giây thay vì flash lại eMMC liên tục.

### Lưu ý & Bẫy thường gặp
- **Trùng vùng nhớ nạp (Memory Overlap)**: Đặt `kernel_addr_r` quá sát `fdt_addr_r` khiến Kernel khi tự giải nén ghi đè lên DTB → kernel treo câm lặng ngay sau `Starting kernel ...`.
- Thiếu `earlycon` trong `bootargs` làm không thấy log trước khi driver UART đầy đủ khởi tạo, rất khó chẩn đoán lỗi kernel crash sớm.

---

</details>

## 2. Root Filesystem (RootFS), Initramfs & Init Process (PID 1)

### Định nghĩa & Cơ chế
- **Root Filesystem (RootFS)**: Hệ thống file gốc (`/`) chứa thư mục chuẩn FHS (`/bin`, `/sbin`, `/lib`, `/etc`, `/dev`, `/proc`, `/sys`, ứng dụng và thư viện C). Kernel không có RootFS hợp lệ sẽ `Kernel panic - not syncing: VFS: Unable to mount root fs`.
- **Initramfs**: Một kho lưu trữ **cpio** (thường nén gzip/zstd) được nạp thẳng vào RAM (`tmpfs`/`rootfs`) ngay khi kernel khởi động. Dùng làm môi trường trung gian để nạp driver lưu trữ/mã hóa (LUKS/dm-verity), sửa lỗi đĩa, hoặc chọn phân vùng OTA trước khi chuyển sang RootFS thật bằng **`switch_root`** (cho initramfs) hoặc **`pivot_root`** (cho initrd block-based cũ).
- **Init Process (PID 1)**: Tiến trình User Space đầu tiên do kernel khởi chạy (mặc định tìm `/sbin/init`, có thể đổi bằng `init=/bin/sh`). Nếu PID 1 thoát, kernel lập tức **Panic**. PID 1 chịu trách nhiệm mount pseudo-FS (`/proc`, `/sys`, `/dev`), khởi chạy dịch vụ và dọn tiến trình orphan/zombie.
- **BusyBox**: "Con dao Thụy Sĩ" gộp hơn 300 tiện ích UNIX (`sh`, `ls`, `mount`, `ip`, `init`, `mdev`...) vào **một binary duy nhất** (~500 KB–1 MB) phân biệt lệnh qua `argv[0]` (symlink). Kết hợp tốt với SysVinit nhẹ cho hệ thống Flash/RAM hạn chế (boot < 2 giây).
- **`systemd`**: Hệ thống init & service manager hiện đại: khởi chạy song song dịch vụ theo dependency (`.service`), quản lý socket activation, cgroups, watchdog, logging (`journald`), mạng (`systemd-networkd`). Nặng hơn BusyBox init nhưng chuẩn hóa mạnh mẽ việc quản lý sản phẩm phức tạp.

### Ví dụ minh họa (Script `/init` tối giản trong Initramfs)
```sh
#!/bin/sh
mount -t proc none /proc
mount -t sysfs none /sys
mount -t devtmpfs none /dev
# Kiểm tra chữ ký / mở khóa phân vùng mã hóa hoặc mount root thật
mount -o ro /dev/mmcblk0p2 /mnt/root
# Giải phóng initramfs khỏi RAM và chuyển quyền PID 1 sang /sbin/init của RootFS thật
exec switch_root /mnt/root /sbin/init
```

### Ngữ cảnh dùng trong thực tế
Camera IP, router Wi-Fi (Flash 16–32 MB) dùng **BusyBox + SquashFS** cho tối giản và boot cực nhanh. Gateway công nghiệp, IVI ô tô, robot dùng **systemd** để quản lý hàng chục microservice, restart policy tự động và giới hạn tài nguyên bằng cgroups.

### Lưu ý & Bẫy thường gặp
- `switch_root` sẽ xóa toàn bộ file trên initramfs để thu hồi RAM; phải dùng `exec switch_root` để tiến trình init mới giữ đúng **PID 1**.
- Quên thiết lập quyền thực thi (`chmod +x`) cho `/sbin/init` hoặc thiếu dynamic linker (`/lib/ld-linux-*.so`) làm kernel báo lỗi gây hiểu nhầm: `No working init found` (dù file `/sbin/init` tồn tại!).

---

## 3. Hệ thống Build (Buildroot, Yocto), BSP, Toolchain & Kernel Config

### Định nghĩa & Cơ chế
- **BSP (Board Support Package)**: Tập hợp các thành phần đặc thù phần cứng để Linux chạy được trên một board cụ thể: patch/config cho Bootloader (SPL, U-Boot), Kernel, Device Tree (`.dts`), firmware ngoại vi (Wi-Fi/GPU/DSP) và công cụ tạo ảnh flash.
- **Cross Toolchain**: Bộ biên dịch chạy trên máy host (x86_64) tạo mã máy cho target (ARM/RISC-V), gồm compiler (`gcc`), `binutils`, kernel headers và **C Library**:
  - **`glibc`**: Đầy đủ nhất, tương thích cao với phần mềm mã nguồn mở, tối ưu hiệu năng cao, nhưng kích thước lớn (~2–4 MB).
  - **`musl`**: Gọn nhẹ (~600 KB), tuân thủ chuẩn POSIX chặt chẽ, liên kết tĩnh (static linking) rất tốt, tối ưu cho container/nhúng nhỏ.
  - **`uClibc-ng`**: Siêu nhỏ cho hệ thống không có MMU (`uClinux`) hoặc Flash cực hạn chế; hiện dần nhường chỗ cho `musl`.
- **Kernel Configuration (Kconfig)**: Hệ thống chọn tính năng kernel theo cây phụ thuộc:
  - `make defconfig` (hoặc `<board>_defconfig`): nạp cấu hình mặc định chuẩn cho kiến trúc/board.
  - `make menuconfig`: giao diện ncurses bật/tắt tính năng (`y` = built-in vào Kernel, `m` = biên dịch thành `.ko` LKM, `n` = tắt).
  - `make savedefconfig`: xuất file `defconfig` tối giản (chỉ lưu các tùy chọn khác mặc định) để đưa vào Git.
- **Buildroot vs Yocto Project**:

| Tiêu chí | Buildroot | Yocto Project (OpenEmbedded / Poky) |
|---|---|---|
| **Kiến trúc** | Hệ thống **Makefile + Kconfig** đơn giản | Engine **BitBake** (Python) + **Layers** (`meta-*`) + **Recipes** (`.bb`, `.bbappend`) |
| **Sản phẩm đầu ra** | Ảnh RootFS nguyên khối (không có package manager mặc định) | Bản phân phối Linux tùy chỉnh đầy đủ (xuất `.ipk`/`.deb`/`.rpm`, SDK, SBOM, license manifest) |
| **Độ dốc học & tốc độ build** | Dễ học (vài giờ), build lần đầu nhanh (~15–30 phút) | Đường cong học cao, build lần đầu chậm (1–3 giờ, có `sstate-cache` dùng lại) |
| **Khi nào chọn** | Sản phẩm nhỏ/đơn giản, firmware cố định, làm prototype/bring-up nhanh | Dự án thương mại dài hạn, nhiều biến thể sản phẩm, team lớn, cần quản lý CVE/License chặt chẽ |

### Ví dụ minh họa (Cross-compile kernel & tạo defconfig sạch)
```bash
export ARCH=arm64
export CROSS_COMPILE=aarch64-linux-gnu-
make imx_v8_defconfig       # nạp cấu hình nền của SoC
make menuconfig             # bật thêm driver cần thiết
make -j$(nproc) Image dtbs modules
make savedefconfig          # lưu gọn vào file ./defconfig để commit Git
```

### Ngữ cảnh dùng trong thực tế
Chip vendor (NXP, TI, ST, Rockchip) phát hành BSP chính thức dưới dạng **Yocto Layer** (`meta-freescale`, `meta-ti`, `meta-st-stm32mp`). Công ty sản phẩm tạo thêm 1 layer riêng (`meta-myproduct`) chứa `.bbappend` đè cấu hình mà không sửa trực tiếp mã nguồn vendor.

### Lưu ý & Bẫy thường gặp
- Trong Buildroot, sửa cấu hình một package xong chạy `make` đơn thuần **không tự rebuild** package đó (phải chạy `make <pkg>-rebuild` hoặc `make clean` khi đổi tùy chọn toolchain/global).
- Trong Yocto, không copy trực tiếp file `.config` đầy đủ vào recipe; hãy dùng **config fragments** (`.cfg`) để dễ nâng cấp phiên bản kernel về sau.

---

## 4. Bộ nhớ Flash, MTD, UBI & UBIFS

### Định nghĩa & Cơ chế
Cần phân biệt rạch ròi 2 họ bộ nhớ lưu trữ trong Embedded Linux:
- **Managed Flash (eMMC, SD, UFS, NVMe)**: Có vi điều khiển **FTL (Flash Translation Layer)** tích hợp sẵn trong chip lo wear leveling và bad block → Linux nhìn thấy như **Block Device** bình thường (`/dev/mmcblk0`), dùng trực tiếp `ext4`, `SquashFS`, `F2FS`.
- **Raw Flash (SPI NOR, Raw NAND)**: Không có FTL; đặc thù vật lý là **chỉ ghi chuyển bit 1→0**, muốn ghi lại phải xóa cả **Erase Block (PEB)** (64 KB–256 KB), có giới hạn số chu kỳ xóa (~10k–100k lần), và NAND có **Bad Block** ngay từ nhà máy hoặc phát sinh khi dùng.
- **Ngăn xếp Raw Flash trong Linux**:
```
[ User Space ]  ->  UBIFS (Filesystem chịu mất điện, hỗ trợ nén LZO/ZSTD)
                       |
                    UBI (Unsorted Block Images: Wear Leveling toàn cục,
                       |  Bad Block Management, ánh xạ LEB -> PEB, Dynamic Volumes)
                       v
                    MTD (Memory Technology Device: /dev/mtd0, /dev/mtdblock0)
                       |  Flash Partitions (khai báo trong Device Tree hoặc mtdparts=)
                       v
                [ Raw NAND / SPI NOR Hardware ]
```
- **Flash Partition**: Chia chip flash thành các vùng cố định (bootloader, env, kernel, rootfs, data) qua node `partitions` trong DTS hoặc tham số `mtdparts=` trên `bootargs`.
- **MTD**: Subsystem trừu tượng hóa thao tác thô `read`, `write`, `erase` (khác hoàn toàn Block Device).
- **UBI**: Lớp quản lý volume trên MTD, ánh xạ Logical Erase Block (**LEB**) sang Physical Erase Block (**PEB**), tự động dời dữ liệu từ block ghi nhiều sang block ít ghi (**wear leveling**) và cách ly block hỏng (**bad block management**).
- **UBIFS**: Filesystem chạy trực tiếp trên UBI volume (thay thế JFFS2 cũ vốn mount rất chậm trên NAND lớn), ghi kiểu log-structured/journaling nên chịu mất nguồn đột ngột rất tốt.

### Ví dụ minh họa (Phân vùng Flash trong DTS & gắn UBIFS)
```dts
&qspi_flash {
    partitions {
        compatible = "fixed-partitions";
        #address-cells = <1>; #size-cells = <1>;
        partition@0       { label = "bootloader"; reg = <0x000000 0x100000>; read-only; };
        partition@100000  { label = "ubi_root";   reg = <0x100000 0x7f00000>; };
    };
};
```
```bash
# Attach phân vùng MTD vào UBI và mount UBIFS
ubiattach -p /dev/mtd1
mount -t ubifs ubi0:rootfs /mnt/root
```

### Ngữ cảnh dùng trong thực tế
Router, camera, thiết bị đo công nghiệp giá thành thấp dùng SPI NOR (lưu U-Boot/env) kết hợp Raw SLC NAND (lưu Kernel + UBIFS) thay cho eMMC đắt tiền hơn.

### Lưu ý & Bẫy thường gặp
- **CẤM mount `ext4` lên `/dev/mtdblockX` của Raw NAND**: `mtdblock` không làm wear leveling và không xử lý bad block → chip NAND sẽ nhanh chóng hỏng vùng superblock và mất toàn bộ dữ liệu.
- Nếu cần rootfs **chỉ đọc (read-only)** trên Raw NAND, đặt **SquashFS trên `ubiblock`** (read-only block layer nằm trên UBI) để vẫn hưởng lợi bad-block management của UBI.

---

## 5. OTA Update, A/B Partition, Secure Boot & Watchdog

### Định nghĩa & Cơ chế
- **A/B Partition (Symmetric Dual-Slot) & Rollback**:
  Chia lưu trữ thành 2 bản sao đầy đủ **Slot A** và **Slot B** (mỗi slot chứa Kernel + DTB + RootFS) cộng thêm 1 phân vùng `/data` dùng chung.
  1. Đang chạy Slot A → tải và ghi bản mới vào Slot B (nền, không gián đoạn dịch vụ).
  2. Đánh dấu U-Boot boot thử Slot B với bộ đếm `bootcount` / `upgrade_available = 1`.
  3. Nếu Slot B boot thành công và ứng dụng chính xác nhận khỏe mạnh → xóa cờ `bootcount` (commit Slot B).
  4. Nếu Slot B crash/treo (hoặc bị Watchdog reset) quá `bootlimit` (ví dụ 3 lần) → U-Boot tự động chạy `altbootcmd` **rollback về Slot A**.
- **OTA Frameworks tiêu chuẩn**:
  - **RAUC**: Nhẹ, viết bằng C, dùng bundle SquashFS có chữ ký X.509, tích hợp mượt với U-Boot/GRUB/systemd.
  - **SWUpdate**: Rất linh hoạt (hỗ trợ cả A/B lẫn single-copy recovery, cập nhật MCU phụ qua UART/CAN, hỗ trợ streaming không cần lưu file trung gian).
  - **Mender**: Có sẵn giải pháp server–client hoàn chỉnh quản lý đội thiết bị lớn (fleet management), hỗ trợ delta update.
- **Secure Boot (Chuỗi tin cậy — Chain of Trust)**:
  Đảm bảo chỉ phần mềm có chữ ký số hợp lệ mới được chạy ở mọi tầng:
  1. **Root of Trust (RoT)**: Hash của khóa công khai (SRK) được đốt vĩnh viễn vào **OTP eFuse** trong SoC.
  2. **Boot ROM xác thực SPL/U-Boot**: Cơ chế phần cứng đặc thù hãng như **NXP HAB/AHAB** (High Assurance Boot), TI HS-SE, ARM Trusted Firmware.
  3. **U-Boot xác thực Kernel + DTB**: Dùng **FIT Image signature** (kiểm tra chữ ký RSA/ECDSA gắn trong `.itb` bằng khóa công khai nhúng trong DTB của U-Boot).
  4. **Kernel bảo vệ RootFS**: Dùng **`dm-verity`** (Device Mapper tạo cây Merkle Hash kiểm tra từng block 4 KB khi đọc từ RootFS read-only; phát hiện sửa trái phép lập tức báo I/O error hoặc panic).
- **Watchdog**:
  - **Hardware Watchdog**: Bộ đếm phần cứng độc lập (trong SoC hoặc chip ngoài); nếu hết thời gian timeout mà không được "vỗ" (kick/pet), nó tự kéo chân RESET toàn mạch.
  - **`/dev/watchdog`**: Giao diện chuẩn từ Userspace (ghi bất kỳ byte nào hoặc `ioctl(WDIOC_KEEPALIVE)` để gia hạn; systemd hỗ trợ sẵn qua `RuntimeWatchdogSec=15s`).
  - **Magic Close**: Nếu đóng `/dev/watchdog` bình thường, watchdog **vẫn tiếp tục đếm** (phòng trường hợp app crash khiến kernel đóng FD). Muốn dừng watchdog có chủ đích, phải ghi đúng ký tự `'V'` trước khi `close()` (hoặc bật `CONFIG_WATCHDOG_NOWAYOUT` để cấm dừng vĩnh viễn trên máy production).
  - **Boot-time Watchdog**: Bật watchdog ngay từ **U-Boot** trước khi nhảy vào Kernel để đảm bảo nếu Kernel treo sớm trước khi PID 1 kịp mở `/dev/watchdog`, mạch vẫn tự reset và kích hoạt rollback A/B.

### Ví dụ minh họa (Bật Watchdog từ Userspace với Magic Close)
```c
int fd = open("/dev/watchdog", O_WRONLY);
int timeout = 15;
ioctl(fd, WDIOC_SETTIMEOUT, &timeout);
while (app_healthy()) {
    ioctl(fd, WDIOC_KEEPALIVE, 0); // hoặc write(fd, "\0", 1);
    sleep(5);
}
write(fd, "V", 1); // Magic close: tắt watchdog có chủ đích khi shutdown sạch
close(fd);
```

### Ngữ cảnh dùng trong thực tế
Thiết bị triển khai ngoài thực địa (trạm sạc, router công nghiệp, gateway IoT) bắt buộc có **A/B OTA + Boot-time Watchdog** để tránh "brick" máy từ xa khi cập nhật lỗi hoặc mất điện giữa chừng; **Secure Boot + dm-verity** chống thay firmware giả mạo hoặc rút thẻ nhớ sửa file cấu hình.

### Lưu ý & Bẫy thường gặp
- **Hỏng bảo mật do bỏ sót lỗ hổng U-Boot**: Đã bật HAB + FIT signature nhưng quên tắt **U-Boot CLI prompt** (`CONFIG_BOOTDELAY=-2`) hoặc không kiểm soát `bootargs` (`init=/bin/sh`) → kẻ tấn công chỉ cần cắm UART là chiếm được quyền root!
- **Watchdog kick sai cách**: Tạo một thread riêng chỉ làm mỗi việc `while(1) { kick(); sleep(5); }` sẽ vô dụng nếu logic chính bị deadlock — phải chỉ kick khi toàn bộ luồng nghiệp vụ chính xác nhận còn hoạt động (liveness check).
- **eFuse là một chiều (One-Time Programmable)**: Luôn test Secure Boot ở chế độ **open/non-closed** (chỉ log lỗi xác thực, chưa khóa chip) trước khi đốt bit `SEC_CONFIG` đóng thiết bị production.

---

## Kinh nghiệm nâng cao & Đào sâu
- **Tối ưu thời gian Boot (Boot Time Optimization)**: Dùng `grabserial` (đo mốc thời gian từng dòng UART từ lúc bật nguồn) và `initcall_debug` trên kernel command line để tìm driver chiếm nhiều thời gian `probe()`. Kỹ thuật thực chiến: tắt log serial (`quiet`), chuyển U-Boot sang **Falcon Mode** (SPL nhảy thẳng vào Kernel, bỏ qua U-Boot), dùng `SquashFS` nén `LZ4` (giải nén cực nhanh) và tắt các dịch vụ systemd không cần thiết (`systemd-analyze blame` / `critical-chain`).
- **Tách rạch ròi Read-Only RootFS và Read-Write Data**: Trong sản phẩm nhúng công nghiệp, luôn mount RootFS dạng **Read-Only** (SquashFS hoặc ext4 `ro`) để chống hỏng filesystem khi mất điện đột ngột; cấu hình động đặt ở phân vùng riêng (`/data` dùng ext4 với `data=journal` hoặc OverlayFS nếu cần ghi đè tạm).
- **Kiểm soát vòng đời Flash (eMMC Health)**: Đọc thông số tuổi thọ eMMC (`EXT_CSD` Pre-EOL & Life Time Estimation) qua lệnh `mmc extcsd read /dev/mmcblk0`. Giảm ghi thừa bằng cách đẩy log tạm vào `tmpfs` (RAM) và gom ghi theo lô (batching).
- **Quản trị lỗ hổng & Tuân thủ bản quyền**: Trong Yocto bật `INHERIT += "cve-check create-spdx"` để tự sinh báo cáo CVE và SBOM (SPDX) phục vụ kiểm định an toàn sản phẩm (EU CRA, IEC 62443).

---

## Tự kiểm tra nhanh
1. Vì sao chuỗi boot trên SoC Embedded Linux thường cần có **SPL** đứng giữa Boot ROM và U-Boot đầy đủ? U-Boot truyền địa chỉ DTB cho Kernel bằng cách nào?
2. Khi kernel khởi động báo `Kernel panic - not syncing: No working init found` dù file `/sbin/init` có tồn tại trong RootFS, những nguyên nhân phổ biến nào gây ra lỗi này?
3. So sánh kiến trúc ngăn xếp lưu trữ giữa **eMMC** và **Raw NAND**. Vì sao dùng `ext4` trên `/dev/mtdblock` của Raw NAND lại là thảm họa?
4. Trong hệ thống OTA A/B, nếu bản firmware mới trên Slot B bị **Kernel Panic** trước khi vào Userspace, điều gì sẽ kích hoạt việc tự động rollback về Slot A?
5. Giải thích chuỗi tin cậy (Chain of Trust) từ eFuse phần cứng đến file thực thi trong RootFS. `dm-verity` giải quyết mắt xích nào mà FIT signature chưa giải quyết được?

---

[Trang chính](../../README.md) · [Embedded Linux và BSP](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 06.02](../02-linux-device-driver/README.md) · [06.04 →](../04-track-b-embedded-linux-bsp/README.md)
