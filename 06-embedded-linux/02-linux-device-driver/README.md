# 06.02 · Linux Device Driver

[Trang chính](../../README.md) · [Embedded Linux và BSP](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 06.01](../01-build-kernel/README.md) · [06.03 →](../03-embedded-linux/README.md)

> Mã đối chiếu **B13**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Module và driver (bài [23](../../04-kernel-internals/08-driver-va-io/README.md), [38](../01-build-kernel/README.md)). **Trọng tâm thực hành** · Ghép Device Tree với hàm probe.

## Có node trong Device Tree sao probe chưa chạy?

Một node có status disabled thường không được tạo thành platform device. Kiểm tra cây thực tế sau boot, rồi đối chiếu compatible với bảng khớp của driver. Sửa file nguồn mà vẫn nạp DTB cũ sẽ giữ nguyên triệu chứng.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu cơ chế kết nối phần cứng với nhân Linux thông qua kiến trúc Device Model, Device Tree và các subsystem chuẩn. Trên MCU/FreeRTOS bạn gọi trực tiếp HAL/thanh ghi trong cùng không gian địa chỉ; trên Linux mọi truy cập phần cứng phải qua **Device Driver** trong Kernel Space, tách biệt mô tả phần cứng (Device Tree) khỏi logic điều khiển (Driver) và cấp giao diện chuẩn cho User Space qua VFS (`/dev`, `/sys`).

---

## Sơ đồ trực quan: Linux Device Model (Bus–Device–Driver), Device Tree & Luồng Syscall xuống Phần cứng

