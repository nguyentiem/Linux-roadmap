# 03.06 · Memory Management

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.05](../05-ipc/README.md) · [03.07 →](../07-filesystem-file-io/README.md)

> Mã đối chiếu **B06**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Trang nhớ, MMU và lỗi trang (bài [17](../../04-kernel-internals/02-quan-ly-bo-nho/README.md), [32](../../05-debugging-performance/03-cpu-memory-performance/README.md)). **Trọng tâm thực hành** · Quản lý vùng nhớ trong C.

## Hai con trỏ in cùng địa chỉ có dùng chung dữ liệu?

Sau fork, một biến riêng có cùng địa chỉ ảo ở cha và con. Khi con ghi, cơ chế copy-on-write tách trang nếu cần. Đặt biến bằng 4, cho con đổi thành 9 rồi để cha đọc sau waitpid. Cha vẫn thấy 4.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Trên MCU bare-metal/FreeRTOS, con trỏ `0x20001000` trỏ thẳng tới địa chỉ vật lý trên SRAM (cùng lắm có MPU bảo vệ vùng thô). Trên Linux có MMU, mọi process đều sống trong ảo giác rằng mình sở hữu toàn bộ không gian địa chỉ liên tục — phần cứng **MMU** cùng **Kernel** dịch địa chỉ ảo sang RAM vật lý theo từng trang (page). Hiểu sâu cơ chế này là chìa khóa để giải quyết memory leak, tối ưu cache, debug `SIGSEGV`/OOM và viết DMA driver.

---

## Sơ đồ trực quan: MMU Dịch Địa chỉ Ảo (Page Table + TLB) & Memory Layout Tiến trình

