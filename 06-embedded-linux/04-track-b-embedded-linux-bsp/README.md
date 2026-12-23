# 06.04 · Embedded Linux BSP & Board Bring-up (Junior → Mid-level → Senior → Nâng cao)

[Trang chính](../../README.md) · [Embedded Linux và BSP](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 06.03](../03-embedded-linux/README.md) · [Chọn phần tiếp theo](../../ROADMAP.md)

> Mã đối chiếu **B18**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Boot và thiết bị (bài [14](../../02-linux-fundamentals/11-boot-va-shutdown/README.md), [23](../../04-kernel-internals/08-driver-va-io/README.md), [38](../01-build-kernel/README.md)). **Trọng tâm thực hành** · Bring-up Ethernet trên bo thật.

## Có eth0 sao chưa truyền được gói?

Driver có thể đã đăng ký giao diện trong khi PHY chưa thiết lập liên kết vật lý. Nếu giao diện đã bật mà ethtool báo Link detected là no, thử dây và cổng đã biết tốt rồi kiểm tra nguồn, reset và địa chỉ PHY trước khi xử lý DHCP.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Làm chủ chuỗi kỹ năng Embedded Linux BSP từ Junior (Embedded C truy vết thanh ghi, cross-compile & build image tái tạo được, chẩn đoán boot qua UART) → Mid-level (Device Tree & driver binding, bring-up Flash/MTD và Ethernet MAC–PHY–DSA) → Senior (kế hoạch first-boot 10 mốc trên board phần cứng mới) → Nâng cao (C++ hardware self-test, JTAG, DMA/cache coherency, Secure Boot & rollback).
> *Liên hệ MCU/FreeRTOS*: Trên MCU, bạn khởi tạo clock/pin/ngoại vi trực tiếp trong mã C (`HAL_Init`). Trên Embedded Linux, công việc tách thành 3 tầng: **Bootloader (SPL/U-Boot)** dựng nguồn/clock/DDR tối thiểu → **Device Tree (DTB)** mô tả phần cứng dạng dữ liệu → **Linux Kernel Drivers** đọc DTB và cấu hình thanh ghi qua subsystem chuẩn.

---

## Sơ đồ trực quan: Đường dẫn Bring-up Ethernet (MAC ↔ PHY ↔ RJ45) & Lộ trình 10 Mốc First-Boot Board Mới