![Linux Device Model (Bus–Device–Driver), Device Tree & Luồng Syscall xuống Phần cứng](diagrams/13-driver-device-model-dt.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/13-driver-device-model-dt.drawio.svg`](diagrams/13-driver-device-model-dt.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên (Khớp phần cứng → Driver lúc boot)**: File `.dts` mô tả địa chỉ thanh ghi (`reg`), ngắt (`interrupts`), clock và chuỗi `compatible`. Khi boot, Platform Bus khớp `compatible` giữa Device và Driver để gọi `probe()` — nơi dùng `devm_*` khởi tạo tài nguyên và tạo `/dev/*`, `/sys/*`.
- **Nửa dưới (Đường đi runtime của `read()`)**: Ứng dụng gọi `read(fd, ...)` → VFS tra `file_operations` → Driver tương tác phần cứng qua **MMIO (`ioremap` + `readl`/`writel`)** hoặc **DMA** → sao chép dữ liệu an toàn ngược lên User Space bằng `copy_to_user()` (tôn trọng cơ chế SMAP/PAN và Cache Coherency).

---
## 1. Loadable Kernel Module (LKM) & Phân loại thiết bị

### Định nghĩa & Cơ chế
- **Loadable Kernel Module (LKM)**: Đoạn mã biên dịch thành file `.ko` có thể nạp/gỡ động vào kernel đang chạy mà không cần build lại hay reboot kernel.
  - `module_init(fn)`: đăng ký hàm khởi tạo khi nạp module (`__init` giúp kernel giải phóng vùng nhớ hàm sau khi chạy).
  - `module_exit(fn)`: đăng ký hàm dọn dẹp tài nguyên khi gỡ module (`__exit`).
  - `MODULE_LICENSE("GPL")`: bắt buộc khai báo bản quyền; thiếu hoặc dùng `"Proprietary"` sẽ đánh dấu **kernel tainted** và không gọi được các symbol xuất bằng `EXPORT_SYMBOL_GPL()`.
  - Công cụ quản lý: `insmod foo.ko` (nạp file trực tiếp, không tự giải quyết dependency), `modprobe foo` (đọc `/lib/modules/$(uname -r)/modules.dep`, tự nạp module phụ thuộc), `rmmod foo` / `modprobe -r foo` (gỡ module khi refcount = 0), `lsmod` / `modinfo`.
- **Ba nhóm thiết bị kinh điển trong Linux**:

| Loại thiết bị | Đơn vị truy cập | Giao diện User Space | Ví dụ thực tế |
|---|---|---|---|
| **Character Device** | Dòng byte tuần tự (có thể `ioctl`) | Node `/dev/*` (`c` trong `ls -l`) | UART (`/dev/ttyS0`), I2C, GPIO, RTC, sensor |
| **Block Device** | Khối (sector 512B/4KB), hỗ trợ random access & Page Cache | Node `/dev/*` (`b` trong `ls -l`), mount FS | eMMC (`/dev/mmcblk0`), NVMe, SATA, SD card |
| **Network Device** | Gói tin (packet/frame), không có node `/dev` | Socket API, `netdev` (`eth0`, `wlan0`), Netlink | Ethernet MAC, Wi-Fi, CAN (`can0`) |

### Ví dụ minh họa
```c
#include <linux/init.h>
#include <linux/module.h>

static int __init hello_init(void) {
    pr_info("hello_lkm: loaded\n");
    return 0;
}
static void __exit hello_exit(void) {
    pr_info("hello_lkm: unloaded\n");
}
module_init(hello_init);
module_exit(hello_exit);
MODULE_LICENSE("GPL");
MODULE_AUTHOR("Embedded Engineer");
```
```makefile
# Makefile out-of-tree build (cross-compile thêm ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu-)
obj-m += hello_lkm.o
all:
	make -C /lib/modules/$(shell uname -r)/build M=$(PWD) modules
```

### Ngữ cảnh dùng trong thực tế
Phát triển nhanh driver ngoại vi mới (nạp/gỡ liên tục khi bring-up), hoặc giảm kích thước kernel image bằng cách chỉ nạp driver khi thiết bị thực sự xuất hiện (USB/PCIe/Wi-Fi).

### Lưu ý & Bẫy thường gặp
- **Version magic (`vermagic`) mismatch**: `.ko` phải biên dịch khớp tuyệt đối với đúng source/config của kernel đang chạy, nếu không `insmod` báo `Invalid module format`.
- Quên giải phóng tài nguyên trong `module_exit` gây memory leak hoặc kernel oops khi gỡ và nạp lại module.

---

## 2. Character Device, Major/Minor & Giao tiếp User–Kernel

### Định nghĩa & Cơ chế
- **Major & Minor number** (`dev_t` 32-bit: 12-bit Major định danh driver, 20-bit Minor định danh từng instance thiết bị như `ttyS0`, `ttyS1`):
  - Dùng `alloc_chrdev_region(&dev, 0, count, "mydev")` để kernel cấp động Major (tránh đụng độ số tĩnh của `register_chrdev_region`).
  - Dùng `struct cdev` (`cdev_init`, `cdev_add`, `cdev_del`) để gắn tập hàm `file_operations` với cặp Major/Minor trong kernel.
- **`struct file_operations`**: Bảng con trỏ hàm (tương đương vtable) kết nối syscall từ VFS xuống driver: `.open`, `.read`, `.write`, `.unlocked_ioctl`, `.poll`, `.mmap`, `.release`.
- **`copy_to_user()` và `copy_from_user()`**: Sao chép an toàn giữa bộ nhớ Kernel và bộ nhớ ảo User Space. Hàm tự kiểm tra địa chỉ user hợp lệ (`access_ok`), xử lý Page Fault nếu trang bộ nhớ chưa nạp vào RAM, và tương thích với cơ chế bảo vệ phần cứng **SMAP/PAN** (chặn kernel truy cập trực tiếp trang user).

### Ví dụ minh họa
```c
static char kbuf[128];
static size_t klen;

static ssize_t my_write(struct file *f, const char __user *ubuf, size_t len, loff_t *off) {
    size_t n = min(len, sizeof(kbuf));
    if (copy_from_user(kbuf, ubuf, n)) return -EFAULT; // trả về số byte KHÔNG copy được
    klen = n;
    return n;
}
static ssize_t my_read(struct file *f, char __user *ubuf, size_t len, loff_t *off) {
    if (*off >= klen) return 0; // EOF
    size_t n = min(len, klen - (size_t)*off);
    if (copy_to_user(ubuf, kbuf + *off, n)) return -EFAULT;
    *off += n;
    return n;
}
static const struct file_operations my_fops = {
    .owner = THIS_MODULE, .read = my_read, .write = my_write,
};
```

### Ngữ cảnh dùng trong thực tế
Viết character driver cho cảm biến tùy biến, bộ điều khiển FPGA qua memory bus, hoặc giao diện `ioctl` điều khiển phần cứng chuyên biệt (hoặc dùng `miscdevice` khi chỉ cần 1 Minor trên Major 10).

### Lưu ý & Bẫy thường gặp
- **TUYỆT ĐỐI KHÔNG dereference trực tiếp con trỏ `__user`!** (`*ubuf = 'a'` sẽ gây Kernel Oops/Panic do SMAP/PAN, lỗi trang chưa map, hoặc tạo lỗ hổng ghi đè bộ nhớ kernel).
- `copy_to_user()`/`copy_from_user()` có thể **sleep** (khi kích hoạt page fault) → cấm gọi khi đang giữ `spinlock` hoặc trong Interrupt Context.
- Kiểm tra giá trị trả về: khác 0 nghĩa là copy thiếu byte → phải trả `-EFAULT`.

---

## 3. Linux Device Model & Platform Driver

### Định nghĩa & Cơ chế
Linux thống nhất quản lý mọi thiết bị theo mô hình 3 thực thể **Bus – Device – Driver**:
```
         +----------------------+
         |         Bus          |  (platform, i2c, spi, pci, usb)
         |   match(dev, drv)    |
         +----------+-----------+
           /                  \
  +-------v-------+    +-------v-------+
  |    Device     |    |    Driver     |
  | (từ DT / ACPI |    |  probe()      |
  |  hoặc enum)   |    |  remove()     |
  +---------------+    +---------------+
```
- **Bus**: Trung gian ghép đôi thiết bị và driver (`match()` dựa trên chuỗi `compatible`, PCI ID, USB VID/PID...).
- **Platform Driver**: Dành cho thiết bị on-SoC không tự khám phá được (non-discoverable: UART, GPIO, Timer, Ethernet MAC). Khai báo `struct platform_driver` và đăng ký bằng `module_platform_driver()`.
- **`probe()` & `remove()`**:
  - `probe(pdev)`: chạy khi Bus match thành công; làm nhiệm vụ đọc tài nguyên (MMIO, IRQ, clock, GPIO), khởi tạo phần cứng và đăng ký với subsystem.
  - `remove(pdev)`: chạy khi gỡ driver hoặc tháo thiết bị; giải phóng tài nguyên theo thứ tự ngược lại.
- **Deferred Probe (`-EPROBE_DEFER`)**: Nếu thiết bị A cần clock/regulator/GPIO từ thiết bị B mà B chưa `probe()`, hàm `devm_gpiod_get()`/`devm_clk_get()` trả `-EPROBE_DEFER`. Driver A trả mã lỗi này từ `probe()` để kernel xếp vào hàng đợi thử lại sau khi các driver khác nạp xong.
- **`devm_*` (Managed Device Resources)**: Các hàm như `devm_kzalloc()`, `devm_ioremap_resource()`, `devm_request_threaded_irq()`, `devm_gpiod_get()` gắn vòng đời tài nguyên với `struct device`. Khi `probe()` lỗi giữa chừng hoặc `remove()` hoàn tất, kernel tự động giải phóng toàn bộ, loại bỏ khối `goto err_*` dài dòng và tránh rò rỉ tài nguyên.

### Ví dụ minh họa
```c
static int my_probe(struct platform_device *pdev) {
    struct my_priv *priv = devm_kzalloc(&pdev->dev, sizeof(*priv), GFP_KERNEL);
    if (!priv) return -ENOMEM;

    priv->base = devm_platform_ioremap_resource(pdev, 0);
    if (IS_ERR(priv->base)) return PTR_ERR(priv->base);

    priv->rst_gpio = devm_gpiod_get(&pdev->dev, "reset", GPIOD_OUT_HIGH);
    if (IS_ERR(priv->rst_gpio))
        return dev_err_probe(&pdev->dev, PTR_ERR(priv->rst_gpio), "get reset gpio\n");

    platform_set_drvdata(pdev, priv);
    return 0;
}
static const struct of_device_id my_of_match[] = {
    { .compatible = "acme,my-sensor" }, { }
};
MODULE_DEVICE_TABLE(of, my_of_match);

static struct platform_driver my_drv = {
    .probe  = my_probe,
    .driver = { .name = "my-sensor", .of_match_table = my_of_match },
};
module_platform_driver(my_drv);
```

### Ngữ cảnh dùng trong thực tế
Hầu như 100% driver ngoại vi tích hợp trên SoC ARM/RISC-V (NXP i.MX, TI AM62x, Rockchip, Raspberry Pi) là Platform Driver hoặc client driver gắn trên I2C/SPI bus.

### Lưu ý & Bẫy thường gặp
- Không dùng `devm_kzalloc()` cho dữ liệu có vòng đời dài hơn `struct device` (ví dụ struct bị giữ bởi User Space đang mở `/dev` sau khi thiết bị bị hot-unplug → dùng-after-free).
- Dùng `dev_err_probe()` thay cho `dev_err()` để tránh spam log dmesg khi xảy ra `-EPROBE_DEFER`.

---

## 4. Device Tree & Các Subsystem Ngoại vi (GPIO, I2C, SPI, UART)

### Định nghĩa & Cơ chế
- **Device Tree**: Cấu trúc dữ liệu dạng cây mô tả phần cứng (địa chỉ thanh ghi, IRQ, pinmux, bus topology) tách biệt hoàn toàn khỏi mã nguồn kernel — thay cho kiểu hardcode địa chỉ trong file board C cũ.
  - **DTSI** (`.dtsi`): File include dùng chung cho cả dòng SoC (ví dụ `imx8mp.dtsi`).
  - **DTS** (`.dts`): File cụ thể cho từng board, `#include` DTSI và ghi đè thuộc tính (`status = "okay"`).
  - **DTB** (`.dtb`): Dạng nhị phân biên dịch bởi `dtc` (Device Tree Compiler), được U-Boot nạp vào RAM và truyền cho kernel lúc boot.
  - Các thuộc tính cốt lõi:
    - `compatible = "vendor,model"`: Khóa khớp với `of_match_table` của driver.
    - `reg = <addr size>`: Địa chỉ vật lý MMIO hoặc địa chỉ slave (I2C 7-bit, SPI chip-select).
    - `interrupts` + `interrupt-parent`: Số line ngắt và kiểu kích hoạt (rising/falling/level).
    - `pinctrl-0`, `pinctrl-names`: Cấu hình muxing chân vật lý (pull-up, drive strength, alternate function).
- **Subsystem ngoại vi chuẩn**:
  - **GPIO Subsystem (`gpiod_*`)**: API descriptor-based hiện đại thay thế legacy integer `gpio_*` (đã deprecated). Hàm chính: `devm_gpiod_get()`, `gpiod_set_value_cansleep()`, `gpiod_get_value()`, `gpiod_to_irq()`. Tự động xử lý cực tính `GPIO_ACTIVE_LOW` từ DT.
  - **I2C**: Tách **I2C Adapter** (controller trên SoC) và **I2C Client Driver** (`struct i2c_driver`, hàm `i2c_smbus_read_byte_data()`, `i2c_transfer()`).
  - **SPI**: Tách **SPI Controller** và **SPI Protocol Driver** (`struct spi_driver`, `spi_sync()`, `spi_write_then_read()`).
  - **UART**: Quản lý bởi **TTY / Serial Core** (`uart_driver`, `uart_port`, hoặc **serdev** khi gắn chip Bluetooth/GPS cố định trên UART trong kernel).

### Ví dụ minh họa (DTS cho cảm biến I2C có chân ngắt & pinctrl)
```dts
&i2c1 {
    clock-frequency = <400000>;
    pinctrl-names = "default";
    pinctrl-0 = <&pinctrl_i2c1>;
    status = "okay";

    temp_sensor: sensor@48 {
        compatible = "acme,my-temp";
        reg = <0x48>;
        interrupt-parent = <&gpio1>;
        interrupts = <12 IRQ_TYPE_EDGE_FALLING>;
        reset-gpios = <&gpio2 5 GPIO_ACTIVE_LOW>;
    };
};
```

### Ngữ cảnh dùng trong thực tế
Board bring-up: một bản kernel Image duy nhất chạy được trên hàng chục biến thể phần cứng khác nhau chỉ bằng cách thay file `.dtb` tương ứng từng revision PCB.

### Lưu ý & Bẫy thường gặp
- `gpiod_set_value()` vs `gpiod_set_value_cansleep()`: nếu chân GPIO nằm trên **I2C/SPI GPIO Expander**, thao tác set pin phải truyền bus (có thể sleep) → gọi bản không `_cansleep` trong atomic context sẽ nổ `BUG: scheduling while atomic`.
- Quên khai báo `pinctrl` khiến driver `probe()` thành công nhưng đo oscilloscope không thấy xung ra chân vật lý.
- Quên `status = "okay"` làm node bị kernel bỏ qua vì mặc định trong `.dtsi` các ngoại vi thường để `status = "disabled"`.

---

## 5. Interrupt Handling, DMA & MMIO

### Định nghĩa & Cơ chế
- **Interrupt Handling**:
  - `request_irq(irq, handler, flags, name, dev_id)`: Đăng ký Hard IRQ handler (chạy trong Interrupt Context — không được sleep, phải cực nhanh).
  - `devm_request_threaded_irq(dev, irq, hard_fn, thread_fn, flags, name, dev_id)`: Chia đôi xử lý — `hard_fn` đọc/xóa cờ ngắt thanh ghi và trả `IRQ_WAKE_THREAD`; `thread_fn` chạy trong kernel thread (Process Context — được phép sleep, gọi I2C/SPI/mutex). Nếu `hard_fn = NULL` và truyền `IRQF_ONESHOT`, kernel tự mask IRQ đến khi `thread_fn` chạy xong (chuẩn mực cho ngắt từ chip I2C/SPI).
- **MMIO (Memory-Mapped I/O) & `ioremap()`**:
  - Kernel không truy cập trực tiếp địa chỉ vật lý thanh ghi ngoại vi mà phải ánh xạ sang địa chỉ ảo non-cacheable qua `ioremap()` / `devm_platform_ioremap_resource()` (trả về con trỏ đánh dấu `__iomem`).
  - Bắt buộc đọc/ghi qua accessor **`readl()` / `writel()`** (hoặc `readl_relaxed()`/`writel_relaxed()`).
  - **Memory Barrier**: `readl()`/`writel()` tích hợp sẵn barrier (`mb()`/`wmb()`) để ngăn cả compiler lẫn CPU out-of-order đảo thứ tự ghi thanh ghi (ví dụ: ghi dữ liệu vào DMA descriptor *trước* khi ghi bit START vào thanh ghi control). Bản `_relaxed` bỏ barrier để tối ưu tốc độ nhưng chỉ dùng khi chắc chắn không ảnh hưởng thứ tự DMA/memory.
- **DMA & DMA Mapping**:
  DMA truyền dữ liệu trực tiếp giữa ngoại vi và RAM không qua CPU. Trên hệ thống không có hardware cache coherency (đa số SoC ARM nhúng), CPU đọc/ghi qua L1/L2 Cache còn DMA đọc/ghi thẳng DRAM → phải đồng bộ cache qua DMA API:

| Cơ chế DMA | API tiêu biểu | Bản chất & Khi nào dùng |
|---|---|---|
| **Coherent (Consistent)** | `dma_alloc_coherent()` / `dma_free_coherent()` | Cấp vùng nhớ vật lý liên tục, thường uncached/write-combining. CPU & thiết bị thấy dữ liệu ngay lập tức không cần flush cache. Dùng cho **ring buffer descriptor** tồn tại suốt vòng đời driver. |
| **Streaming** | `dma_map_single()` / `dma_unmap_single()`, `dma_sync_single_for_cpu/device()` | Ánh xạ buffer tạm có sẵn (cacheable) theo hướng `DMA_TO_DEVICE` (cache **flush/clean** xuống RAM trước khi DMA đọc) hoặc `DMA_FROM_DEVICE` (cache **invalidate** trước khi CPU đọc). Tốc độ CPU xử lý buffer cao hơn coherent; dùng cho payload gói tin mạng, khung hình camera. |

### Ví dụ minh họa
```c
/* Streaming DMA gửi buffer xuống thiết bị */
dma_addr_t dma_handle = dma_map_single(dev, tx_buf, len, DMA_TO_DEVICE);
if (dma_mapping_error(dev, dma_handle)) return -ENOMEM;

writel(lower_32_bits(dma_handle), priv->base + REG_DMA_ADDR); // có barrier đảm bảo map xong
writel(len | BIT(0),              priv->base + REG_DMA_CTRL); // kích hoạt DMA

/* Trong interrupt hoàn tất truyền: */
dma_unmap_single(dev, dma_handle, len, DMA_TO_DEVICE);
```

### Ngữ cảnh dùng trong thực tế
Ethernet MAC, SPI/UART tốc độ cao, V4L2 camera capture, audio I2S/ALSA đều dùng DMA ring descriptor (coherent) kết hợp payload buffer (streaming / scatter-gather `dma_map_sg`).

### Lưu ý & Bẫy thường gặp
- **Bẫy Cache Line Sharing với Streaming DMA**: Nếu `tx_buf` dùng chung cache line (64 byte) với biến khác nằm cạnh trong struct, lệnh cache invalidate sẽ làm mất dữ liệu của biến cạnh bên → luôn cấp riêng buffer hoặc căn chỉnh `____cacheline_aligned`.
- Dùng sai địa chỉ: `virt_to_phys()` không phải địa chỉ bus của thiết bị (đặc biệt khi có **IOMMU/SMMU**); luôn truyền `dma_addr_t` từ DMA API cho thanh ghi thiết bị.
- Trong `request_irq` với `IRQF_SHARED`, `dev_id` bắt buộc khác `NULL` và handler phải kiểm tra thanh ghi trạng thái xem ngắt có thực sự của mình không (`IRQ_NONE` vs `IRQ_HANDLED`).

---

## 6. Sysfs, Procfs, udev & Power Management

### Định nghĩa & Cơ chế
- **Sysfs (`/sys`)**: Hệ thống file ảo phản ánh trực tiếp cây **Linux Device Model** (`/sys/bus/`, `/sys/devices/`, `/sys/class/`). Driver tạo thuộc tính cấu hình/trạng thái bằng `DEVICE_ATTR_RW()`/`ATTRIBUTE_GROUPS()`. Quy tắc vàng: **một file sysfs chỉ chứa đúng một giá trị đơn giản** (ASCII).
- **Procfs (`/proc`)**: Hệ thống file ảo ban đầu cho thông tin tiến trình (`/proc/<PID>`) và thống kê hệ thống (`/proc/interrupts`, `/proc/iomem`, `/proc/device-tree`). Driver hiện đại **không nên** thêm node mới vào `/proc`; hãy dùng `/sys` cho cấu hình chuẩn và `debugfs` (`/sys/kernel/debug`) cho debug nội bộ.
- **`udev` & `mdev`**:
  - Khi kernel phát hiện thiết bị mới, nó tạo `devtmpfs` node và bắn **uevent** qua Netlink socket (`KOBJ_ADD`/`KOBJ_REMOVE`).
  - **`udev`** (`systemd-udevd` trên desktop/Yocto) lắng nghe uevent và thực thi **udev rules** (`/etc/udev/rules.d/*.rules`): đặt tên symlink cố định, phân quyền `chmod`/`chown`, hoặc kích chạy script/nạp firmware.
  - **`mdev`** (tích hợp trong BusyBox) là phiên bản siêu nhẹ cho hệ thống nhúng tối giản (`/etc/mdev.conf`).
- **Power Management (`dev_pm_ops`)**:
  - **System Suspend/Resume**: Toàn hệ thống ngủ (`echo mem > /sys/power/state`), kernel gọi `.suspend` (lưu thanh ghi, tắt clock/nguồn) và `.resume` (khôi phục phần cứng). Dùng macro `DEFINE_SIMPLE_DEV_PM_OPS()`.
  - **Runtime PM**: Tắt nguồn/clock **từng thiết bị riêng lẻ** khi rảnh trong lúc CPU vẫn chạy. Driver bật `pm_runtime_enable()`, gọi `pm_runtime_get_sync()` trước khi chạm thanh ghi và `pm_runtime_put_autosuspend()` khi xong; kernel gọi callback `.runtime_suspend`/`.runtime_resume`.

### Ví dụ minh họa
```bash
# udev rule (/etc/udev/rules.d/99-gps.rules): tạo symlink cố định /dev/gps0 cho USB-UART theo VID/PID
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", MODE="0660", GROUP="dialout", SYMLINK+="gps0"
```
```c
/* Runtime PM trong driver */
static int my_runtime_suspend(struct device *dev) {
    struct my_priv *p = dev_get_drvdata(dev);
    clk_disable_unprepare(p->clk);
    return 0;
}
static int my_runtime_resume(struct device *dev) {
    struct my_priv *p = dev_get_drvdata(dev);
    return clk_prepare_enable(p->clk);
}
static DEFINE_RUNTIME_DEV_PM_OPS(my_pm_ops, my_runtime_suspend, my_runtime_resume, NULL);
```

### Ngữ cảnh dùng trong thực tế
Thiết bị IoT chạy pin (camera, gateway công nghiệp) dùng Runtime PM để cắt clock I2C/SPI/Display ngay khi không có giao dịch; udev rules giúp ứng dụng mở `/dev/modem_at` ổn định thay vì đoán `/dev/ttyUSB0` hay `ttyUSB1`.

### Lưu ý & Bẫy thường gặp
- Truy cập thanh ghi MMIO khi clock/power domain của ngoại vi đang bị Runtime PM tắt sẽ gây **External Data Abort / SError (treo cứng bus AXI/APB)** ngay lập tức.
- Tránh đọc/ghi nặng hoặc block lâu trong `show`/`store` của sysfs mà không có lock bảo vệ khỏi race condition với `remove()`.

---

## Kinh nghiệm nâng cao & Đào sâu
- **Tái sử dụng Subsystem có sẵn trước khi viết Char Driver trần**: Linux đã có sẵn khung chuẩn cho gần như mọi phần cứng — cảm biến dùng **IIO** (`drivers/iio`), cảm biến nhiệt/điện áp dùng **hwmon**, đèn dùng **LED**, nút bấm dùng **Input**, thanh ghi I2C/SPI dùng **Regmap** (tự lo locking, cache thanh ghi và debugfs). Viết đúng subsystem giúp người dùng có sẵn công cụ userspace và dễ upstream.
- **Kiểm tra trạng thái bind/defer nhanh trên target**:
  - Xem danh sách thiết bị bị kẹt `-EPROBE_DEFER`: `cat /sys/kernel/debug/devices_deferred`.
  - Xem DT thực tế kernel đang thấy: `ls /proc/device-tree/` hoặc giải mã lại `dtc -I fs /sys/firmware/devicetree/base`.
  - Unbind/rebind driver không cần reboot: `echo <dev-name> > /sys/bus/platform/drivers/<drv>/unbind`.
- **Debug lỗi ngắt và địa chỉ**: Kiểm tra `/proc/interrupts` xem bộ đếm IRQ có tăng không; kiểm tra `/proc/iomem` xem dải địa chỉ thanh ghi có bị driver khác chiếm trước không.
- **Bật công cụ kiểm tra ngay trong kernel khi phát triển driver**: `CONFIG_PROVE_LOCKING` (Lockdep phát hiện tiềm năng deadlock), `CONFIG_KASAN` (phát hiện out-of-bounds/use-after-free trong kernel), `CONFIG_DMA_API_DEBUG` (bắt lỗi sai hướng hoặc quên unmap DMA).

---

## Tự kiểm tra nhanh
1. Tại sao truy cập trực tiếp con trỏ buffer từ User Space trong hàm `write()` của driver lại nguy hiểm dù địa chỉ đó hợp lệ? `copy_from_user()` xử lý những việc gì bên dưới?
2. Khi viết driver cho cảm biến I2C có chân ngắt báo dữ liệu sẵn sàng, vì sao phải dùng `devm_request_threaded_irq()` với `IRQF_ONESHOT` thay vì đọc I2C trực tiếp trong Hard IRQ handler?
3. So sánh cơ chế hoạt động và trường hợp sử dụng giữa `dma_alloc_coherent()` và `dma_map_single()`. Điều gì xảy ra nếu bạn quên `dma_unmap_single()` (hoặc `dma_sync_single_for_cpu()`) sau khi DMA nhận xong dữ liệu từ ngoại vi?
4. Trong quá trình boot, driver của bạn không chạy `probe()`, hoặc bị lỗi do phụ thuộc vào regulator chưa sẵn sàng. Bạn kiểm tra ở đâu trong `/sys` và `/proc`, và cơ chế `-EPROBE_DEFER` hoạt động ra sao?
5. Tại sao đọc thanh ghi MMIO lại phải dùng `readl()`/`writel()` sau `ioremap()` thay vì ép kiểu trực tiếp `(volatile uint32_t *)0x10000000` như khi lập trình STM32?

---

[Trang chính](../../README.md) · [Embedded Linux và BSP](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 06.01](../01-build-kernel/README.md) · [06.03 →](../03-embedded-linux/README.md)
