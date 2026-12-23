# 05.02 · Debugging & Performance

[Trang chính](../../README.md) · [Gỡ lỗi và hiệu năng](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 05.01](../01-phuong-phap-hieu-nang/README.md) · [05.03 →](../03-cpu-memory-performance/README.md)

> Mã đối chiếu **B15**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Đo hiệu năng và backtrace (bài [31](../01-phuong-phap-hieu-nang/README.md), [32](../03-cpu-memory-performance/README.md), [34](../05-debug-tracing-crash/README.md)). **Trọng tâm thực hành** · Tìm lỗi bộ nhớ với sanitizer.

## Sao chỉ thỉnh thoảng mới lỗi sau free?

Vùng nhớ đã trả có thể chưa bị dùng lại ngay. Ví dụ hàng đợi chỉ giữ con trỏ nhưng producer đã free trước khi consumer đọc. Chạy bản lab có ASan và so vị trí giải phóng với lần đọc để xác định ai phải giữ dữ liệu.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Nắm vững bộ công cụ chẩn đoán lỗi (crash, memory corruption, race condition, syscall) và phân tích hiệu năng/độ trễ trên hệ thống Linux & Embedded Linux. Khác với MCU chỉ cần cắm JTAG/SWD đặt breakpoint dừng cả CPU, trên Linux hệ thống chạy hàng chục tiến trình đa luồng kèm bộ nhớ ảo và kernel — cần kết hợp nhuần nhuyễn **remote debugger**, **post-mortem analysis**, **sanitizers**, **kernel/userspace tracer** và **quan sát trực tiếp `/proc`**.

---

## Sơ đồ trực quan: Bản đồ Công cụ Debug & Profiling theo Triệu chứng và Quy trình Triage 60 giây