![Đường dẫn Bring-up Ethernet (MAC ↔ PHY ↔ RJ45) & Lộ trình 10 Mốc First-Boot Board Mới](diagrams/18-bsp-ethernet-bringup-flow.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/18-bsp-ethernet-bringup-flow.drawio.svg`](diagrams/18-bsp-ethernet-bringup-flow.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên (Full-path Ethernet Bring-up)**: Lần đúng từ trong ra ngoài: **SoC MAC** (driver, pinmux, clock 125MHz, DMA ring) → **MII/RMII/RGMII + MDIO** (chú ý `rgmii-id` delay và địa chỉ PHY) → **PHY/Switch (DSA)** → **RJ45**, rồi chốt xác minh bằng `dmesg`, `ethtool -S` (kiểm tra lỗi CRC) và `iperf3 --bidir`.
- **Nửa dưới (10 mốc First-Boot board mới)**: Đi tuần tự từ phần cứng (`M1 Nguồn → M2 Clock → M3 Reset → M4 Boot Straps → M5 UART`) sang phần mềm (`M6 DDR → M7 U-Boot → M8 Kernel+DTB → M9 RootFS → M10 Peripherals`) để khoanh vùng rạch ròi lỗi mạch điện, lỗi Bootloader hay lỗi Device Tree/Driver.

---
## 1. Junior · Embedded C trong BSP & Truy vết Thanh ghi

### Định nghĩa & Cơ chế
Làm BSP không thể né tránh việc đọc/sửa code C trực tiếp trong U-Boot, Linux Kernel và driver để kiểm chứng phần cứng có thực sự nhận cấu hình đúng như datasheet hay không.

- **Truy vết từ API xuống thanh ghi**: Từ hàm driver (ví dụ `my_gpio_set()`) → ánh xạ địa chỉ vật lý sang địa chỉ ảo kernel qua `devm_ioremap_resource()` (trả về con trỏ `void __iomem *`) → thao tác thanh ghi MMIO bằng `readl()`/`writel()`.
- **Bit mask & Bit shift chuẩn kernel**: Thay vì viết hằng số khó đọc như `0x1c00`, kernel dùng `BIT(n)`, `GENMASK(hi, lo)`, `FIELD_PREP(mask, val)` và `FIELD_GET(mask, reg)` giúp đối chiếu 1-1 với bảng bit trong datasheet.
- **Tại sao KHÔNG dùng `*(volatile uint32_t *)addr` trên Linux Kernel?**
  - `volatile` chỉ ngăn compiler tối ưu hóa lần đọc/ghi, **KHÔNG** đảm bảo thứ tự thực thi của CPU out-of-order/write-buffer (**memory barrier**) và không xử lý endianness hay bus width.
  - `readl()`/`writel()` bao gồm cả memory barrier (đảm bảo ghi RAM xong trước khi kick DMA register) và kiểm tra tĩnh `__iomem` bằng công cụ `sparse`. (Chỉ dùng `readl_relaxed()`/`writel_relaxed()` ở hot-path khi bạn tự chủ động chèn barrier).

### Ví dụ minh họa (Đối chiếu Datasheet → Kernel MMIO)
Giả sử Datasheet thanh ghi `CTRL_REG` tại offset `0x04`: bit `[0]` = `ENABLE`, bit `[7:4]` = `CLK_DIV`, bit `[8]` = `IRQ_EN`.
```c
#include <linux/bitfield.h>
#include <linux/bits.h>
#include <linux/io.h>

#define REG_CTRL            0x04
#define CTRL_ENABLE         BIT(0)
#define CTRL_CLK_DIV_MASK   GENMASK(7, 4)
#define CTRL_IRQ_EN         BIT(8)

static void hw_configure(void __iomem *base, u32 div)
{
    u32 val = readl(base + REG_CTRL);
    val &= ~CTRL_CLK_DIV_MASK;                     // Xóa trường cũ
    val |= FIELD_PREP(CTRL_CLK_DIV_MASK, div);     // Dịch và mask giá trị mới
    val |= CTRL_ENABLE | CTRL_IRQ_EN;
    writel(val, base + REG_CTRL);                  // Ghi kèm memory barrier
}
```

### Ngữ cảnh dùng trong thực tế
Kiểm tra trực tiếp thanh ghi pinmux/clock/PHY trong driver khi ngoại vi im lặng, hoặc đọc nóng từ userspace trong lúc debug nhanh bằng `devmem2 0x020e0014 w` (chỉ dùng khi debug lab!).

### Lưu ý & Bẫy thường gặp
- **Bẫy quên bật Clock hoặc nhả Reset trước khi đọc MMIO**: Trên nhiều SoC ARM (i.MX, STM32MP, TI AM335x), đọc thanh ghi của ngoại vi khi chưa cấp clock sẽ gây **External Abort / Kernel Oops treo cứng**!
- **Bẫy thanh ghi Write-1-to-Clear (W1C)**: Các thanh ghi Interrupt Status thường xóa cờ bằng cách ghi `1` vào bit đó; dùng mẫu Read-Modify-Write (`val |= BIT(x)`) sẽ vô tình xóa sạch mọi cờ ngắt khác đang pending.

---

<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 2. Junior · Cross-Compilation, Kbuild & Reproducible Firmware Build

### Định nghĩa & Cơ chế
- **Cross Toolchain & Sysroot**: Bộ biên dịch chạy trên Host (x86_64) tạo mã máy cho Target (ARM/ARM64/RISC-V). **Sysroot** chứa header và thư viện chuẩn (`libc`, `libpthread`) của Target để tránh linker kéo nhầm thư viện của máy Host.
- **`ARCH` & `CROSS_COMPILE`**: Hai biến môi trường cốt lõi của hệ thống **Kbuild** (Linux/U-Boot).
- **Kconfig & `defconfig`**: Hệ thống chọn cấu hình tính năng/driver dạng cây phụ thuộc (`.config`). Khi sửa cấu hình bằng `menuconfig`, luôn xuất bản gọn bằng `make savedefconfig` để lưu vào Git thay vì commit file `.config` dài hàng nghìn dòng.
- **Reproducible Build Metadata**: Một bản build chuyên nghiệp phải **tái tạo lại được** sau 6 tháng: luôn ghi lại manifest gồm git commit SHA (U-Boot, Kernel, Buildroot/Yocto layer), toolchain version, `defconfig` diff, lệnh build chính xác và `SOURCE_DATE_EPOCH`.

### Ví dụ minh họa (Build Kernel + Modules + DTB cho ARM64)
```bash
export ARCH=arm64
export CROSS_COMPILE=aarch64-linux-gnu-
export O=../build-kernel   # Build out-of-tree giữ sạch mã nguồn

# 1. Nạp defconfig và tinh chỉnh nếu cần
make defconfig
make menuconfig
make savedefconfig         # Xuất ra ../build-kernel/defconfig tối giản

# 2. Build Kernel Image, Device Tree Blobs (DTB) và Kernel Modules
make -j$(nproc) Image dtbs modules

# 3. Cài modules vào thư mục staging của RootFS (KHÔNG cài vào / của host!)
make INSTALL_MOD_PATH=../rootfs-staging modules_install

# 4. Lưu metadata tái tạo build
{
  echo "KERNEL_COMMIT=$(git rev-parse HEAD)"
  echo "TOOLCHAIN=$(${CROSS_COMPILE}gcc --version | head -n1)"
  echo "BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > ../build-kernel/build-manifest.txt
```

### Ngữ cảnh dùng trong thực tế
Tích hợp CI/CD build firmware tự động bằng Buildroot/Yocto, hoặc build nhanh kernel/DTB rời rồi nạp qua TFTP/NFS trong giai đoạn phát triển driver (tiết kiệm 90% thời gian so với flash thẻ nhớ).

### Lưu ý & Bẫy thường gặp
- **Bẫy Kernel Version Magic mismatch (`vermagic`)**: Build module `.ko` từ kernel tree khác commit/config với kernel đang chạy trên board → `insmod` báo `Invalid module format`.
- **Quên truyền `ARCH=` khi chạy `make menuconfig`**: Tạo `.config` của x86_64 làm hỏng toàn bộ cấu hình ARM.

---

## 3. Junior · Linux Boot Troubleshooting qua Log UART

### Định nghĩa & Cơ chế
UART serial console (`115200 8N1`) là "ống nghe" quan trọng nhất của kỹ sư BSP. Mọi quá trình boot Linux đi qua 4 mốc tuần tự:

```text
[1. Bootloader]            [2. Kernel Init]           [3. Mount RootFS]          [4. Userspace / PID 1]
ROM → SPL → U-Boot  ───►  Uncompress, Parse DTB, ───► Mount ext4/UBIFS/NFS  ───► Run /sbin/init (BusyBox
Khởi tạo DDR, nạp         Init subsystems &           theo bootargs root=        / systemd) → login shell
Kernel + DTB vào RAM      built-in drivers
```

| Giai đoạn dừng | Dấu hiệu điển hình trên log UART | Hạng mục đối chiếu & xử lý ngay |
|---|---|---|
| **1. Bootloader** | Màn hình đen hoàn toàn, ký tự rác, hoặc treo ở `SPL:` / `DRAM:` | Nguồn/boot-mode pins, sai baudrate hoặc đảo TX/RX, cấu hình DDR timing sai, U-Boot không tìm thấy `Image`/`*.dtb` trên SD/eMMC/Flash. |
| **2. Kernel Init** | Treo ngay sau `Starting kernel ...` hoặc gặp `Kernel panic` / `Oops` sớm | Sai `console=ttyS0,115200` trong `bootargs`, địa chỉ load Kernel/DTB bị đè lên nhau trong RAM, sai `earlycon`, driver built-in treo khi đụng thanh ghi chưa cấp clock. |
| **3. Mount RootFS** | `VFS: Cannot open root device "mmcblk0p2"` hoặc `Unable to mount root fs` | Sai tham số `root=` hoặc thiếu `rootwait` (eMMC/USB chưa kịp enumerate!), driver storage biên dịch dạng module (`=m`) thay vì built-in (`=y`) khi không có initramfs, thiếu hỗ trợ ext4/UBIFS. |
| **4. Userspace / PID 1** | `No working init found` / `Kernel panic - Attempted to kill init!` / không có shell | Sai quyền thực thi `/sbin/init`, sai kiến trúc ABI/dynamic linker (`/lib/ld-linux-*.so`), thiếu `getty` trên đúng cổng tty trong `/etc/inittab` hoặc systemd unit lỗi. |

### Ví dụ minh họa (Đọc mốc trên UART log thực tế)
```text
U-Boot SPL 2024.01 ... DRAM: 512 MiB          <-- [Mốc 1] SPL khởi tạo DDR thành công
## Flattened Device Tree blob at 83000000
Starting kernel ...                           <-- [Giao điểm 1→2] Nếu im lặng tại đây: bật earlycon!
[    0.000000] Booting Linux on physical CPU 0x0
[    0.000000] Machine model: Acme Industrial Board
[    1.421005] EXT4-fs (mmcblk0p2): mounted filesystem  <-- [Mốc 3] Mount RootFS thành công
[    1.435112] Run /sbin/init as init process           <-- [Mốc 4] Bàn giao sang Userspace
acme-board login:
```

### Ngữ cảnh dùng trong thực tế
Xử lý board treo ngay khi vừa flash image mới, nâng cấp phiên bản kernel/U-Boot hoặc đổi chip eMMC/DDR từ nhà cung cấp khác.

### Lưu ý & Bẫy thường gặp
- **Kinh nghiệm vàng khi treo tại `Starting kernel ...`**: Bật `CONFIG_EARLY_PRINTK` / thêm `earlycon` và `loglevel=8 ignore_loglevel` vào U-Boot `bootargs` để thấy log trước khi serial driver chính thức khởi chạy.

---

</details>

## 4. Mid-level · Device Tree & Driver Integration

### Định nghĩa & Cơ chế
**Device Tree** tách mô tả phần cứng (địa chỉ base, IRQ, pinmux, clock, reset, topology bus) ra khỏi mã nguồn C của kernel:
- **Từ Schematic + Datasheet → DTS/DTSI**:
  1. Đọc schematic tìm chân nối ngoại vi → tra datasheet SoC lấy cấu hình **pinmux** (`pinctrl`), số **clock**, **reset line**, **GPIO/IRQ**.
  2. Tra chuẩn thuộc tính bắt buộc/tùy chọn trong `Documentation/devicetree/bindings/<subsystem>/*.yaml`.
  3. Chỉnh file `.dts` (board-level, kế thừa SoC `.dtsi`), biên dịch ra `.dtb` (`make dtbs` hoặc `dtc`).
- **Cơ chế Binding & Deferred Probe**:
  - Kernel duyệt DTB, tạo `platform_device` (hoặc `i2c_client`/`spi_device`) và khớp chuỗi **`compatible`** với bảng `of_device_id` của driver.
  - Khi khớp, kernel gọi hàm **`probe()`** của driver.
  - Nếu tài nguyên phụ thuộc (ví dụ clock, regulator, GPIO expander) chưa sẵn sàng, `probe()` trả về **`-EPROBE_DEFER`** — kernel đưa thiết bị vào hàng chờ thử lại sau (**Deferred Probe**).

### Ví dụ minh họa (DTS node & Lệnh xác minh trên board)
```dts
&fec1 {
    pinctrl-names = "default";
    pinctrl-0 = <&pinctrl_enet1>;
    phy-mode = "rgmii-id";          // PHY tự chèn TX/RX internal delay 2ns
    phy-handle = <&ethphy0>;
    status = "okay";

    mdio {
        #address-cells = <1>;
        #size-cells = <0>;
        ethphy0: ethernet-phy@1 {
            compatible = "ethernet-phy-ieee802.3-c22";
            reg = <1>;              // Địa chỉ MDIO PHY (từ chân strap schematic)
            reset-gpios = <&gpio1 24 GPIO_ACTIVE_LOW>;
            reset-assert-us = <10000>;
            reset-deassert-us = <30000>;
        };
    };
};
```
```bash
# Kiểm tra DTB THỰC TẾ đã nạp trên board (tránh bẫy sửa DTS nhưng U-Boot load DTB cũ!)
tr '\0' '\n' < /sys/firmware/devicetree/base/model
dtc -I fs /sys/firmware/devicetree/base -O dts | grep -A 15 "ethernet-phy"

# Kiểm tra driver binding & danh sách thiết bị đang bị kẹt deferred probe
ls -l /sys/bus/platform/drivers/fec/
cat /sys/kernel/debug/devices_deferred
dmesg | grep -iE "fec|mdio|phy|defer|probe"
```

### Ngữ cảnh dùng trong thực tế
Port BSP từ board tham chiếu (EVK/Reference Board) sang board sản phẩm của công ty khi thay đổi chân pinmux, chip PHY Ethernet, codec âm thanh hoặc cảm biến I2C/SPI.

### Lưu ý & Bẫy thường gặp
- **Bẫy "sửa DTS mãi không có tác dụng"**: Rất hay gặp do U-Boot vẫn tải file `.dtb` cũ trong phân vùng boot hoặc quên `status = "okay"` (mặc định trong `.dtsi` là `"disabled"`).
- **Kẹt `devices_deferred` vĩnh viễn**: Driver cung cấp regulator/clock/pinctrl bị tắt trong Kconfig (`=n`) hoặc lỗi `probe()`, khiến thiết bị phụ thuộc đứng chờ mãi không in lỗi rõ ràng.

---

## 5. Mid-level · Peripheral Bring-up (Flash/MTD & Ethernet)

### Định nghĩa & Cơ chế
#### A. Flash & MTD (Memory Technology Device)
Khác với eMMC/SD (là block device có FTL bên trong), raw **SPI NOR / NAND Flash** đi qua tầng **MTD** (phân vùng định nghĩa trong DTS `partitions` hoặc `mtdparts=`). Với NAND, dùng **UBI/UBIFS** trên MTD để quản lý bad-block và wear-leveling.

```dts
/* Ví dụ khai báo phân vùng MTD trên SPI NOR Flash trong DTS */
&ecspi1 {
    flash@0 {
        compatible = "jedec,spi-nor";
        reg = <0>;
        spi-max-frequency = <40000000>;
        partitions {
            compatible = "fixed-partitions";
            #address-cells = <1>;
            #size-cells = <1>;
            partition@0      { label = "bootloader"; reg = <0x000000 0x100000>; read-only; };
            partition@100000 { label = "u-boot-env"; reg = <0x100000 0x040000>; };
            partition@140000 { label = "kernel-fit"; reg = <0x140000 0xEC0000>; };
        };
    };
};
```
```bash
cat /proc/mtd                  # Liệt kê các phân vùng mtd0, mtd1...
mtdinfo /dev/mtd2              # Xem eraseblock size, page size, OOB size
mtd_debug info /dev/mtd1       # Kiểm tra kích thước & loại flash từ userspace
ubiattach -m 3 -d 0            # Gắn MTD3 (NAND) vào UBI device 0
```

#### B. Ethernet Bring-up (Toàn tuyến phần cứng & phần mềm)
```text
[SoC MAC] ═══ MII / RMII / RGMII (Data + Clock) ═══► [External PHY] ──► [Magnetics/RJ45]
    └─────────── MDIO / MDC (Management Bus) ──────────────▲
                 (Hoặc nối tới Managed Switch qua DSA + VLAN tagging)
```
Chuỗi xác minh Ethernet chuẩn từ dưới lên:
1. **MDIO & PHY ID**: `dmesg` phải đọc được `PHY ID` (khác `0x00000000` và `0xffffffff`). Nếu đọc ra `0xffff`, kiểm tra nguồn PHY, chân `PHY_RST` (timing assert/deassert!), điện trở pull-up đường MDIO, và **PHY address** strapping.
2. **Clock & Interface Mode**:
   - **RMII**: Cần clock 50MHz chuẩn xác (kiểm tra hướng clock: MAC xuất ra hay PHY/oscillator cấp vào).
   - **RGMII**: Cần 125MHz (cho 1Gbps) và cực kỳ nhạy với **TX/RX clock delay** (`rgmii`, `rgmii-id`, `rgmii-txid`, `rgmii-rxid` — sai delay gây hiện tượng **link UP 1000Mbps nhưng ping không thông hoặc toàn lỗi CRC!**).
3. **Auto-Negotiation & Link**: Xác nhận speed/duplex khớp giữa 2 đầu.
4. **Switch & DSA (Distributed Switch Architecture)**: Khi board có chip switch (Marvell/KSZ/RTL), Linux DSA biểu diễn từng cổng switch như một netdev chuẩn (`lan1`, `lan2`, `wan`) kết hợp `bridge vlan` cho VLAN hardware offloading.

### Ví dụ minh họa (Xác minh Ethernet sau bring-up)
```bash
ethtool eth0             # Kiểm tra Speed (1000Mb/s), Duplex (Full), Auto-neg, Link detected: yes
ethtool -S eth0          # QUAN TRỌNG: kiểm tra rx_crc_errors, rx_align_errors, tx_dropped phải = 0
ip -s link show eth0     # Đối chiếu RX/TX packets và errors
iperf3 -c 192.168.1.100 --bidir -t 60   # Stress truyền 2 chiều (phát hiện lỗi RGMII timing/DMA)
```

### Ngữ cảnh dùng trong thực tế
Mang board lên dây chuyền kiểm thử phần cứng (bring-up & DVT): xác nhận flash lưu được firmware/cấu hình ổn định và cổng Ethernet đạt băng thông chuẩn không rớt gói trước khi bàn giao cho team ứng dụng.

### Lưu ý & Bẫy thường gặp
- **Link UP nhưng 0 gói nhận được (hoặc toàn CRC error)**: 90% do sai `phy-mode` (`rgmii` vs `rgmii-id`), sai pinmux drive-strength, hoặc sai chiều clock 50MHz RMII.
- **Đừng chỉ ping thử 4 gói**: Một lỗi RGMII timing biên có thể pass `ping` 64 byte nhưng rớt hàng loạt gói khi chạy `iperf3 --bidir` full-duplex 1500B!

---

## 6. Senior · New-Board First Boot Bring-up Plan (10 Mốc)

### Định nghĩa & Cơ chế
Khi nhận bản mạch phần cứng đầu tiên (Rev A / EVT) từ nhà máy, kỹ sư Senior không cắm nguồn rồi flash ngay image hoàn chỉnh — mà đi theo **kế hoạch 10 mốc kiểm soát rủi ro**, cô lập rõ lỗi **Hardware vs Bootloader vs Kernel**:

| Mốc | Hạng mục kiểm tra | Công cụ đo | Kết quả kỳ vọng | Khoanh vùng khi lỗi |
|---|---|---|---|---|
| **1. Nguồn** | Short-circuit, điện áp các rail (3V3, 1V8, VDD_CORE, DDR) & Power Sequencing | DMM (đo trở kháng trước khi cấp nguồn!), DC PSU hạn dòng, Oscilloscope 4 kênh | Không chạm chập, đúng điện áp ±3%, đúng thứ tự lên nguồn của datasheet SoC | Lỗi HW (PMIC, tụ ngắn mạch, ngược linh kiện). |
| **2. Clock** | Thạch anh chính (24/25MHz), RTC 32.768kHz | Oscilloscope (probe 10x điện dung thấp) | Sóng ổn định đúng tần số & biên độ | Lỗi HW (sai tải tụ load cap, tinh thể lỗi). |
| **3. Reset** | Tín hiệu POR / nRESET giữ thấp đủ thời gian sau khi nguồn ổn định | Oscilloscope | Nhả mức cao sạch, không glitch sau power-good | Lỗi HW (mạch supervisor/reset IC). |
| **4. Boot Straps** | Điện áp các chân chọn nguồn boot (SD/eMMC/NOR/USB) lúc nhả reset | DMM / Logic Analyzer | Đúng bảng mức logic Boot ROM | Lỗi HW (điện trở pull-up/down sai hoặc bị ngoại vi kéo nhầm). |
| **5. UART Console** | Kênh debug serial đầu tiên | USB-UART + Logic Analyzer | Có tín hiệu TX từ Boot ROM / SPL (`115200 8N1`) | Không có TX → kiểm tra lại Mốc 1–4 hoặc thử chế độ USB recovery của ROM. |
| **6. DDR Calibration** | Khởi tạo DDR3/DDR4/LPDDR4 & stress test bộ nhớ trong SPL/U-Boot | U-Boot `mtest` / công cụ DDR stress của hãng SoC | Pass test read/write/walking-bit ở tốc độ mục tiêu | Lỗi Bootloader (sai timing/impedance config) hoặc lỗi HW (trace length/hàn BGA). |
| **7. Bootloader** | U-Boot đầy đủ, đọc được storage/network | UART + lệnh U-Boot (`mmc list`, `sf probe`, `ping`) | Đọc được phân vùng boot & nạp Kernel/DTB vào RAM | Lỗi cấu hình U-Boot / pinmux / nguồn storage. |
| **8. Kernel** | Uncompress, parse DTB, init scheduler/IRQ/console | UART (`earlycon`, `loglevel=8`) | Không Oops/Panic, nhận đúng CPU cores & RAM | Lỗi DTB / Kconfig / driver built-in. |
| **9. RootFS** | Mount root & vào shell PID 1 | UART (`mount`, `df -h`, `dmesg`) | Vào shell ổn định, mount đúng R/W hoặc R/O | Lỗi `bootargs`, driver storage hoặc image rootfs. |
| **10. Peripherals** | Flash, Ethernet, I2C, SPI, USB, GPIO, Watchdog | `i2cdetect`, `ethtool`, `iperf3`, Logic Analyzer | Đạt chuẩn tốc độ, 0 error counter | Lỗi DTS (pinmux/clock/IRQ) hoặc lỗi đường mạch ngoại vi. |

**Cold-Boot Stress Test (Bắt buộc trước khi ký nhận board)**:
Lắp relay điều khiển nguồn tự động **cắt/cấp nguồn nguội 100–500 chu kỳ** (kèm test ở biên nhiệt độ nếu có buồng nhiệt). Mục tiêu phát hiện các lỗi xác suất thấp (2–5% fail): tụ xả chưa hết làm loạn power sequencing, PHY không kịp reset, hoặc DDR training lỗi ở nhiệt độ lạnh/nóng.

### Ngữ cảnh dùng trong thực tế
Phối hợp trực tiếp giữa kỹ sư BSP và kỹ sư phần cứng (EE) trong tuần đầu tiên nhận mẫu PCB Rev A (EVT/DVT) để lập danh sách ECO (sửa mạch) sớm nhất có thể.

### Lưu ý & Bẫy thường gặp
- **Không đo trở kháng các rail nguồn trước khi cấp điện**: Một tụ gốm hàn chạm trên đường 3V3 có thể làm cháy PMIC hoặc SoC mẫu hiếm ngay giây đầu tiên.
- **Chỉ test `reboot` phần mềm (warm boot)**: Warm boot bỏ qua power sequencing và không xả hết tụ nguồn, che giấu hoàn toàn lỗi khởi động nguội ngoài thực tế.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **C++ Hardware Self-Test Tooling (Production / Factory Test)**:
   Viết một binary C++ chạy lúc xuất xưởng hoặc bảo trì: kiểm tra phiên bản FW (`/etc/os-release`, `/proc/version`), kiểm tra storage (`/proc/mtd` hoặc block device + test read/write checksum), kiểm tra Ethernet (`operstate == "up"`, tốc độ link, error counter = 0) → xuất báo cáo JSON có cấu trúc kèm mã thoát `0` (PASS) / `1` (FAIL):
   ```cpp
   #include <fstream>
   #include <iostream>
   #include <string>

   std::string read_line(const std::string &path) {
       std::ifstream f(path);
       std::string s;
       std::getline(f, s);
       return s;
   }

   int main() {
       std::string fw    = read_line("/proc/version");
       std::string link  = read_line("/sys/class/net/eth0/operstate");
       std::string rxerr = read_line("/sys/class/net/eth0/statistics/rx_crc_errors");
       bool mtd_ok  = !read_line("/proc/mtd").empty();
       bool eth_ok  = (link == "up" && rxerr == "0");
       bool pass    = !fw.empty() && mtd_ok && eth_ok;

       std::cout << "{\"fw_ok\":" << (!fw.empty()) << ",\"storage_ok\":" << mtd_ok
                 << ",\"eth_ok\":" << eth_ok << ",\"result\":\"" << (pass ? "PASS" : "FAIL")
                 << "\"}\n";
       return pass ? 0 : 1;
   }
   ```
2. **JTAG Debugging (OpenOCD / Trace32 + `gdb-multiarch`)**:
   Cứu cánh khi board treo ở Boot ROM/SPL trước khi có UART: gắn JTAG đọc thanh ghi `PC`/`LR`, dump vùng nhớ log buffer của kernel (`__log_buf`) để xem kernel chết tại dòng nào dù màn hình UART trắng tinh.
3. **Chẩn đoán DMA & Cache Coherency**:
   CPU dùng cache (L1/L2) còn DMA đọc/ghi thẳng DRAM. Nếu driver quên đồng bộ cache:
   - Dùng **Coherent DMA** (`dma_alloc_coherent()`): vùng nhớ non-cacheable/hardware-coherent, tiện cho ring descriptor nhỏ.
   - Dùng **Streaming DMA** (`dma_map_single()` / `dma_sync_single_for_cpu/device()`): hiệu năng cao cho buffer lớn (packet/video).
   - *Triệu chứng lỗi kinh điển*: Dữ liệu DMA đọc về thỉnh thoảng lẫn byte cũ (stale cache) hoặc sửa 1 biến bên cạnh làm hỏng buffer DMA (thiếu căn lề theo `ARCH_DMA_MINALIGN` — thường 64 byte!).
4. **Secure Boot & Cơ chế Rollback (A/B Update)**:
   - **Chain of Trust**: Boot ROM xác thực chữ ký số (RSA/ECDSA dùng public key hash đốt cứng trong eFUSE/OTP) của SPL/U-Boot → U-Boot xác thực **FIT Image** (Kernel + DTB + Initramfs) → Kernel xác thực RootFS chỉ đọc bằng **`dm-verity`**.
   - **A/B Rollback an toàn**: OTA ghi firmware mới vào phân vùng thụ động (Slot B), đặt `bootlimit=3` và `upgrade_available=1` trong U-Boot env, kích hoạt **Hardware Watchdog**. Nếu Slot B boot lỗi/panic trước khi ứng dụng đánh dấu "healthy", Watchdog reset máy; quá `bootlimit`, U-Boot tự động quay về Slot A đang hoạt động ổn định.

---

## Tự kiểm tra nhanh

1. Trong Linux driver, vì sao không nên dùng con trỏ `volatile uint32_t *` truy cập thanh ghi MMIO mà phải dùng `ioremap()` kèm `readl()`/`writel()`?
2. Board của bạn dừng ở dòng `Starting kernel ...` trên UART console và im bặt. Nêu 3 nguyên nhân phổ biến nhất và 2 tham số `bootargs` bạn thêm vào để nhìn thấy log sớm hơn.
3. Khi driver Ethernet đã nhận PHY qua MDIO và `ethtool eth0` báo `Link detected: yes (1000Mb/s)`, nhưng truyền gói tin bị lỗi `rx_crc_errors` tăng vọt — bạn kiểm tra thông số nào đầu tiên trong Device Tree?
4. Làm sao phân biệt một thiết bị chưa chạy được là do *chưa khớp `compatible`* hay do *đang bị kẹt `-EPROBE_DEFER`* trên board đang chạy?
5. Trong kế hoạch first-boot 10 mốc trên board phần cứng mới (Rev A), bước nào phải làm **trước khi** bật nguồn cấp cho mạch lần đầu tiên, và vì sao cần chạy cold-boot stress test hàng trăm chu kỳ?

---

[Trang chính](../../README.md) · [Embedded Linux và BSP](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 06.03](../03-embedded-linux/README.md) · [Chọn phần tiếp theo](../../ROADMAP.md)
