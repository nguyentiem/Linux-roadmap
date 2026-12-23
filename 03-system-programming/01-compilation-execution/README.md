# 03.01 · Compilation & Execution

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [03.02 →](../02-system-call/README.md)

> Mã đối chiếu **B02**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Thư viện và nạp chương trình (bài [11](../../02-linux-fundamentals/08-package-va-thu-vien/README.md), [16](../02-system-call/README.md)). **Trọng tâm thực hành** · Cross-compile, ELF và ABI.

## Biên dịch thành công sao bo mạch không chạy được?

Compiler mặc định có thể tạo mã cho máy x86 trong khi bo dùng ARM. So trường Machine của `readelf -h ./demo` với kiến trúc đích. Nếu đúng kiến trúc nhưng báo thiếu tệp, xem cả đường dẫn bộ nạp trong `readelf -l ./demo`.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu trọn vẹn vòng đời từ mã nguồn C/C++ đến file thực thi ELF nạp vào RAM, xây dựng hệ thống build chuyên nghiệp (Makefile/CMake), biên dịch chéo (Cross Compilation), hiểu ABI, thư viện tĩnh/động và thành thạo bộ công cụ mổ xẻ binary (`readelf`, `objdump`, `nm`, `ldd`).
> **Liên hệ MCU/FreeRTOS**: Trên MCU bạn quen dùng `arm-none-eabi-gcc` + Linker Script (`.ld`) tạo file `.elf`/`.bin` flash cố định tại địa chỉ `0x08000000`. Trên Linux, Linker tạo file ELF chạy trong **không gian địa chỉ ảo**, có thêm lớp **Dynamic Linker (`ld-linux`)** nạp thư viện `.so` lúc runtime qua cơ chế PIC và PLT/GOT.

---

## Sơ đồ trực quan: Chuỗi biên dịch GCC, Cấu trúc ELF & Dynamic Linking (PLT/GOT)