![Bản đồ Công cụ Debug & Profiling theo Triệu chứng và Quy trình Triage 60 giây](diagrams/15-debug-perf-methodology.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/15-debug-perf-methodology.drawio.svg`](diagrams/15-debug-perf-methodology.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **4 cột triệu chứng (Trên)**: Ánh xạ thẳng từ loại lỗi vào đúng công cụ: *Crash/Logic* (`gdbserver`, Core Dump, `decode_stacktrace.sh`, `strace`) · *Memory/Race* (ASan, TSan, Valgrind, `/proc/PID/smaps`) · *CPU/Off-CPU* (`perf`, `bpftrace`/`offcputime`, `vmstat`/`iostat`, PSI) · *RT Latency* (`cyclictest`, `hwlatdetect`, `ftrace`).
- **Thanh quy trình 5 bước (Dưới)**: Luôn đi từ trên xuống (Top-Down): đọc `dmesg`/`journalctl` → khoanh nút cổ chai bằng `vmstat`/`top`/`iostat` → soi `/proc/PID/*` → trace bằng `perf`/`eBPF`/`ftrace` → tái hiện và xác minh lại bằng con số đo trước/sau.

---
## 1. GDB, GDB Server, Core Dump, `strace` & `ltrace`

### Định nghĩa & Cơ chế
- **GDB & GDB Server (Remote Cross-Debugging)**:
  Trên board nhúng, RAM và Flash hạn chế nên ta tách đôi:
  - **Target (ARM/RISC-V)**: chạy `gdbserver` siêu nhẹ (~400 KB) bám vào tiến trình qua `ptrace`, thực thi lệnh điều khiển thanh ghi/breakpoint trên CPU đích; binary trên target có thể đã `strip` để tiết kiệm Flash.
  - **Host (x86_64)**: chạy **`gdb-multiarch`** (hoặc `aarch64-linux-gnu-gdb`), nạp file binary **còn nguyên debug symbols (`-g`, định dạng DWARF)** và chỉ định **`set sysroot`** trỏ tới bản sao thư viện (`.so`) của target để giải mã backtrace xuyên qua `libc`/`libpthread`.
- **Core Dump (Post-Mortem Debug)**:
  Ảnh chụp toàn bộ bộ nhớ, thanh ghi và stack của tiến trình ngay tại thời điểm crash (SIGSEGV, SIGABRT, SIGBUS).
  - Bật giới hạn kích thước: `ulimit -c unlimited` (hoặc `LimitCORE=infinity` trong systemd unit).
  - Quy định nơi lưu & đặt tên: `/proc/sys/kernel/core_pattern` (ví dụ `/var/crash/core.%e.%p.%t` hoặc pipe thẳng vào chương trình nén/lưu `|/usr/bin/gzip > ...`).
  - Phân tích ngoại tuyến trên máy Host với `gdb-multiarch <unstripped_bin> <core_file>` — không cần tái hiện lỗi trực tiếp!
- **`strace` (System Call Tracer)**: Dùng `ptrace` chặn mọi điểm vào/ra **System Call** giữa User Space và Kernel Space cùng thời gian thực thi, tham số và mã lỗi `errno` (`ENOENT`, `EACCES`, `EAGAIN`). Cực kỳ mạnh khi tiến trình không có source code hoặc Debug Symbols.
- **`ltrace` (Library Call Tracer)**: Tương tự `strace` nhưng bắt các lời gọi hàm **thư viện động (shared library)** thông qua bảng PLT (`malloc`, `strcpy`, `SSL_write`...).

### Ví dụ minh họa
```bash
# 1. Remote cross-debugging qua TCP
# [Trên Target]
gdbserver :2345 /usr/bin/app_stripped --config /etc/app.conf
# [Trên Host]
gdb-multiarch ./build/app_unstripped \
  -ex "set sysroot /opt/sdk/sysroots/cortexa53-poky-linux" \
  -ex "target remote 192.168.1.50:2345"

# 2. Bật Core Dump & phân tích post-mortem
ulimit -c unlimited
echo "/tmp/core.%e.%p" | sudo tee /proc/sys/kernel/core_pattern
# Sau khi crash, copy file core về host:
gdb-multiarch ./build/app_unstripped core.app.1421 -ex "bt full" -ex "info threads"

# 3. Theo dõi syscall mở file, lỗi mạng và thống kê độ trễ syscall (-c)
strace -f -tt -T -e trace=openat,read,write,connect -p <PID>
strace -c -p <PID>                  # bảng tổng hợp thời gian theo từng syscall
ltrace -f -e malloc+free ./my_app   # theo dõi lời gọi hàm thư viện động
```

### Ngữ cảnh dùng trong thực tế
Thiết bị ngoài hiện trường crash bất chợt lúc 2 giờ sáng: hệ thống tự sinh Core Dump nén lại gửi về server, kỹ sư mở bằng `gdb-multiarch` xem chính xác dòng C/C++ và giá trị biến cục bộ gây segfault. Dùng `strace` để tìm nhanh vì sao service báo "file not found" hoặc bị treo ở `futex()`/`poll()`.

### Lưu ý & Bẫy thường gặp
- **Mismatch binary & core/target**: Binary unstripped trên host phải khớp **Build-ID** (`readelf -n`) với binary chạy trên target; lệch dù chỉ 1 lần biên dịch lại cũng làm backtrace hoàn toàn sai lệch.
- **`strace` gây chậm gấp 10–50 lần** do mỗi syscall làm 2 lần context switch `ptrace` — tránh gắn `strace` lên tiến trình xử lý lưu lượng mạng/real-time cao ở môi trường production (hãy dùng `eBPF`/`perf`).
- Không biên dịch với `-O0` khi cần giữ sát hành vi lỗi production; dùng **`-Og -g`** hoặc **`-O2 -g`** (kết hợp `-fno-omit-frame-pointer` để unwind stack chính xác).

---

## 2. Valgrind, AddressSanitizer (ASan) & ThreadSanitizer (TSan)

### Định nghĩa & Cơ chế
Đây là các công cụ phát hiện nhóm lỗi nguy hiểm và khó tái hiện nhất trong C/C++: **Memory Leak, Heap/Stack Buffer Overflow, Use-After-Free, Uninitialized Read và Data Race**.

| Tiêu chí | Valgrind (Memcheck) | AddressSanitizer (ASan) | ThreadSanitizer (TSan) |
|---|---|---|---|
| **Cơ chế hoạt động** | Dynamic Binary Instrumentation (JIT dịch mã máy khi chạy) | **Compile-time instrumentation** (`-fsanitize=address`) + Shadow Memory + Redzone | **Compile-time instrumentation** (`-fsanitize=thread`) theo dõi happens-before & lockset |
| **Lỗi phát hiện** | Leak, Out-of-bounds (heap), Use-after-free, **Uninitialized read** | Heap/Stack/Global overflow, Use-after-free, Use-after-return, Leak (LSan) | **Data Race** (đọc/ghi đồng thời không đồng bộ), Deadlock lock-order |
| **Overhead CPU** | Rất lớn (**10x – 50x**) | Thấp (**~2x**) | Trung bình (**5x – 15x**) |
| **Overhead RAM** | ~2x | ~2x – 3x (cần vùng địa chỉ ảo lớn cho shadow memory) | ~5x – 10x |
| **Phù hợp Embedded** | Khó chạy trực tiếp trên board yếu; phù hợp chạy unit test trên PC x86 | Rất tốt trên board ARM64/ARM32 đủ RAM (≥ 512 MB) & CI/CD | Chủ yếu chạy trên Host x86/ARM64 (yêu cầu 64-bit) |

### Ví dụ minh họa
```bash
# 1. Biên dịch và chạy với AddressSanitizer + UndefinedBehaviorSanitizer
gcc -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -o app_asan main.c
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 ./app_asan

# 2. Phát hiện Data Race đa luồng với ThreadSanitizer (không bật chung với ASan)
gcc -O1 -g -fsanitize=thread -pthread -o app_tsan worker.c
./app_tsan

# 3. Kiểm tra bằng Valgrind Memcheck (không cần biên dịch lại, chỉ cần -g)
valgrind --leak-check=full --show-leak-kinds=all --track-origins=yes ./app_debug
```

### Ngữ cảnh dùng trong thực tế
Tích hợp **ASan + UBSan + TSan** trực tiếp vào pipeline CI/CD cho mọi Pull Request C/C++ để bắt lỗi bộ nhớ và race condition từ sớm. Dùng **Valgrind** khi cần bắt lỗi đọc biến chưa khởi tạo (`--track-origins=yes`) hoặc kiểm tra binary đóng gói sẵn không có mã nguồn để biên dịch lại.

### Lưu ý & Bẫy thường gặp
- **Không thể bật ASan và TSan trong cùng một lần biên dịch** (xung đột ánh xạ Shadow Memory); phải tạo hai build target riêng.
- Với **ASan trên board Embedded**, đảm bảo `libasan.so` có mặt trên RootFS (hoặc link tĩnh cẩn thận), và lưu ý trên ARM32 có thể gặp giới hạn virtual address space; dùng `ASAN_OPTIONS=detect_leaks=0` nếu không muốn LSan chậm hoặc không hỗ trợ kiến trúc.
- Dùng `prctl`/custom memory pool trong C: ASan không thấy overflow bên trong arena tự cấp phát nếu không dùng API đánh dấu `ASAN_POISON_MEMORY_REGION()`.

---

## 3. Profiling, Tracing & Latency Measurement (`perf`, `ftrace`, `eBPF`, `cyclictest`)

### Định nghĩa & Cơ chế
- **`perf` (Linux Performance Counters)**:
  Công cụ **profiling** chính thức của kernel, dựa trên **Statistical Sampling** tận dụng bộ đếm phần cứng **Hardware PMU** (CPU cycles, instructions, L1/LLC cache misses, branch mispredictions) kết hợp sự kiện phần mềm (page faults, context switches). Overhead cực thấp (~1–3%). Kết hợp script xuất ra **FlameGraph** (biểu đồ ngọn lửa: trục X là tỷ lệ % thời gian CPU, trục Y là độ sâu call stack → thanh càng rộng càng tốn CPU).
- **`ftrace` (Function Tracer)**:
  Khung tracing tích hợp sẵn trong nhân Linux (`/sys/kernel/tracing/`), chuyên sâu để soi bên trong Kernel Space:
  - Tracer `function` / **`function_graph`**: ghi lại chính xác cây gọi hàm kernel kèm thời gian thực thi từng hàm (microsecond) giống biểu đồ C.
  - **`trace-cmd`**: CLI thân thiện bọc quanh `ftrace` để record thành file `trace.dat` và xem bằng GUI **KernelShark**.
- **`eBPF` (Extended Berkeley Packet Filter)**:
  Máy ảo an toàn trong kernel (có **Verifier** kiểm chứng không vòng lặp vô hạn, không truy cập bộ nhớ trái phép, rồi biên dịch JIT ra mã máy). Cho phép nạp chương trình đo lường động **không cần biên dịch lại kernel hay nạp LKM**:
  - **`kprobes` / `kretprobes`**: gắn hook vào đầu/cuối bất kỳ hàm **Kernel** nào.
  - **`uprobes` / `uretprobes`**: gắn hook vào bất kỳ hàm **User Space** nào.
  - **`tracepoints`**: gắn vào các điểm cố định ổn định trong kernel (`sched:sched_switch`, `syscalls:sys_enter_read`).
  - **`bpftrace`**: ngôn ngữ scripting 1-dòng cực mạnh dùng trên eBPF để vẽ histogram độ trễ, thống kê I/O, bắt nguyên nhân latency spike theo thời gian thực.
- **Latency Measurement (Đo độ trễ thời gian thực)**:
  - **`cyclictest`** (thuộc bộ `rt-tests`): Tạo thread RT ngủ bằng `clock_nanosleep()` định kỳ (ví dụ 1 ms) và đo độ lệch thực tế khi thức dậy (`Min / Avg / Max latency`) — thước đo chuẩn vàng cho **PREEMPT_RT**.
  - **`hwlatdetect`**: Dùng kernel tracer tìm **độ trễ phần cứng ẩn** (SMI — System Management Interrupt trên x86 hoặc firmware/ATF pause trên ARM) mà OS không thể preempt.
  - **Timestamping**: Đo thời gian chính xác bằng `clock_gettime(CLOCK_MONOTONIC_RAW)` ở user space, `ktime_get_ns()` trong kernel, hoặc **Hardware Timestamping (PTP / `SO_TIMESTAMPING`)** ở NIC cho độ chính xác nano-giây.

### Ví dụ minh họa
```bash
# 1. perf sampling toàn hệ thống 30 giây và tạo dữ liệu cho FlameGraph
perf record -F 99 -a -g -- sleep 30
perf report --stdio
# Xuất FlameGraph: perf script | stackcollapse-perf.pl | flamegraph.pl > cpu.svg

# 2. ftrace với trace-cmd: soi đường đi bên trong driver khi thực thi lệnh
trace-cmd record -p function_graph -g my_driver_write ./trigger_io
trace-cmd report

# 3. bpftrace: vẽ histogram độ trễ của syscall read() theo đơn vị nano-giây
bpftrace -e 'tracepoint:syscalls:sys_enter_read { @start[tid] = nsecs; }
             tracepoint:syscalls:sys_exit_read /@start[tid]/ {
                 @ns = hist(nsecs - @start[tid]); delete(@start[tid]); }'

# 4. Đo scheduling latency (5 phút, chạy trên CPU 3, ưu tiên FIFO 80, chu kỳ 1000us)
cyclictest -t1 -p 80 -a 3 -i 1000 -m -D 5m -h 200
```

### Ngữ cảnh dùng trong thực tế
- CPU đột ngột tăng 100% trên gateway mạng → chạy `perf` + FlameGraph 10 giây tìm ngay hàm nóng nhất.
- Hệ thống điều khiển động cơ/CNC bị giật khung chu kỳ 1 ms → dùng `cyclictest` xác định max latency, dùng `hwlatdetect` loại trừ lỗi firmware, rồi dùng `ftrace` (`wakeup_rt`/`irqsoff`) bắt đúng driver tắt ngắt quá lâu.
- Điều tra độ trễ đọc/ghi đĩa bất thường trên production → chạy `bpftrace` (hoặc công cụ BCC `biolatency`, `runqlat`) trực tiếp mà không làm dừng dịch vụ.

### Lưu ý & Bẫy thường gặp
- **Call stack bị đứt (broken stack) trong `perf`**: Trình biên dịch ARM/x86 mặc định bỏ Frame Pointer (`-fomit-frame-pointer`). Phải biên dịch ứng dụng/kernel với `-fno-omit-frame-pointer` hoặc thu thập bằng `--call-graph dwarf` (nặng hơn).
- **Chạy `cyclictest` không có tải nền là vô nghĩa**: Phải kết hợp công cụ tạo tải (`stress-ng --cpu 4 --io 2 --vm 1` hoặc `hackbench` + flood ping) thì giá trị `Max latency` mới phản ánh đúng worst-case thực tế.
- Trên kernel Embedded tối giản, nhớ bật `CONFIG_PERF_EVENTS`, `CONFIG_FUNCTION_TRACER`, `CONFIG_BPF_SYSCALL`, `CONFIG_DEBUG_INFO_BTF` trong `menuconfig` để dùng được đầy đủ `perf`/`ftrace`/`eBPF`.

---

## 4. Giám sát Hệ thống & Chẩn đoán Trực tiếp (`dmesg`, `journalctl`, `/proc`)

### Định nghĩa & Cơ chế
Khi tiếp cận một hệ thống Linux đang gặp sự cố, bước đầu tiên luôn là **triage nhanh bằng bộ công cụ chuẩn**:

| Công cụ / File | Dữ liệu quan sát | Lệnh thực chiến tiêu biểu |
|---|---|---|
| **`dmesg`** | Ring buffer log của **Kernel** (boot, driver `probe`, USB, OOM Killer, Kernel Oops/Panic) | `dmesg -T --level=err,warn` (kèm timestamp), `dmesg -w` (theo dõi live) |
| **`journalctl`** | Log tập trung của **systemd** (cả kernel lẫn mọi service userspace) | `journalctl -u myapp.service -b -1 -p err` (xem lỗi từ lần boot trước) |
| **`top` / `htop`** | Tổng quan CPU (`%us`, `%sy`, `%wa` I/O wait, `%si` SoftIRQ), RAM, Load Average theo thời gian thực | `top -H -p <PID>` (soi từng thread của 1 tiến trình) |
| **`ps`** | Ảnh chụp danh sách tiến trình/luồng, trạng thái (`R`, `S`, `D` uninterruptible sleep, `Z` zombie) | `ps -eo pid,tid,psr,cls,rtprio,stat,pcpu,rss,comm` |
| **`vmstat`** | Tóm tắt bộ nhớ ảo, swap (`si`/`so`), context switch (`cs`), interrupt (`in`), CPU runqueue (`r`) | `vmstat 1` (cập nhật mỗi 1 giây) |
| **`iostat`** | Thông lượng & độ trễ đĩa/eMMC (`%util`, `await`, `r/s`, `w/s` — thuộc gói `sysstat`) | `iostat -xz 1` |
| **`/proc/<PID>/maps`** | Toàn bộ vùng bộ nhớ ảo (VMA) của tiến trình: code, heap, stack, `.so`, quyền `rwxp` | `cat /proc/<PID>/maps` |
| **`/proc/<PID>/smaps`** | Chi tiết tiêu thụ RAM thật từng VMA: **`RSS`**, **`PSS`** (Proportional Set Size — chia đều trang shared), **`Private_Dirty`** | `cat /proc/<PID>/smaps_rollup` |
| **`/proc/<PID>/fd`** | Danh sách tất cả **File Descriptor** đang mở (file, socket, pipe, eventfd) → phát hiện **FD Leak** | `ls -l /proc/<PID>/fd \| wc -l` |
| **`/proc/<PID>/status`** | Trạng thái tổng hợp: `VmRSS`, `VmSwap`, `Threads`, `CapEff` (capabilities), `voluntary_ctxt_switches` | `grep -E 'Vm|Threads|ctxt' /proc/<PID>/status` |

### Ví dụ minh họa (Phát hiện nhanh Memory Leak & FD Leak trên target không có Valgrind)
```bash
PID=$(pidof my_daemon)
# 1. Theo dõi Private_Dirty (bộ nhớ riêng tăng liên tục -> rò rỉ bộ nhớ thật)
watch -n 5 "grep -E 'Rss|Pss|Private_Dirty' /proc/$PID/smaps_rollup"
# 2. Theo dõi số lượng FD đang mở và loại FD bị rò rỉ (ví dụ socket CLOSE_WAIT)
ls -l /proc/$PID/fd
cat /proc/$PID/limits | grep "open files"
```

### Ngữ cảnh dùng trong thực tế
Quy trình kiểm tra 60 giây đầu tiên (USE Method — Utilization, Saturation, Errors) khi nhận báo cáo "thiết bị chạy chậm hoặc bị treo": `dmesg -T` → `vmstat 1` → `top -H` → `iostat -xz 1` → kiểm tra `/proc/<PID>/smaps_rollup` và `/proc/<PID>/fd`.

### Lưu ý & Bẫy thường gặp
- **Hiểu nhầm `RSS` khi đo RAM của nhiều tiến trình**: Nếu 10 tiến trình cùng load `libc.so` và `libqt.so`, cộng tổng `RSS` sẽ phóng đại mức tiêu thụ RAM lên nhiều lần vì đếm trùng vùng shared. Hãy dùng **`PSS`** trong `/proc/<PID>/smaps_rollup` để đo chính xác dung lượng RAM thực tế tiến trình chiếm dụng.
- Tiến trình ở trạng thái **`D` (Uninterruptible Sleep)** trong `ps`/`top` không thể bị `kill -9` vì đang chờ I/O hoặc lock trong kernel — kiểm tra ngay `cat /proc/<PID>/stack` để xem nó đang kẹt ở hàm kernel nào!
- `top` báo CPU rảnh nhưng ứng dụng chậm? Chú ý cột **`%wa` (I/O wait)** và **`%si` (SoftIRQ)**; nếu `%si` cao bất thường nghĩa là CPU đang ngộp xử lý ngắt mạng/USB.

---

## Kinh nghiệm nâng cao & Đào sâu
- **Phương pháp điều tra theo tầng (Top-Down Methodology)**: Đừng vội đoán mò sửa code!
  1. **Xác định nút cổ chai thuộc lớp nào**: CPU-bound (`top`/`vmstat`), I/O-bound (`iostat`), Memory/Page-fault (`vmstat`/`smaps`), hay Lock/Syscall contention (`perf`/`strace`/`/proc/PID/stack`).
  2. **Thu hẹp phạm vi bằng công cụ có overhead thấp trước** (`perf`, `bpftrace`, `/proc`), chỉ dùng công cụ nặng (`gdb`, `strace`, `Valgrind`) khi đã khoanh đúng tiến trình và điều kiện tái hiện.
- **Off-CPU FlameGraph**: `perf record` thông thường chỉ đo lúc tiến trình **đang chạy trên CPU (On-CPU)**. Nếu ứng dụng chậm do chờ mutex, chờ disk I/O hay chờ socket (đang ngủ Off-CPU), `perf` sẽ không thấy nó! Khi đó hãy dùng eBPF (`offcputime` trong BCC/bpftrace) hoặc `perf sched` để vẽ biểu đồ thời gian tiến trình bị chặn.
- **Giải mã Kernel Oops/Panic trên Embedded**: Khi thấy dòng `PC is at my_func+0x2c/0x80` trong `dmesg`, dùng `aarch64-linux-gnu-addr2line -e vmlinux -f -i <addr>` hoặc `scripts/decode_stacktrace.sh vmlinux` để quy đổi thẳng ra đúng số dòng mã nguồn C trong kernel.
- **Nhận diện Thrashing & OOM sớm**: Theo dõi **PSI (Pressure Stall Information)** tại `/proc/pressure/{cpu,memory,io}` (Linux ≥ 4.20) để biết chính xác % thời gian tiến trình bị đình trệ vì thiếu RAM/IO trước cả khi OOM Killer ra tay.

---

## Tự kiểm tra nhanh
1. Trên board ARM64 có 256 MB RAM, ứng dụng C++ bị crash ngẫu nhiên ngoài thực địa. Bạn thiết lập cơ chế **Core Dump** và dùng **`gdb-multiarch`** trên máy Host x86_64 như thế nào để đọc được đúng backtrace (nhắc rõ vai trò của `sysroot` và unstripped binary)?
2. Tại sao không nên chạy `Valgrind` trực tiếp trên thiết bị nhúng thời gian thực, và khi nào nên chọn **ASan** vs **TSan** vs **Valgrind**?
3. Ứng dụng của bạn chỉ chiếm 2% CPU trên `top` nhưng thời gian phản hồi một request mất tới 500 ms. `perf` CPU sampling có tìm ra nguyên nhân không? Bạn sẽ dùng công cụ nào thay thế?
4. Giải thích sự khác biệt giữa `RSS`, `PSS` và `Private_Dirty` trong `/proc/<PID>/smaps`. Chỉ số nào tin cậy nhất để xác định một daemon đang bị rò rỉ bộ nhớ (memory leak)?
5. Bạn nghi ngờ một driver ngoại vi đang giữ spinlock/tắt ngắt quá lâu khiến độ trễ của thread `SCHED_FIFO` vọt lên 4 ms. Nêu quy trình phối hợp `cyclictest`, `hwlatdetect` và `ftrace` để chứng minh và tìm đúng tên hàm kernel thủ phạm.

---

[Trang chính](../../README.md) · [Gỡ lỗi và hiệu năng](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 05.01](../01-phuong-phap-hieu-nang/README.md) · [05.03 →](../03-cpu-memory-performance/README.md)