![MMU Dịch Địa chỉ Ảo (Page Table + TLB) & Memory Layout Tiến trình](diagrams/06-virtual-memory-mmu-layout.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/06-virtual-memory-mmu-layout.drawio.svg`](diagrams/06-virtual-memory-mmu-layout.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Cột trái (Virtual Address Space)**: Bản đồ chuẩn từ thấp lên cao của một tiến trình: `0x0` (unmapped bắt lỗi `NULL`) → `.text` → `.data/.bss` → **Heap** (tăng lên qua `brk`) ↔ **mmap** (thư viện `.so`, `malloc` lớn) ↔ **Stack** (giảm xuống) → vùng Kernel bảo vệ.
- **Góc trên phải (MMU + TLB + Page Fault)**: CPU phát địa chỉ ảo → tra nhanh **TLB** (~1 ns); nếu miss mới đi qua **Multi-level Page Table** (`TTBR0/CR3`). Nếu PTE chưa hợp lệ sẽ kích hoạt **Page Fault** (Minor: cấp RAM ngay; Major: đọc từ đĩa/swap cực chậm; Invalid: gửi `SIGSEGV`).
- **Góc dưới phải (Hiệu năng & Kernel)**: Phân biệt Fragmentation, tránh **False Sharing** trên Cache Line 64B (`alignas(64)`), và cách Kernel cấp phát bằng **Buddy Allocator** (theo trang) + **SLUB** (theo object nhỏ).

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. Virtual Memory, MMU, Page Table, Paging và TLB

### Định nghĩa & Cơ chế
- **Physical Memory**: RAM thật (DRAM) đánh địa chỉ vật lý do kernel quản lý trực tiếp; user process không bao giờ truy cập trực tiếp địa chỉ vật lý.
- **Virtual Address Space (VAS)**: Không gian địa chỉ ảo riêng biệt của mỗi process (32-bit: thường 3GB user / 1GB kernel; 64-bit ARM64/x86_64: 48-bit virtual address → 128TB/256TB user space). Nhờ đó hai process có thể cùng truy cập địa chỉ ảo `0x55a01234` nhưng ánh xạ tới hai trang vật lý hoàn toàn khác nhau.
- **Paging**: Chia bộ nhớ thành các đơn vị cố định gọi là **Page** (chuẩn 4 KB; hỗ trợ HugePage 2 MB / 1 GB để giảm số mục bảng trang).
- **MMU (Memory Management Unit)**: Khối phần cứng trong CPU làm nhiệm vụ dịch `Virtual Address (VA) → Physical Address (PA)` và kiểm tra quyền (`R/W/X`, User/Supervisor) trên mọi lệnh load/store/fetch.
- **Multi-Level Page Table**: Thay vì 1 mảng khổng lồ tốn hàng GB RAM cho bảng dịch, Linux dùng cây bảng trang 4–5 tầng (`PGD → P4D → PUD → PMD → PTE`). Những vùng địa chỉ ảo chưa dùng không cần cấp phát nhánh con. Thanh ghi phần cứng (`CR3` trên x86, `TTBR0_EL1` trên ARM64) trỏ đến gốc bảng trang của process hiện tại và được nạp lại khi context switch giữa các process khác nhau.
- **TLB (Translation Lookaside Buffer)**: Bộ nhớ cache siêu nhanh bên trong MMU lưu các cặp dịch `VA → PA` gần nhất. Nếu **TLB hit** (tỷ lệ >99%), dịch địa chỉ tốn ~1 chu kỳ; nếu **TLB miss**, phần cứng thực hiện **Page Table Walk** đọc RAM nhiều lần (rất chậm).
  - **TLB Shootdown**: Trên hệ thống đa nhân (SMP), khi 1 core thay đổi/gỡ bỏ mapping (`munmap`, `mprotect`), nó phải gửi ngắt liên nhân **IPI (Inter-Processor Interrupt)** bắt các core khác đang chạy cùng process phải xóa (flush/invalidate) mục TLB cũ. TLB shootdown quá dày gây nghẽn hiệu năng nghiêm trọng trên SMP.

```
Virtual Address (48-bit, 4KB page):
+--------+--------+--------+--------+-------------+
| PGD(9) | PUD(9) | PMD(9) | PTE(9) | Offset (12) |
+--------+--------+--------+--------+-------------+
    |        |        |        |           |
    +--- Page Table Walk (nếu TLB miss) ---+--> Physical Page Frame + Offset
```

### Ví dụ minh họa
```bash
# Kiểm tra kích thước page, thông tin TLB / HugePages trên Linux
getconf PAGESIZE                    # Thường là 4096
cat /proc/meminfo | grep -i huge
perf stat -e dTLB-loads,dTLB-load-misses,iTLB-load-misses ./my_app
```

### Ngữ cảnh dùng trong thực tế
- **Cách ly lỗi**: Một process dereference `NULL` chỉ chết mình nó, không kéo sập kernel hay daemon mạng khác (khác hoàn toàn MCU không có MMU).
- **ASID (ARM64) / PCID (x86)**: Phần cứng gắn ID cho từng process trong TLB để tránh xóa sạch toàn bộ TLB mỗi lần context switch.

### Lưu ý & Bẫy thường gặp
- **Context switch giữa 2 thread cùng process rẻ hơn 2 process khác nhau**: Hai thread dùng chung Page Table (`mm_struct`) nên **không phải đổi `CR3`/`TTBR0`** và không làm lạnh TLB.

---

## 2. Page Fault, Demand Paging, Copy-on-Write, Swap và OOM Killer

### Định nghĩa & Cơ chế
- **Page Fault**: Exception do MMU phát ra khi CPU truy cập một địa chỉ ảo mà PTE chưa hợp lệ hoặc vi phạm quyền. Kernel xử lý trong `do_page_fault()` chia thành 3 loại:
  1. **Minor (Soft) Page Fault**: Trang vật lý đã có sẵn trong RAM (hoặc cần cấp phát 1 zero-page mới), chỉ cần cập nhật PTE — không tốn I/O đĩa (tốn vài µs).
  2. **Major (Hard) Page Fault**: Dữ liệu nằm trên đĩa/flash (file `mmap`, binary, swap) → kernel phải đọc I/O đĩa (tốn hàng ms, cực kỳ kỵ trong hệ thống Real-time!).
  3. **Invalid Page Fault**: Địa chỉ không thuộc bất kỳ VMA hợp lệ nào hoặc ghi vào vùng chỉ đọc (`PROT_READ`) → kernel gửi tín hiệu **`SIGSEGV`** (Segmentation Fault).
- **Demand Paging (Lazy Allocation)**: Khi gọi `malloc()` hoặc `mmap()` xin 100 MB, kernel chỉ ghi nhận vùng địa chỉ ảo (**VMA**), **chưa cấp phát RAM vật lý ngay**. Chỉ khi chương trình thực sự chạm vào từng page 4KB thì Minor Page Fault mới nổ ra để gắn RAM thật.
- **Copy-on-Write (CoW)**: Sau `fork()`, tiến trình cha và con dùng chung các trang vật lý nhưng PTE đều bị đánh dấu **Read-Only**. Khi một bên ghi vào trang bất kỳ, Page Fault kích hoạt: kernel mới copy riêng 1 trang 4KB cho bên ghi và bật lại quyền Write. Giúp `fork()` + `exec()` cực nhanh và tiết kiệm RAM.
- **Swap**: Đẩy các trang RAM ít dùng (anonymous pages) ra phân vùng đĩa hoặc file để nhường RAM. Trên Embedded Linux, **tránh swap lên Flash (eMMC/NAND)** vì chậm và giết tuổi thọ flash — thay vào đó thường tắt swap hoặc dùng **zram** (nén trang ngay trên RAM).
- **Overcommit & OOM Killer**:
  - Linux mặc định cho phép **Memory Overcommit** (`/proc/sys/vm/overcommit_memory = 0` heuristic, `1` luôn cho phép, `2` cấm vượt `Swap + RAM * overcommit_ratio`): `malloc()` có thể trả về con trỏ khác `NULL` dù RAM vật lý không đủ, vì tin rằng app không dùng hết ngay.
  - Khi tổng RAM thực dùng cạn kiệt, **OOM (Out-Of-Memory) Killer** kích hoạt, tính điểm `oom_score` cho từng process và gửi `SIGKILL` giết process "xấu nhất" để cứu kernel. Có thể bảo vệ daemon quan trọng bằng `/proc/<pid>/oom_score_adj` từ `-1000` (bất tử với OOM) đến `+1000` (ưu tiên giết đầu tiên).

### Ví dụ minh họa
```bash
# Bảo vệ watchdog/networking daemon khỏi OOM Killer
echo -1000 > /proc/$(pidof net_daemon)/oom_score_adj

# Xem số lần Minor/Major Page Fault của một tiến trình
ps -o pid,min_flt,maj_flt,rss,vsz,comm -p $(pidof net_daemon)
```
```c
/* Tránh Page Fault giữa lúc chạy Real-time: khóa toàn bộ trang vào RAM */
#include <sys/mman.h>
mlockall(MCL_CURRENT | MCL_FUTURE); /* Pre-fault stack/heap trước vòng lặp RT */
```

### Ngữ cảnh dùng trong thực tế
- **Embedded Real-time / Audio / Motor Control**: Demand paging gây latency spike bất ngờ hàng trăm µs. Luôn gọi `mlockall()` và pre-touch buffer lúc khởi động.
- **Chống OOM sập thiết bị**: Cấu hình `OOMScoreAdjust=-900` trong systemd unit cho dịch vụ thiết yếu (SSH, watchdog, OTA client) để thiết bị không bao giờ mất khả năng cứu hộ từ xa.

### Lưu ý & Bẫy thường gặp
- **Bẫy kiểm tra `if (!malloc(big_size))`**: Với `overcommit_memory=0`, `malloc()` thành công nhưng tiến trình bị OOM Killer bắn `SIGKILL` khi bắt đầu ghi dữ liệu vào mảng!
- **RSS vs VSZ**: `VSZ` (Virtual Size) có thể hàng trăm MB do thư viện share và demand paging, nhưng bộ nhớ RAM thật chiếm dụng nằm ở **`RSS` (Resident Set Size)** — chính xác hơn là **`PSS` (Proportional Set Size)** trong `/proc/<pid>/smaps_rollup` khi tính chia đều thư viện dùng chung.

---

</details>

## 3. Process Memory Layout: Text, Data, BSS, Heap và Stack

### Định nghĩa & Cơ chế
Mỗi tiến trình Linux có bố cục không gian địa chỉ ảo tiêu chuẩn (từ địa chỉ thấp lên cao; trên hệ thống bật ASLR các base address sẽ được dịch ngẫu nhiên để chống tấn công):

```
High Address  0xFFFF_FFFF_FFFF_FFFF
              +---------------------------+
              |       Kernel Space        |  (Không truy cập được từ User Mode)
              +---------------------------+  ~0x0000_7FFF_FFFF_FFFF (64-bit)
              |  argv, envp, auxv         |
              |  Stack  (↓ phát triển xuống)  [RW, mặc định ~8MB, ulimit -s]
              |            ...            |
              |  mmap Region (↑↓)         |  Shared libs (.so), mmap(), shm,
              |                           |  malloc lớn (>= mmap threshold)
              |            ...            |
              |  Heap   (↑ phát triển lên)|  brk()/sbrk(), malloc nhỏ
              +---------------------------+
              |  .bss   (RW, zero-init)   |  Biến global/static chưa khởi tạo hoặc = 0
              |  .data  (RW, initialized) |  Biến global/static có giá trị != 0
              |  .rodata (R)              |  Chuỗi hằng, biến const
              |  .text  (RX, shared)      |  Mã máy thực thi (Read-Only + Exec)
Low Address   +---------------------------+  0x0000_0000_0000_0000 (Unmapped NULL guard)
```

- **`.text`**: Mã lệnh biên dịch, quyền `r-x`. Nhiều tiến trình chạy cùng binary sẽ **chia sẻ chung** các trang vật lý `.text`.
- **`.data`**: Biến toàn cục/static có giá trị khởi tạo khác 0 (`int x = 5;`), chiếm dung lượng thật trong file ELF.
- **`.bss`**: Biến toàn cục/static chưa khởi tạo hoặc bằng 0 (`static char buf[65536];`). **Không chiếm dung lượng trên file ELF** (chỉ ghi kích thước trong header), khi chạy kernel map tới trang zero theo Demand Paging.
- **Heap**: Vùng cấp phát động tăng từ thấp lên cao qua `brk()`/`sbrk()`.
- **Stack**: Lưu stack frame (biến cục bộ, địa chỉ trả về, thanh ghi lưu tạm), tăng từ cao xuống thấp. Mỗi thread trong process có một stack riêng (nằm trong vùng `mmap`).

### Ví dụ minh họa
```bash
# Quan sát kích thước Text / Data / BSS của file thực thi và bản đồ VA lúc chạy
size ./my_app
cat /proc/self/maps
```

### Ngữ cảnh dùng trong thực tế
- Kiểm tra `/proc/<pid>/maps` để xác định một địa chỉ crash thuộc stack, heap hay thư viện `.so` nào; phân tích dung lượng ROM/flash (`.text` + `.data`) vs RAM (`.data` + `.bss` + heap + stack).

### Lưu ý & Bẫy thường gặp
- **Stack overflow trong thread**: Stack của thread tạo bởi `pthread_create()` trên musl libc (Alpine/OpenWrt) mặc định rất nhỏ (chỉ **128 KB**, khác glibc 8 MB) — khai báo mảng lớn trên stack (`char buf[200000]`) sẽ gây `SIGSEGV` ngay lập tức!

---

## 4. `malloc()`, `calloc()`, `realloc()`, `free()`, `brk()` và `sbrk()`

### Định nghĩa & Cơ chế
- **`brk()` / `sbrk()`**: System call nguyên thủy dịch chuyển **program break** (đỉnh của vùng Heap). Tốn syscall nên ứng dụng không gọi trực tiếp mà đi qua allocator của libc.
- **Cơ chế glibc `ptmalloc2`**:
  - Quản lý vùng nhớ bằng các **Arena** (main arena dùng `brk()`, thread arenas dùng `mmap()` để giảm tranh chấp lock đa luồng), chia thành các **Chunk** (có header 8–16 byte lưu kích thước & cờ trạng thái) và quản lý chunk đã giải phóng trong các danh sách **Bins** (`tcache` per-thread không lock, `fastbins`, `unsorted`, `small`, `large`).
  - **Mmap Threshold**: Yêu cầu cấp phát nhỏ (`< 128 KB` mặc định, tự điều chỉnh động) lấy từ Heap qua `brk()`. Yêu cầu lớn (`>= M_MMAP_THRESHOLD`) gọi trực tiếp `mmap(MAP_ANONYMOUS)` để khi `free()` có thể trả RAM ngay lập tức về OS bằng `munmap()`.
- **Hàm tiêu chuẩn**:
  - `malloc(sz)`: Cấp phát `sz` byte, nội dung **rác (uninitialized)**.
  - `calloc(n, sz)`: Cấp phát `n * sz` byte (có kiểm tra tràn số `n * sz`) và **điền 0** (nếu lấy từ `mmap` mới thì kernel đã cấp zero-page sẵn, không cần `memset`!).
  - `realloc(ptr, new_sz)`: Co giãn vùng nhớ; có thể mở rộng tại chỗ hoặc cấp phát mới + copy + giải phóng vùng cũ.
  - `free(ptr)`: Trả chunk về bins của allocator (thường **chưa trả ngay về OS** nếu không nằm ở đỉnh heap hoặc không phải vùng `mmap`).

### Ví dụ minh họa
```c
/* Pattern realloc an toàn: KHÔNG ghi đè trực tiếp con trỏ gốc! */
char *tmp = realloc(buf, new_cap);
if (!tmp) {
    /* buf cũ vẫn hợp lệ, không bị leak */
    free(buf);
    return -1;
}
buf = tmp;
```

### Ngữ cảnh dùng trong thực tế
- **Embedded Linux đa luồng bị "phình" VSZ**: `ptmalloc` tạo tối đa `8 * CPU_cores` arena (mỗi arena reserve 64MB VA trên 64-bit). Đặt biến môi trường `MALLOC_ARENA_MAX=2` hoặc gọi `mallopt(M_ARENA_MAX, 2)` giúp giảm mạnh tiêu thụ RAM và phân mảnh.

### Lưu ý & Bẫy thường gặp
- **`free()` xong nhưng `top` thấy RSS không giảm**: Rất phổ biến! Nếu có 1 chunk nhỏ vẫn đang sống nằm ở đỉnh Heap, `ptmalloc` không thể hạ `brk()` trả RAM cho kernel. Có thể gọi `malloc_trim(0)` hoặc chuyển sang **jemalloc / musl mallocng** cho daemon chạy dài ngày.
- **Double-free & Use-After-Free (UAF)**: Làm hỏng metadata của bin dẫn đến crash muộn ở chỗ không liên quan hoặc lỗ hổng bảo mật thực thi mã từ xa.

---

## 5. `mmap()`, `munmap()` và `mprotect()`

### Định nghĩa & Cơ chế
- **`mmap(addr, length, prot, flags, fd, offset)`**: Tạo một vùng ánh xạ (VMA) mới trong Virtual Address Space của process.
  - **File-backed vs Anonymous**:
    - File-backed (`fd >= 0`): Ánh xạ nội dung file (hoặc thiết bị như `/dev/fb0`, `/dev/mem`, `/dev/video0`) vào không gian địa chỉ.
    - Anonymous (`MAP_ANONYMOUS`, `fd = -1`): Vùng RAM thuần điền 0, dùng làm backing cho allocator lớn, stack thread, hoặc shared memory giữa cha-con.
  - **`MAP_SHARED` vs `MAP_PRIVATE`**:
    - `MAP_SHARED`: Mọi thay đổi thấy được bởi process khác map cùng đối tượng và được ghi ngược xuống file gốc.
    - `MAP_PRIVATE`: Áp dụng **Copy-on-Write** — đọc từ file gốc, nhưng khi ghi sẽ tạo bản sao riêng tư trong RAM, **không làm thay đổi file gốc** (cơ chế nạp segment `.data` của file ELF/`.so`).
- **`munmap(addr, length)`**: Hủy ánh xạ vùng nhớ (căn theo bội số page size 4KB) và giải phóng PTE (kích hoạt TLB shootdown nếu đa luồng).
- **`mprotect(addr, length, prot)`**: Thay đổi quyền truy cập (`PROT_NONE`, `PROT_READ`, `PROT_WRITE`, `PROT_EXEC`) trên vùng đã map theo ranh giới page.

### Ví dụ minh họa
```c
/* Tạo Guard Page bằng mprotect(PROT_NONE) để bắt tràn bộ đệm ngay tại chỗ */
#include <sys/mman.h>
#include <unistd.h>

size_t pg = (size_t)sysconf(_SC_PAGESIZE);
char *mem = mmap(NULL, 2 * pg, PROT_READ | PROT_WRITE,
                 MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
mprotect(mem + pg, pg, PROT_NONE); /* Chạm byte vượt 1 page -> SIGSEGV ngay! */
/* ... sử dụng mem[0..pg-1] ... */
munmap(mem, 2 * pg);
```

### Ngữ cảnh dùng trong thực tế
- **Truy cập phần cứng từ userspace (UIO / Framebuffer / V4L2)**: Driver cài `mmap()` để user truy cập buffer DMA hoặc thanh ghi MMIO không cần `read`/`write` copy.
- **W^X (Write XOR Execute)**: JIT compiler (V8, eBPF) tạo vùng `PROT_READ|PROT_WRITE` để sinh mã máy, sau đó chuyển sang `PROT_READ|PROT_EXEC` bằng `mprotect()` để bảo mật.

### Lưu ý & Bẫy thường gặp
- `offset` trong `mmap()` **bắt buộc là bội số của `PAGE_SIZE` (4096)**, nếu không sẽ lỗi `EINVAL`.
- Luôn kiểm tra lỗi bằng `ptr == MAP_FAILED` (`(void *)-1`), **KHÔNG kiểm tra `ptr == NULL`**!

---

## 6. Fragmentation, Alignment, Memory Leak và Cache Coherency

### Định nghĩa & Cơ chế
- **Memory Fragmentation (Phân mảnh)**:
  - *Internal Fragmentation*: Cấp phát khối lớn hơn nhu cầu thực (ví dụ xin 100 byte nhưng cấp 1 page 4KB, hoặc padding trong struct/slab) → lãng phí bên trong khối đã cấp.
  - *External Fragmentation*: Tổng RAM trống còn nhiều nhưng bị xé lẻ thành nhiều mảnh nhỏ không liền kề → không thể đáp ứng yêu cầu cấp phát khối liên tục lớn (rất chí mạng cho **DMA buffer** vật lý).
- **Alignment (Căn chỉnh bộ nhớ)**:
  - CPU truy cập kiểu $N$-byte nhanh nhất (hoặc bắt buộc trên một số kiến trúc ARM cũ, nếu không gây `SIGBUS` alignment fault) tại địa chỉ chia hết cho $N$. Compiler tự chèn **struct padding** để căn chỉnh các trường.
  - **Cache Line Alignment**: Kích thước 1 cache line thường là **64 byte** (x86_64, ARM Cortex-A). Sắp xếp trường struct từ lớn đến nhỏ giảm kích thước struct và tăng mật độ cache.
- **Memory Leak**: Cấp phát bộ nhớ (hoặc `mmap`) nhưng làm mất con trỏ/quên `free()` khiến RSS tăng dần theo thời gian cho đến khi dính OOM Killer.
- **Cache Coherency (Tính nhất quán Cache)**:
  - *SMP Cache Coherency*: Các nhân CPU có L1/L2 cache riêng, đồng bộ tự động bằng phần cứng (giao thức **MESI/MOESI**).
  - *False Sharing*: Hai thread trên 2 core ghi vào **2 biến độc lập nhưng vô tình nằm chung một Cache Line 64 byte** → cache line bị ping-pong invalidate liên tục giữa các core, làm hiệu năng tụt giảm 5–10 lần! Khắc phục bằng `alignas(64)` (C11/C++11).
  - *DMA Coherency*: Trên nhiều SoC ARM nhúng, bộ điều khiển DMA truy cập **trực tiếp DRAM bỏ qua CPU cache** (non-coherent DMA). Trước khi DMA đọc từ RAM, CPU phải **Cache Clean (Flush)**; trước khi CPU đọc dữ liệu DMA vừa ghi vào RAM, CPU phải **Cache Invalidate**. Nếu quên → đọc phải dữ liệu cũ (stale data) hoặc ghi đè hỏng buffer DMA!

### Ví dụ minh họa
```c
#include <stdalign.h>
#include <stdint.h>

/* Tránh False Sharing giữa 2 counter cập nhật bởi 2 thread khác core */
struct WorkerCounters {
    alignas(64) uint64_t rx_packets;
    alignas(64) uint64_t tx_packets;
};

/* Tối ưu Struct Padding: Bad = 24 bytes, Good = 16 bytes */
struct Bad  { uint8_t a; uint64_t b; uint8_t c; }; /* 1 + 7pad + 8 + 1 + 7pad = 24 */
struct Good { uint64_t b; uint8_t a; uint8_t c; }; /* 8 + 1 + 1 + 6pad = 16 */
```

### Ngữ cảnh dùng trong thực tế
- **Packet Processing / Telemetry**: Đặt bộ đếm per-core căn chỉnh 64B (`__cacheline_aligned`) để đạt hàng triệu gói tin/giây.
- **Driver Ethernet/SPI DMA**: Dùng Linux DMA API (`dma_alloc_coherent()` hoặc `dma_map_single()` + `dma_sync_single_for_cpu/device()`) thay vì tự quản lý cache bằng tay.

### Lưu ý & Bẫy thường gặp
- **Bẫy Cache Line & DMA buffer**: Không bao giờ nhúng 1 DMA buffer nhỏ nằm chung cache line 64B với biến khác của CPU; khi invalidate cache line để đọc DMA, biến bên cạnh có thể bị mất dữ liệu vừa ghi!

---

## 7. Kernel Memory Allocators: Buddy Allocator, SLAB và SLUB

### Định nghĩa & Cơ chế
Bên trong Linux Kernel, việc cấp phát RAM vật lý chia thành 2 tầng phối hợp chặt chẽ:

```
[ Hardware RAM ]
       |
  [ Buddy Allocator ]  --> Quản lý trang liên tục kích thước 2^order pages (4KB..4MB)
       |                   (alloc_pages / __get_free_pages)
       v
  [ SLAB / SLUB ]      --> Chia nhỏ page thành object kích thước nhỏ (8B..8KB)
                           (kmalloc, kmem_cache_alloc: task_struct, inode, sk_buff...)
```

- **Buddy Allocator**:
  - Quản lý các khối trang vật lý liên tục theo lũy thừa bậc 2: `order 0` (1 page = 4KB), `order 1` (8KB), ..., `order 10` (4MB).
  - Khi cần khối nhỏ, tách khối lớn thành 2 nửa "anh em" (**buddies**). Khi giải phóng, nếu buddy kề cạnh cũng đang trống thì tự động **gộp (coalesce)** ngược lên bậc cao hơn → chống **external fragmentation** rất hiệu quả.
  - Phục vụ trực tiếp yêu cầu cấp phát nguyên trang (DMA liên tục, page table, backing cho SLUB).
- **SLAB Allocator (Cổ điển)**:
  - Giải quyết **internal fragmentation** của Buddy (xin 64 byte không thể cấp nguyên 4KB) và tăng tốc cấp phát các đối tượng kernel lặp đi lặp lại (`task_struct`, `dentry`, `sk_buff`) bằng cách giữ sẵn các đối tượng trong cache theo từng loại.
  - Nhược điểm: nhiều tầng queue (per-CPU + per-node) và metadata phức tạp, tốn RAM trên hệ thống nhiều core hoặc thiết bị nhúng RAM nhỏ.
- **SLUB Allocator (Mặc định trên Linux hiện đại)**:
  - Thiết kế đơn giản hóa triệt để từ SLAB: bỏ các mảng queue phức tạp, quản lý trực tiếp danh sách liên kết freelist ngay trong các object trống trên page, giữ 1 slab đang hoạt động mỗi CPU (**per-CPU partial/active slab**), hỗ trợ hợp nhất các cache cùng kích thước (**slab merging**).
  - Tốn ít RAM metadata hơn, tốc độ nhanh hơn và tích hợp công cụ debug (`slub_debug=FZP` phát hiện redzone/use-after-free trong kernel).
  - *(Lưu ý phụ: `kmalloc()` lấy từ SLUB đảm bảo **liên tục vật lý** và **liên tục ảo**; còn `vmalloc()` ghép các page rời rạc từ Buddy thành vùng **chỉ liên tục ảo**, không dùng trực tiếp cho DMA thông thường).*

### Ví dụ minh họa
```bash
# Quan sát mức phân mảnh Buddy Allocator (số khối trống theo từng order 0..10)
cat /proc/buddyinfo

# Theo dõi các object cache của SLUB trong thời gian thực (tìm kernel memory leak)
slabtop -o | head -n 20
cat /proc/slabinfo | grep -E "dentry|inode_cache|kmalloc-64"
```

### Ngữ cảnh dùng trong thực tế
- **CMA (Contiguous Memory Allocator)**: Trên Embedded SoC cần DMA buffer hàng chục MB cho camera/codec mà Buddy (`max order` ~4MB) không đáp ứng được → kernel dành sẵn vùng CMA (cho phép dùng làm trang di chuyển được khi rảnh, và migrate ra chỗ khác khi driver cần khối vật lý lớn liên tục).
- **Truy vết Kernel Leak**: Nếu `SUnreclaim` trong `/proc/meminfo` tăng liên tục sau nhiều ngày chạy, dùng `slabtop` hoặc `kmemleak` xác định ngay slab cache nào bị rò rỉ (ví dụ quên `kfree_skb()` trong network driver).

### Lưu ý & Bẫy thường gặp
- **Cấp phát trong Interrupt Context**: Trong ISR/SoftIRQ tuyệt đối không được ngủ → phải dùng cờ `GFP_ATOMIC` thay vì `GFP_KERNEL` khi gọi `kmalloc()`, và luôn kiểm tra trả về `NULL` vì pool `GFP_ATOMIC` rất hạn chế.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Chẩn đoán Memory Leak trên thiết bị Embedded không có Valgrind**:
   - Dùng **AddressSanitizer + LeakSanitizer** (`-fsanitize=address -g`) trong giai đoạn test PC/board có dư RAM (~2x RAM).
   - Trên board production ít RAM: theo dõi `/proc/<pid>/smaps_rollup` (`Anonymous` tăng đều = leak heap/mmap; `Rss` tăng nhưng `Anonymous` đứng yên = page cache/file mmap), dùng **eBPF `memleak`** (bcc/bpftrace) gắn trace vào `malloc`/`free` trực tiếp không cần compile lại.
2. **Tinh chỉnh bộ nhớ cho hệ thống nhúng ít RAM (128MB–512MB)**:
   - Theo dõi `MemAvailable` trong `/proc/meminfo` (đừng hoang mang khi thấy `MemFree` thấp vì Linux chủ động dùng RAM trống làm Page Cache).
   - Bật **zram** nếu cần chống OOM tạm thời; đặt `vm.min_free_kbytes` đủ lớn để tránh fail cấp phát `GFP_ATOMIC` cho driver mạng khi tải cao.
3. **Transparent Huge Pages (THP)**: Mặc dù giảm TLB miss cho database lớn, THP có thể gây **latency spike** (hàng chục ms) khi kernel thực hiện memory compaction — trên hệ thống Embedded Real-time thường nên tắt (`echo never > /sys/kernel/mm/transparent_hugepage/enabled`).

---

## Tự kiểm tra nhanh

1. Vì sao hai tiến trình có thể truy cập cùng một địa chỉ ảo `0x40001000` mà đọc ra dữ liệu khác nhau? Điều gì xảy ra với TLB khi chuyển ngữ cảnh giữa 2 tiến trình so với 2 luồng cùng tiến trình?
2. Phân biệt **Minor Page Fault**, **Major Page Fault** và **Invalid Page Fault**. Cơ chế nào giúp một ứng dụng Real-time tránh bị Page Fault đột ngột giữa vòng lặp điều khiển?
3. Tại sao sau khi gọi `free()` cho hàng nghìn khối nhỏ, chỉ số `RSS` của tiến trình trong `top` thường không giảm ngay lập tức?
4. Giải thích hiện tượng **False Sharing** trên hệ thống đa nhân và lỗi **DMA Cache Coherency** trên SoC ARM nhúng; nêu cách khắc phục tương ứng.
5. Vì sao Linux Kernel cần cả **Buddy Allocator** lẫn **SLUB**, thay vì chỉ dùng một bộ cấp phát duy nhất?

---

[Trang chính](../../README.md) · [Lập trình hệ thống](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 03.05](../05-ipc/README.md) · [03.07 →](../07-filesystem-file-io/README.md)