![Chuỗi biên dịch GCC, Cấu trúc ELF & Dynamic Linking (PLT/GOT)](diagrams/02-compilation-elf-linking.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/02-compilation-elf-linking.drawio.svg`](diagrams/02-compilation-elf-linking.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Hàng trên (4 giai đoạn biên dịch)**: Từ `.c/.h` → `-E` (Preprocessor mở macro/header) → `-S` (Compiler sinh Assembly tối ưu) → `-c` (Assembler tạo `.o`) → **Linker** ghép `.o` + `.a` (copy thẳng mã) + tham chiếu `.so` (ghi vào `NEEDED`).
- **Khối dưới trái (ELF & 4 công cụ soi)**: Mỗi segment ELF có quyền riêng (`.text` R-X, `.data/.bss` RW-). Khi cross-compile, luôn dùng `readelf -d` và `readelf -A` trên máy Host để kiểm tra phụ thuộc `.so` và ABI thay vì `ldd`.
- **Khối dưới phải (PLT/GOT Lazy Binding)**: Lần đầu gọi `printf@PLT`, bảng `GOT` chuyển sang `ld-linux` Resolver để tra địa chỉ thực rồi vá lại `GOT`; từ lần gọi thứ 2 nhảy thẳng vào `libc.so`. Bật Full RELRO (`-Wl,-z,now`) resolve trước lúc chạy để giảm jitter và chống GOT overwrite.

---
## 1. GCC, G++ & 4 Giai đoạn Biên dịch

### Định nghĩa & Cơ chế
**GCC** (GNU Compiler Collection) là bộ driver điều phối 4 bước biến đổi mã nguồn thành binary; **G++** thực chất gọi cùng bộ compiler backend nhưng mặc định xử lý mã nguồn là C++ và tự động link thêm thư viện chuẩn C++ (`-lstdc++`).

```
main.c ──► [1. Preprocessor (cpp)]  ──► main.i  (mở rộng #include, #define, xóa comment)
       ──► [2. Compiler (cc1/cc1plus)] ──► main.s  (tối ưu hóa & sinh Assembly theo kiến trúc CPU)
       ──► [3. Assembler (as)]      ──► main.o  (mã máy relocatable object, địa chỉ chưa cố định)
       ──► [4. Linker (ld)]         ──► a.out   (gộp .o + libs, giải quyết symbol, gán địa chỉ ảo)
```

- **Preprocessor**: Xử lý chỉ thị `#include`, `#define`, `#ifdef` thuần văn bản. Lỗi hay gặp: thiếu header (`-I`), macro mở rộng sai.
- **Compiler**: Phân tích cú pháp, kiểm tra kiểu, tối ưu hóa (`-O0`, `-O2`, `-Os`, `-O3`), sinh mã Assembly. Đây là bước tiêu tốn thời gian build nhất.
- **Assembler**: Dịch Assembly sang mã máy nhị phân trong file Object (`.o`). Các hàm ngoài file (như `printf`) được để trống dưới dạng **Undefined Symbol (`U`)** kèm **Relocation Entry**.
- **Linker**: Ghép các section (`.text`, `.data`, `.bss`) từ nhiều file `.o` và thư viện (`.a`/`.so`), điền địa chỉ thực vào các vị trí relocation, gắn thêm startup code (`crt1.o` gọi `__libc_start_main` rồi mới gọi `main()`).

### Ví dụ minh họa
```bash
# Chạy từng giai đoạn riêng lẻ để quan sát đầu ra
gcc -E main.c -o main.i                 # 1. Preprocessor (xem macro mở rộng thực tế)
gcc -S -O2 main.i -o main.s             # 2. Compiler (soi assembly ARM/x86)
gcc -c main.s -o main.o                 # 3. Assembler (tạo object file)
gcc main.o -o app -lm                   # 4. Linker (link thư viện math libm.so)

# Biên dịch chuẩn an toàn cho phát triển C/C++
gcc -Wall -Wextra -Werror -O2 -g main.c -o app
```

### Ngữ cảnh dùng trong thực tế
- Dùng `gcc -E` để debug những macro chồng chéo phức tạp trong Linux Kernel hoặc driver.
- Dùng `gcc -S -O2` để kiểm tra compiler có tự động vectorize vòng lặp hay loại bỏ đoạn code bị tối ưu quá tay hay không.

### Lưu ý & Bẫy thường gặp
- **Thứ tự cờ link thư viện với GCC/GNU `ld`**: Linker duyệt từ **trái sang phải** để giải quyết undefined symbol. Viết `gcc -lm main.c` có thể báo `undefined reference to 'sin'`; **phải đặt thư viện sau file `.c`/`.o` dùng nó**: `gcc main.c -lm`.
- **Name Mangling C vs C++**: G++ mã hóa tên hàm kèm kiểu tham số (vd `_Z3fooi`) để hỗ trợ function overloading. Khi gọi hàm C từ C++ (hoặc ngược lại), bắt buộc bọc `extern "C" { ... }` trong header để Linker tìm khớp symbol.

---

## 2. Makefile, CMake, Cross Compilation & ABI

### Định nghĩa & Cơ chế
- **Makefile**: Công cụ tự động hóa build dựa trên đồ thị phụ thuộc (`target: prerequisites`) và so sánh **timestamp** file — chỉ biên dịch lại những file `.c` thay đổi (incremental build).
- **CMake**: Meta-build system (sinh ra `Makefile` hoặc `Ninja` build file), quản lý dự án C/C++ đa nền tảng, dễ tách cấu hình host và cross-compile qua **Toolchain File**.
- **Cross Compilation**: Biên dịch trên máy **Host** (thường là `x86_64`) để chạy trên **Target** (vd `arm`, `aarch64`, `riscv64`). Quy ước tên gọi bộ công cụ theo bộ ba *target triplet*: `<arch>-<vendor>-<os>-<abi>-gcc`, ví dụ:
  - `arm-linux-gnueabihf-gcc`: ARM 32-bit, Linux, GNU libc, EABI hard-float.
  - `aarch64-linux-gnu-gcc`: ARM 64-bit (ARMv8), Linux, GNU libc.
  - Quan trọng nhất khi cross-compile là **`--sysroot=/path/to/target/sysroot`**: trỏ compiler/linker tìm header (`/usr/include`) và thư viện (`/usr/lib`) của *target*, tuyệt đối không lấy nhầm của host PC.
- **ABI (Application Binary Interface)**: Hợp đồng ở mức nhị phân giữa các module biên dịch tách biệt (app ↔ thư viện `.so` ↔ kernel), quy định:
  - **Calling Convention**: Tham số truyền qua thanh ghi nào (ARM64: `x0–x7`, x86-64 System V: `rdi, rsi, rdx, rcx, r8, r9`), thanh ghi nào callee phải bảo toàn, giá trị trả về nằm đâu.
  - **Data Types & Struct Alignment/Padding**: Kích thước `long`/`void*` (LP64 vs ILP32), căn chỉnh địa chỉ biến (tránh unaligned access phạt hiệu năng hoặc `SIGBUS` trên ARM cũ).
  - **Floating-point ABI trên ARM 32-bit**:
    - `soft` (`gnueabi`): giả lập dấu phẩy động bằng phần mềm.
    - `softfp`: dùng phần cứng FPU tính toán nhưng truyền tham số qua thanh ghi số nguyên (`r0-r3`).
    - `hard` (`gnueabihf`): dùng FPU và truyền tham số trực tiếp qua thanh ghi FPU (`s0-s15`/`d0-d7`) → nhanh hơn nhưng **không tương thích nhị phân** với `soft`/`softfp`!

### Ví dụ minh họa
**Makefile tối giản hỗ trợ cross-compile**:
```makefile
CROSS_COMPILE ?=
CC      := $(CROSS_COMPILE)gcc
CFLAGS  := -Wall -Wextra -O2 -MMD -MP
SRCS    := main.c sensor.c
OBJS    := $(SRCS:.c=.o)
DEPS    := $(OBJS:.o=.d)
TARGET  := sensor_daemon

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CC) $(LDFLAGS) $^ -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

-include $(DEPS)   # Tự động rebuild khi file .h thay đổi

clean:
	rm -f $(OBJS) $(DEPS) $(TARGET)

.PHONY: all clean
```

**CMake Toolchain File (`arm64-toolchain.cmake`)**:
```cmake
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(CMAKE_SYSROOT /opt/sdk/sysroots/cortexa53-poky-linux)

set(CMAKE_C_COMPILER   aarch64-linux-gnu-gcc)
set(CMAKE_CXX_COMPILER aarch64-linux-gnu-g++)

set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
```
```bash
cmake -B build -DCMAKE_TOOLCHAIN_FILE=arm64-toolchain.cmake
cmake --build build -j$(nproc)
```

### Ngữ cảnh dùng trong thực tế
- SDK xuất từ Yocto (`populate_sdk`) cung cấp sẵn file `environment-setup-*` cài đặt biến `CC`, `CFLAGS`, `--sysroot`, và CMake toolchain để đội ứng dụng build app trùng khớp 100% ABI với rootfs trên board.

### Lưu ý & Bẫy thường gặp
- **Trộn lẫn ABI**: Biên dịch app bằng `arm-linux-gnueabihf` (hard-float) rồi copy lên rootfs build bằng `gnueabi` (soft-float) → chạy báo lỗi đánh lừa `"No such file or directory"` (thực chất là không tìm thấy dynamic loader `/lib/ld-linux-armhf.so.3`).
- **Mất header dependency trong Makefile**: Nếu thiếu `-MMD -MP` và `-include $(DEPS)`, sửa `struct` trong file `.h` không làm rebuild file `.c` → lệch offset bộ nhớ gây bug cực kỳ khó tìm.

---

## 3. Static Library, Shared Library, Static & Dynamic Linking

### Định nghĩa & Cơ chế
- **Static Library (`.a` — Archive)**: Thực chất là một gói nén (`ar`) chứa nhiều file `.o`.
  - **Static Linking**: Linker copy trực tiếp mã máy của các hàm được gọi từ `.a` vào trong binary đích. File binary độc lập, lớn hơn, không phụ thuộc thư viện runtime; sửa bug trong thư viện phải build lại toàn bộ ứng dụng.
- **Shared Library (`.so` — Shared Object)**: Một file ELF đã được link, biên dịch với **`-fPIC` (Position-Independent Code)** để mã máy không chứa địa chỉ tuyệt đối, giúp Kernel nạp một bản copy vật lý duy nhất của `.text` vào RAM và map vào nhiều tiến trình ở các địa chỉ ảo khác nhau.
  - **Dynamic Linking**: Lúc link, Linker chỉ ghi *tên thư viện (`DT_NEEDED`)* và bảng symbol vào binary. Lúc chạy, Dynamic Loader mới nạp `.so`.

**Thứ tự tìm kiếm file `.so` của Dynamic Loader lúc runtime**:
1. `DT_RPATH` nhúng trong ELF (nếu không có `DT_RUNPATH` — cũ, đang dần bị thay thế).
2. Biến môi trường `LD_LIBRARY_PATH` (bị bỏ qua với binary có bit SUID vì lý do bảo mật).
3. `DT_RUNPATH` nhúng trong ELF (hỗ trợ token `$ORIGIN` trỏ về thư mục chứa chính binary!).
4. Cache hệ thống `/etc/ld.so.cache` (tạo từ `/etc/ld.so.conf*` bằng lệnh **`ldconfig`**).
5. Thư mục mặc định `/lib`, `/usr/lib`.

| Tiêu chí | Static Library (`.a`) | Shared Library (`.so`) |
|---|---|---|
| Kích thước binary | Lớn (chứa sẵn code thư viện) | Nhỏ (chỉ chứa tham chiếu) |
| Dùng chung RAM giữa nhiều process | Không | Có (phần code `.text` dùng chung page vật lý) |
| Thời gian khởi động | Nhanh hơn (không cần resolve symbol) | Chậm hơn chút (nạp `.so`, relocation) |
| Cập nhật bản vá bảo mật | Phải rebuild & deploy lại mọi app | Thay đúng file `.so` tương thích ABI |

### Ví dụ minh họa
```bash
# Tạo Static Library
gcc -c math_util.c -o math_util.o
ar rcs libmath_util.a math_util.o
gcc main.c -L. -lmath_util -o app_static

# Tạo Shared Library chuẩn SONAME (quản lý tương thích phiên bản)
gcc -fPIC -c math_util.c -o math_util.o
gcc -shared -Wl,-soname,libmath_util.so.1 math_util.o -o libmath_util.so.1.0
ln -sf libmath_util.so.1.0 libmath_util.so.1
ln -sf libmath_util.so.1   libmath_util.so

# Link kèm RUNPATH tương đối bằng $ORIGIN (chạy không cần LD_LIBRARY_PATH)
gcc main.c -L. -lmath_util -Wl,-rpath,'$ORIGIN/lib' -o app_dyn

# Cập nhật cache thư viện hệ thống sau khi cài .so vào /usr/local/lib
sudo ldconfig
```

### Ngữ cảnh dùng trong thực tế
- Dùng **Static Linking** (đặc biệt với `musl` libc) cho recovery tool, `initramfs`, BusyBox — đảm bảo công cụ cứu hộ luôn chạy được kể cả khi `/lib` hỏng.
- Dùng **Shared Library** với `RUNPATH='$ORIGIN/../lib'` cho các gói phần mềm đóng gói tự chứa trên Embedded Linux để tránh đụng độ phiên bản `.so` của hệ thống.

### Lưu ý & Bẫy thường gặp
- **Link tĩnh `glibc` (`gcc -static`)**: Không khuyến khích với `glibc` vì các hàm như `getaddrinfo()` (DNS) hoặc `getpwnam()` dùng `dlopen()` nạp `libnss_*.so` lúc runtime — nếu cần static binary thuần, hãy dùng **musl libc**.
- Quên chạy `ldconfig` sau khi copy file `.so` mới vào `/usr/lib` hoặc `/usr/local/lib` khiến app báo `error while loading shared libraries: cannot open shared object file`.

---

## 4. ELF Format, Loader, Dynamic Loader, Symbol Table & Memory Layout

### Định nghĩa & Cơ chế
**ELF (Executable and Linkable Format)** là định dạng chuẩn cho file object (`.o`), binary thực thi, shared library (`.so`) và core dump trên Linux. ELF có **2 góc nhìn song song**:
- **Linking View (Section Header Table)**: Dùng bởi Linker & Debugger — chia nhỏ thành `.text` (mã máy), `.rodata` (hằng số), `.data` (biến toàn cục đã khởi tạo), `.bss` (biến toàn cục khởi tạo = 0, *không chiếm dung lượng trên đĩa*), `.symtab`/`.dynsym` (Symbol Table), `.strtab`.
- **Execution View (Program Header Table / Segments)**: Dùng bởi Kernel Loader — gom các section cùng quyền truy cập (`R-X`, `RW-`, `R--`) thành các **Segment (`PT_LOAD`)** để `mmap` nhanh vào RAM.

**Quá trình nạp và thực thi (`execve`)**:
1. **Kernel Loader** đọc ELF Header và Program Headers, map các `PT_LOAD` segment vào Virtual Address Space của tiến trình.
2. Nếu binary là dynamic, Kernel đọc segment **`PT_INTERP`** (vd `/lib/ld-linux-aarch64.so.1`), map **Dynamic Loader (`ld-linux`)** vào RAM và chuyển điều khiển (PC) cho `ld-linux` trước thay vì `main()`.
3. **Dynamic Loader** đệ quy nạp các `.so` trong `DT_NEEDED`, thực hiện relocation, chạy hàm constructor (`__attribute__((constructor))` trong `.init_array`), rồi nhảy vào `_start` → `__libc_start_main()` → `main()`.
4. **PLT (Procedure Linkage Table) & GOT (Global Offset Table) & Lazy Binding**:
   - Mã máy `.text` ở trạng thái Read-Only (`R-X`) nên không thể sửa địa chỉ trực tiếp khi nạp `.so`. Mọi lời gọi hàm ngoài đều nhảy qua stub trong **PLT**, stub này đọc địa chỉ thật từ bảng **GOT** (nằm trong vùng ghi được `RW-`).
   - Với **Lazy Binding**, lần đầu gọi hàm (vd `printf`), ô GOT trỏ ngược về resolver của `ld-linux`. Resolver tìm địa chỉ thật của `printf`, ghi đè vào ô GOT, từ lần gọi thứ 2 trở đi nhảy thẳng vào `printf` không tốn chi phí tìm kiếm.

**Memory Layout của một tiến trình Linux (Virtual Address Space)**:
```
Địa chỉ cao (vd 0x7fff...)
+-------------------------+
| Kernel Space (ẩn EL1)   |
+-------------------------+
| argv, envp              |
| Stack  (mọc xuống ↓)    |  biến cục bộ, return addr
|   ...                   |
| Shared Libs / mmap vùng |  libc.so, ld-linux.so, file mmap
|   ...                   |
| Heap   (mọc lên ↑)      |  malloc(), new (brk/mmap)
+-------------------------+
| .bss   (RW-, zero-init) |  static int buf[1024];
| .data  (RW-, initialized)| int g_cfg = 42;
| .rodata (R--, const)    |  "Hello\n", const arrays
| .text  (R-X, code)      |  mã máy thực thi
+-------------------------+
Địa chỉ thấp (0x0000... bỏ trống trang 0 để bắt NULL dereference)
```

### Ví dụ minh họa
```c
#include <stdio.h>

const int c_val = 10;     /* .rodata */
int g_init = 20;          /* .data   */
int g_zero;               /* .bss    (không chiếm chỗ trong file ELF trên đĩa) */

__attribute__((constructor))
static void on_load(void) {
    /* Chạy trước main() khi binary hoặc .so được nạp */
}
```

### Ngữ cảnh dùng trong thực tế
- Trên thiết bị Embedded nhạy cảm về thời gian thực (**Real-Time**), Lazy Binding gây jitter đột ngột ở lần gọi hàm đầu tiên → build với `-Wl,-z,now` (**BIND_NOW** / Full RELRO) để resolve toàn bộ GOT ngay lúc khởi động và chuyển GOT sang Read-Only (chống tấn công GOT overwrite).
- Khi tối ưu dung lượng Flash, chạy `strip` để gỡ bỏ `.symtab` và debug info (`.debug_*`) trên target, nhưng *giữ lại bản unstripped trên host* để phân tích crash/core dump.

### Lưu ý & Bẫy thường gặp
- **Bẫy biến mảng lớn nằm trên Stack**: Khai báo `uint8_t frame[1024 * 1024];` trong hàm (hoặc trong thread có stack mặc định nhỏ trên musl/uClibc ~128 KB) dễ gây Stack Overflow (`SIGSEGV`). Đẩy lên Heap hoặc `.bss` (static).
- **PIE (Position Independent Executable)**: GCC hiện đại mặc định bật `-fPIE -pie` kết hợp **ASLR** (Address Space Layout Randomization) khiến địa chỉ nạp `.text`/Stack/Heap thay đổi mỗi lần chạy để chống khai thác lỗ hổng.

---

## 5. Công cụ phân tích Binary: `objdump`, `readelf`, `nm`, `ldd`

### Định nghĩa & Cơ chế
| Công cụ | Mục đích chính | Dùng cho Cross-compile? |
|---|---|---|
| **`readelf`** | Đọc trực tiếp cấu trúc ELF (Header, Segments, Sections, `DYNAMIC`, `NEEDED`, `RPATH/RUNPATH`, `INTERP`, Symbols). Không phụ thuộc thư viện BFD | **Tốt nhất** (`readelf` trên host đọc được ELF của mọi kiến trúc!) |
| **`objdump`** | Disassemble mã máy ra Assembly, xem nội dung section/relocation | Phải dùng bản của toolchain đích (vd `aarch64-linux-gnu-objdump`) |
| **`nm`** | Liệt kê Symbol Table của `.o`, `.a`, `.so`, binary (`T`: defined text, `U`: undefined, `D`: data, `B`: bss, `W`: weak, chữ thường = local `static`) | Dùng `nm` hoặc `<cross>-nm` |
| **`ldd`** | In danh sách `.so` sẽ được nạp và đường dẫn thực tế | **KHÔNG DÙNG TRỰC TIẾP** cho cross-compiled binary! |

### Ví dụ minh họa
```bash
# 1. Kiểm tra kiến trúc, ABI (hard-float hay soft-float), dynamic loader (PT_INTERP)
readelf -h -l -A ./app_arm | grep -E "Machine|Flags|interpreter|Tag_ABI_VFP"

# 2. Xem thư viện phụ thuộc (DT_NEEDED) và RPATH/RUNPATH — thay thế an toàn cho ldd!
readelf -d ./app_arm | grep -E "NEEDED|RPATH|RUNPATH|SONAME"

# 3. Tìm xem file .a/.so nào định nghĩa hàm "sensor_init" (T) hay đang gọi thiếu (U)
nm -C --defined-only libsensor.so | grep sensor_init   # -C: giải mã C++ name mangling

# 4. Disassemble hàm kèm mã nguồn C (nếu build với -g)
aarch64-linux-gnu-objdump -d -S --disassemble=main ./app_arm | head -n 40

# 5. Xem kích thước từng vùng nhớ .text / .data / .bss
size ./app_arm
```

### Ngữ cảnh dùng trong thực tế
- Debug lỗi `"not found"` khi copy binary lên board: chạy `readelf -l app | grep interpreter` và `readelf -d app | grep NEEDED` để so sánh từng file `.so` và `ld-linux` với rootfs trên board.
- Debug lỗi `undefined reference` lúc link: dùng `nm -C` soi xem thư viện `.a`/`.so` có export symbol đó không (hay bị đánh dấu `static` / khác `extern "C"` / bị ẩn bởi `-fvisibility=hidden`).

### Lưu ý & Bẫy thường gặp
- **Bẫy kinh điển với `ldd`**:
  1. Trên **cross-compile**, chạy `ldd ./app_arm` trên máy x86 sẽ báo `"not a dynamic executable"` vì `ldd` thực chất là shell script gọi trực tiếp dynamic loader của host để thực thi file đó! Luôn dùng **`readelf -d`** (hoặc `objdump -p`) để xem `NEEDED`.
  2. Về mặt **bảo mật**, không bao giờ chạy `ldd` lên một binary không tin cậy vì `ldd` có thể kích hoạt thực thi mã của binary đó; dùng `readelf -d` an toàn 100% vì chỉ đọc file tĩnh.

---

## Kinh nghiệm nâng cao & Đào sâu
- **Kiểm soát Symbol Visibility trong `.so`**: Mặc định GCC export *tất cả* hàm không phải `static` ra bảng `.dynsym`, làm phình bảng symbol, chậm thời gian nạp và dễ xung đột tên hàm giữa các `.so`. Thực hành chuẩn Senior: biên dịch `.so` với `-fvisibility=hidden` và chỉ gắn `__attribute__((visibility("default")))` cho các API công khai.
- **LTO (Link-Time Optimization — `-flto`) & Dead Code Elimination**: Giống kỹ thuật tối ưu Flash trên MCU, biên dịch kèm `-ffunction-sections -fdata-sections` và link với `-Wl,--gc-sections` giúp Linker cắt bỏ toàn bộ hàm/dữ liệu chết không bao giờ được gọi; `-flto` cho phép tối ưu hóa inline xuyên suốt giữa các file `.c` khác nhau.
- **Soi quá trình Dynamic Linker hoạt động trực tiếp**: Biến môi trường `LD_DEBUG=libs,bindings ./app` in ra chi tiết từng đường dẫn `ld-linux` đã thử tìm file `.so` nào và bind symbol nào — vũ khí tối thượng khi app nạp nhầm phiên bản `.so` cũ.

---

## Tự kiểm tra nhanh
1. Tại sao lệnh `gcc -lm main.c` lại có thể gây lỗi `undefined reference`, trong khi `gcc main.c -lm` biên dịch thành công?
2. Giải thích cơ chế PLT/GOT và Lazy Binding. Tại sao với hệ thống Real-Time Embedded Linux người ta thường tắt Lazy Binding bằng `-Wl,-z,now`?
3. Khi copy một binary vừa cross-compile xong lên board ARM và chạy `./app`, shell báo `-sh: ./app: not found` dù `ls -l ./app` rõ ràng file tồn tại và có quyền `+x`. Nêu 2 nguyên nhân gốc rễ nhất và lệnh `readelf` dùng để kiểm chứng.
4. Phân biệt sự khác nhau giữa `LD_LIBRARY_PATH`, `RPATH`, `RUNPATH` (và `$ORIGIN`), cùng tác dụng của `ldconfig`.
5. Tại sao tuyệt đối không nên dùng `ldd` cho file cross-compile hoặc file không rõ nguồn gốc? Công cụ thay thế chuẩn xác là gì?

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [03.02 →](../02-system-call/README.md)
