# 07.04 · Linux Networking (Junior → Mid-level → Senior → Nâng cao)

[Trang chính](../../README.md) · [Lập trình và vận hành mạng](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 07.03](../03-service-firewall/README.md) · [Chọn phần tiếp theo](../../ROADMAP.md)

> Mã đối chiếu **B17**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · Định tuyến, dịch vụ và tải mạng (bài [24](../01-mang-linux/README.md), [25](../03-service-firewall/README.md), [33](../../05-debugging-performance/04-io-network-performance/README.md)). **Trọng tâm thực hành** · Máy trạng thái kết nối TCP.

## Socket ghi được đã chắc kết nối thành công?

Sau connect không chặn trả EINPROGRESS, thông báo có thể ghi cũng có thể xuất hiện khi kết nối thất bại. Đọc SO_ERROR bằng getsockopt. So cổng đang nghe với cổng đóng trên loopback để thấy trường hợp 0 và ECONNREFUSED.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Khép kín năng lực kỹ sư Linux Networking từ Junior (viết socket bền bỉ, chẩn đoán 6 bước) → Mid-level (Netlink + `epoll`, Netfilter/NAT, dựng lab `netns`) → Senior (State Machine daemon, correlate log đa nguồn, RCA) → Nâng cao (eBPF/XDP, `tc`, hardware offload, benchmark).
> *Liên hệ MCU/FreeRTOS*: Khác với LwIP hay FreeRTOS-Plus-TCP chạy chung không gian địa chỉ với ứng dụng, toàn bộ TCP/IP stack trên Linux nằm trong Kernel Space; ứng dụng giao tiếp qua File Descriptor (Socket & Netlink) và quản trị/chẩn đoán trực tiếp qua bộ công cụ `ip`/`ss`/`tcpdump`/`nft`.

---

## Sơ đồ trực quan: Đường đi gói tin qua Netfilter (5 Hooks) & State Machine Dịch vụ Mạng Tự phục hồi

![Đường đi gói tin qua Netfilter (5 Hooks) & State Machine Dịch vụ Mạng Tự phục hồi](diagrams/17-networking-packet-flow-fsm.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/17-networking-packet-flow-fsm.drawio.svg`](diagrams/17-networking-packet-flow-fsm.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Nửa trên (5 Hooks Netfilter + XDP/tc)**: Gói tin vào NIC đi qua `XDP` → `PREROUTING` (conntrack/DNAT) → *Routing Decision* rẽ 2 nhánh: đi thẳng sang `FORWARD` (Router) hoặc vào `INPUT → Local App → OUTPUT` (Host) → cùng qua `POSTROUTING` (SNAT/Masquerade) → `tc` QoS ra NIC TX.
- **Nửa dưới (FSM 6 trạng thái của Network Daemon)**: Tách rõ từng điều kiện để phục hồi đúng điểm rơi — mất cáp về `WAIT_LINK`, đổi IP/mất route về `WAIT_ADDR`, server lỗi/timeout qua `BACKOFF (2^n + Jitter)` rồi quay lại `RESOLVE` để cập nhật DNS mới; toàn bộ điều khiển bằng `RTNETLINK` + `epoll` + `UniqueFd` (RAII).

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. Junior · C/C++ Systems Programming & Vòng đời FD

### Định nghĩa & Cơ chế
Mọi kết nối mạng, timer hay kênh kernel event trên Linux đều là **File Descriptor (FD)** — một chỉ số nguyên trỏ vào bảng FD của tiến trình (mặc định giới hạn mềm `ulimit -n` = 1024). Một daemon chạy 24/7 chỉ cần rò rỉ 1 FD mỗi lần reconnect sẽ nhanh chóng cạn FD (`EMFILE`) và tê liệt.

- **RAII cho FD (C++) / `goto cleanup` (C)**: Gắn vòng đời FD vào vòng đời đối tượng (destructor tự gọi `close()`), đảm bảo giải phóng trên mọi nhánh lỗi/exception.
- **`errno` và các mã lỗi không phải lỗi nghiêm trọng**:
  - `EINTR`: Syscall bị ngắt bởi signal trước khi kịp truyền dữ liệu → **phải retry**.
  - `EAGAIN` / `EWOULDBLOCK`: Socket non-blocking hiện chưa có dữ liệu đọc (hoặc send buffer đầy) → **không phải lỗi**, quay lại chờ `epoll`.
  - `EPIPE` / `ECONNRESET`: Đối tác đã đóng kết nối → bỏ qua `SIGPIPE` (`MSG_NOSIGNAL` hoặc `signal(SIGPIPE, SIG_IGN)`), đóng FD và chuyển trạng thái reconnect.
- **Kiểm tra rò rỉ FD**: Quan sát `/proc/<PID>/fd` (hoặc `ls /proc/<PID>/fd | wc -l`) sau hàng chục chu kỳ connect/disconnect; số lượng FD phải ổn định tuyệt đối.

### Ví dụ minh họa
```cpp
// UniqueFd: RAII wrapper gọn nhẹ, không copy, chỉ move
#include <cerrno>
#include <unistd.h>

class UniqueFd {
    int fd_ = -1;
public:
    explicit UniqueFd(int fd = -1) noexcept : fd_(fd) {}
    ~UniqueFd() { reset(); }
    UniqueFd(const UniqueFd&) = delete;
    UniqueFd& operator=(const UniqueFd&) = delete;
    UniqueFd(UniqueFd&& o) noexcept : fd_(o.fd_) { o.fd_ = -1; }
    UniqueFd& operator=(UniqueFd&& o) noexcept {
        if (this != &o) { reset(o.fd_); o.fd_ = -1; }
        return *this;
    }
    int get() const noexcept { return fd_; }
    explicit operator bool() const noexcept { return fd_ >= 0; }
    void reset(int new_fd = -1) noexcept {
        if (fd_ >= 0) ::close(fd_);
        fd_ = new_fd;
    }
};

// Kiểm tra số FD rò rỉ khi chạy stress test:
// watch -n 1 "ls -l /proc/$(pidof net_daemon)/fd | wc -l"
```

### Ngữ cảnh dùng trong thực tế
Các agent telemetry, MQTT/HTTP client, gateway router daemon trên thiết bị nhúng chạy liên tục nhiều tháng không reboot.

### Lưu ý & Bẫy thường gặp
- **Bẫy quên `SIGPIPE`**: Ghi vào TCP socket đã bị peer đóng sẽ khiến kernel gửi `SIGPIPE` **giết chết ngay tiến trình** nếu không dùng `MSG_NOSIGNAL` hoặc `SIG_IGN`.
- **Bẫy đóng nhầm FD `0` (stdin)** hoặc double-close FD (trong chương trình đa luồng, double-close có thể vô tình đóng nhầm FD vừa được thread khác mở lại!).
- **Bẫy đọc `errno` quá muộn**: Gọi `printf`/`syslog` trước khi lưu `int err = errno;` sẽ làm ghi đè `errno`.

---

## 2. Junior · Networking Fundamentals (Cùng VLAN vs Qua Router)

### Định nghĩa & Cơ chế
Hiểu bản chất đường đi gói tin là nền tảng để đọc `tcpdump` và định vị lỗi trong vài giây.

```text
[Trường hợp 1: Cùng VLAN / cùng Subnet (192.168.10.10 → 192.168.10.20)]
Host A ──(Ethernet: SrcMAC=A, DstMAC=B | IP: 10.10→10.20)──► L2 Switch/Bridge ──► Host B
  • Dùng ARP (IPv4) hoặc NDP/ICMPv6 (IPv6) hỏi MAC của 192.168.10.20.
  • Switch/Linux bridge học bảng MAC (FDB) và chuyển tiếp theo VLAN 802.1Q tag (VID 12-bit).

[Trường hợp 2: Khác Subnet — Qua Router (192.168.10.10 → 10.0.20.5)]
Host A ──(SrcMAC=A, DstMAC=GW | IP: 10.10→20.5)──► Router ──(SrcMAC=R_out, DstMAC=B | IP: 10.10→20.5)──► Host B
  • Host A kiểm tra subnet mask → khác subnet → tra bảng routing tìm Default Gateway.
  • Host A dùng ARP lấy MAC của Gateway (KHÔNG hỏi MAC của 10.0.20.5!).
  • Qua mỗi hop L3: MAC đổi mới hoàn toàn, TTL giảm 1, IP giữ nguyên (trừ khi có NAT).
```

| Khái niệm | Bản chất cốt lõi |
|---|---|
| **Ethernet & MAC** | Frame L2 (MTU chuẩn 1500B payload), địa chỉ vật lý 48-bit định danh trong cùng broadcast domain. |
| **VLAN 802.1Q** | Chèn tag 4 byte (TPID `0x8100`, VID 1–4094) vào Ethernet header để tách nhiều mạng L2 ảo trên 1 cáp vật lý (trunk vs access port). |
| **Linux Bridge** | Switch L2 bằng phần mềm trong kernel (`ip link add br0 type bridge`), chuyển tiếp frame giữa các interface/veth. |
| **ARP / NDP** | Phân giải L3→L2: IPv4 dùng **ARP** (broadcast); IPv6 bỏ broadcast, dùng **NDP** (ICMPv6 multicast Neighbor Solicitation/Advertisement). |
| **IPv4/IPv6, Subnet, Gateway, Routing** | Longest Prefix Match (LPM) trên bảng định tuyến quyết định gói đi trực tiếp (on-link) hay đẩy qua `via <gateway>`. |
| **TCP vs UDP** | **TCP**: connection-oriented, 3-way handshake, reliable, congestion/flow control, **byte stream** (không giữ ranh giới message). **UDP**: connectionless, giữ ranh giới datagram, có thể mất/đảo thứ tự. |
| **DHCP & DNS** | **DHCP** (UDP 67/68, DORA: Discover-Offer-Request-Ack) cấp IP/netmask/GW/DNS động. **DNS** (UDP/TCP 53) ánh xạ tên miền ↔ IP (`A`/`AAAA`). |

### Ngữ cảnh dùng trong thực tế
Thiết bị công nghiệp thường chia VLAN tách mạng quản trị (Management VLAN), mạng cảm biến (OT VLAN) và mạng uplink; router/CPE dùng bridge gộp nhiều cổng LAN + Wi-Fi.

### Lưu ý & Bẫy thường gặp
- **Ping IP được nhưng không truy cập được tên miền**: L2/L3 thông nhưng lỗi DNS (`/etc/resolv.conf`, `systemd-resolved`).
- **MTU mismatch với VLAN/PPPoE/VPN**: Ping nhỏ chạy nhưng truyền TCP lớn treo (Path MTU Discovery bị chặn ICMP Fragmentation Needed).

---

## 3. Junior · Socket Programming & TCP Framing

### Định nghĩa & Cơ chế
- **`getaddrinfo()`**: API chuẩn POSIX hỗ trợ cả IPv4 và IPv6, tự xử lý DNS lẫn IP literal (`AI_NUMERICHOST`), thay thế hoàn toàn `gethostbyname()` đã lỗi thời.
- **Byte Order**: Network Byte Order luôn là **Big-Endian**; CPU ARM/x86 thường là Little-Endian → dùng `htons()`/`ntohs()` (16-bit), `htonl()`/`ntohl()` (32-bit) cho port và header nhị phân.
- **Timeout**:
  - Blocking socket: đặt `SO_RCVTIMEO` / `SO_SNDTIMEO` (đơn giản, nhưng `connect()` cần non-blocking + `poll`/`epoll` để kiểm soát timeout chính xác).
  - Production daemon: dùng `SOCK_NONBLOCK | SOCK_CLOEXEC` kết hợp `epoll` + `timerfd`.
- **TCP là Byte Stream — Partial Read/Write & Framing**: Một lần `send(1000)` có thể được nhận thành `send` tách làm `300 + 700` byte, hoặc gộp 2 message thành `recv(2000)`. Bắt buộc tự định nghĩa **Framing** (Length-prefixed `[4B len][payload]` hoặc delimiter `\n`) và luôn dùng vòng lặp `write_all()` / `read_exact()`.

### Ví dụ minh họa (TCP Length-Prefixed Framing + `getaddrinfo()`)
```c
#include <arpa/inet.h>
#include <errno.h>
#include <netdb.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

ssize_t write_all(int fd, const void *buf, size_t len) {
    const uint8_t *p = (const uint8_t *)buf;
    size_t sent = 0;
    while (sent < len) {
        ssize_t n = send(fd, p + sent, len - sent, MSG_NOSIGNAL);
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1; // EAGAIN nếu non-blocking: cần lưu offset gửi tiếp
        }
        sent += (size_t)n;
    }
    return (ssize_t)sent;
}

ssize_t read_exact(int fd, void *buf, size_t len) {
    uint8_t *p = (uint8_t *)buf;
    size_t got = 0;
    while (got < len) {
        ssize_t n = recv(fd, p + got, len - got, 0);
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (n == 0) return 0; // Peer đóng kết nối (EOF)
        got += (size_t)n;
    }
    return (ssize_t)got;
}

int connect_tcp_with_timeout(const char *host, const char *port, int timeout_sec) {
    struct addrinfo hints = {.ai_family = AF_UNSPEC, .ai_socktype = SOCK_STREAM};
    struct addrinfo *res = NULL;
    if (getaddrinfo(host, port, &hints, &res) != 0) return -1;

    int fd = -1;
    for (struct addrinfo *ai = res; ai != NULL; ai = ai->ai_next) {
        fd = socket(ai->ai_family, ai->ai_socktype | SOCK_CLOEXEC, ai->ai_protocol);
        if (fd < 0) continue;
        struct timeval tv = {.tv_sec = timeout_sec, .tv_usec = 0};
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0) break;
        close(fd);
        fd = -1;
    }
    freeaddrinfo(res);
    return fd;
}
```
*Với UDP*: tạo `SOCK_DGRAM`, dùng `sendto()`/`recvfrom()`; mỗi datagram giữ nguyên ranh giới nhưng ứng dụng phải tự xử lý mất gói, trùng lặp và kích thước dưới MTU (~1472B IPv4) để tránh IP fragmentation.

### Lưu ý & Bẫy thường gặp
- **Bẫy test trên loopback (`127.0.0.1`)**: Trên loopback `send()` và `recv()` thường khớp 1-1 nên che giấu lỗi thiếu framing; hãy cố tình chia nhỏ `send()` từng 3 byte để kiểm thử `read_exact()`.
- **Quên `SO_REUSEADDR`** trên TCP server: Restart server bị lỗi `EADDRINUSE` do socket cũ đang ở trạng thái `TIME_WAIT`.
- **Quên `freeaddrinfo(res)`**: Gây rò rỉ bộ nhớ trên mỗi chu kỳ reconnect.

---

## 4. Junior · Network Diagnostics (Ma trận chẩn đoán 6 bước)

### Định nghĩa & Cơ chế
Thay vì đoán mò hay reboot board, chẩn đoán mạng chuyên nghiệp đi tuần tự **bottom-up** từ L1/L2 → L3 → L4 → DNS → Packet capture:

| Bước | Câu hỏi khoanh vùng | Lệnh chuẩn | Dấu hiệu đạt / lỗi |
|---|---|---|---|
| **1. Link (L1/L2)** | Cổng mạng có bật & có tín hiệu vật lý không? | `ip -br link` / `ip link show eth0` | Phải có cả `<UP,LOWER_UP>`. Có `UP` thiếu `LOWER_UP` = cáp rút/PHY chưa link. Thiếu `UP` = chưa `ip link set up`. |
| **2. Địa chỉ (L3)** | Interface đã có IP, prefix, scope phù hợp? | `ip -br addr` | Có IPv4/IPv6 `scope global` (tránh nhầm chỉ có link-local `fe80::` hoặc `169.254.x.x`). |
| **3. Định tuyến (L3)** | Kernel sẽ đẩy gói tới đích qua đâu? | `ip route get <IP_đích>` | Trả về đúng `dev`, `src` và `via <GW>`. Báo `Network is unreachable` = thiếu route/default GW. |
| **4. Dịch vụ (L4)** | Process có đang listen đúng IP & port? | `ss -lntup` | Xem `Local Address:Port` (bind `127.0.0.1:9000` sẽ không nhận kết nối từ máy ngoài; cần `0.0.0.0` hoặc `::`). |
| **5. Phân giải tên** | Hệ thống phân giải tên miền qua NSS đúng không? | `getent ahosts <domain>` | Kiểm tra chuỗi đầy đủ `/etc/hosts` + DNS giống đúng `getaddrinfo()` (tốt hơn chỉ dùng `dig`). |
| **6. Gói tin thực** | Gói có rời card mạng & có phản hồi không? | `tcpdump -ni eth0 host <IP> and port <P>` | Thấy `SYN` đi nhưng không có `SYN-ACK`: kiểm tra firewall/routing/server. Thấy `RST`: cổng đóng hoặc firewall reject. |

### Ví dụ minh họa
```bash
# Chạy nhanh bộ 6 bước khi client trên board không kết nối được 10.10.2.20:9000
ip -br link show eth0
ip -br addr show eth0
ip route get 10.10.2.20
ss -lntup | grep 9000          # chạy bên server
getent ahosts api.lab.local
tcpdump -nni eth0 -tttt "tcp port 9000 or arp or icmp"
```

### Lưu ý & Bẫy thường gặp
- **`tcpdump` thiếu `-n`**: Cố phân giải reverse DNS cho từng IP làm lag output và sinh thêm gói DNS nhiễu.
- **Lẫn lộn `state UNKNOWN` trên loopback `lo`**: `lo` luôn hiện `UNKNOWN` là bình thường; interface vật lý phải là `UP` + `LOWER_UP`.

---

</details>

## 5. Mid-level · Linux Networking APIs (Netlink + `epoll`)

### Định nghĩa & Cơ chế
Polling `ioctl` hay gọi `system("ip addr")` mỗi giây vừa tốn CPU vừa chậm phát hiện sự cố. Linux cung cấp **Netlink (`AF_NETLINK`)** — giao thức socket hướng datagram giữa Kernel và Userspace:
- **`NETLINK_ROUTE` (rtnetlink)**: Nhận/truy vấn sự kiện link (`RTM_NEWLINK`/`RTM_DELLINK`), địa chỉ IP (`RTM_NEWADDR`/`RTM_DELADDR`), và route (`RTM_NEWROUTE`/`RTM_DELROUTE`).
- **Mẫu thiết kế chuẩn không bỏ sót sự kiện (Snapshot + Event Stream)**:
  1. Tạo socket `AF_NETLINK` non-blocking, tăng `SO_RCVBUF`, `bind()` đăng ký multicast groups (`RTMGRP_LINK | RTMGRP_IPV4_IFADDR | RTMGRP_IPV4_ROUTE`) **TRƯỚC** khi đọc snapshot.
  2. Gửi yêu cầu dump ban đầu (`NLM_F_REQUEST | NLM_F_DUMP`) tuần tự: `RTM_GETLINK` → chờ `NLMSG_DONE` → `RTM_GETADDR` → `RTM_GETROUTE`.
  3. Đưa Netlink FD vào vòng `epoll` chung với TCP socket và `timerfd`.
  4. Đối chiếu log sự kiện với `ip monitor link addr route`.

### Ví dụ minh họa (Mở Netlink rtnetlink + Dump ban đầu + `epoll`)
```c
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
#include <sys/epoll.h>
#include <sys/socket.h>
#include <string.h>
#include <unistd.h>

int open_rtnetlink_socket(void) {
    int fd = socket(AF_NETLINK, SOCK_RAW | SOCK_NONBLOCK | SOCK_CLOEXEC, NETLINK_ROUTE);
    if (fd < 0) return -1;

    int rcvbuf = 1 << 20; // 1 MiB giảm nguy cơ ENOBUFS khi bão sự kiện
    setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &rcvbuf, sizeof(rcvbuf));

    struct sockaddr_nl sa = {0};
    sa.nl_family = AF_NETLINK;
    sa.nl_groups = RTMGRP_LINK | RTMGRP_IPV4_IFADDR | RTMGRP_IPV4_ROUTE;
    if (bind(fd, (struct sockaddr *)&sa, sizeof(sa)) < 0) { close(fd); return -1; }
    return fd;
}

int send_rtnetlink_dump(int fd, uint16_t nlmsg_type, uint32_t seq) {
    struct {
        struct nlmsghdr nh;
        struct rtgenmsg gen;
    } req = {0};
    req.nh.nlmsg_len   = sizeof(req);
    req.nh.nlmsg_type  = nlmsg_type; // RTM_GETLINK / RTM_GETADDR / RTM_GETROUTE
    req.nh.nlmsg_flags = NLM_F_REQUEST | NLM_F_DUMP;
    req.nh.nlmsg_seq   = seq;
    req.gen.rtgen_family = AF_UNSPEC;
    return (send(fd, &req, sizeof(req), 0) == (ssize_t)sizeof(req)) ? 0 : -1;
}
// Trong epoll_wait(): đọc buffer 16KB+, duyệt bằng NLMSG_OK()/NLMSG_NEXT()
// và parse attributes (IFLA_IFNAME, IFA_LOCAL, RTA_GATEWAY) bằng RTA_OK()/RTA_NEXT().
```

### Ngữ cảnh dùng trong thực tế
`systemd-networkd`, `NetworkManager`, `FRRouting` và các daemon giám sát WAN failover trên router công nghiệp/IoT đều dùng rtnetlink + `epoll`.

### Lưu ý & Bẫy thường gặp
- **Bẫy `ENOBUFS` trên Netlink**: Nếu daemon bị block lâu và queue kernel tràn, `recv()` trả `ENOBUFS` nghĩa là **đã mất event**. Cách xử lý duy nhất đúng là xóa state cache cục bộ và chạy lại full dump (`NLM_F_DUMP`) để đồng bộ lại!
- **Bẫy gửi song song nhiều lệnh `NLM_F_DUMP`**: Kernel chỉ xử lý 1 dump đang chạy trên 1 socket Netlink; phải chờ nhận `NLMSG_DONE` của `RTM_GETLINK` rồi mới gửi `RTM_GETADDR`.
- **Tránh nhầm `IFF_UP` vs `IFF_RUNNING`/`IFF_LOWER_UP`**: Khi rút cáp Ethernet, `IFF_UP` vẫn bật nhưng `IFF_LOWER_UP` (và `IFLA_OPERSTATE`) chuyển sang DOWN.

---

## 6. Mid-level · Packet Flow, Netfilter & Lab `ip netns` + `veth`

### Định nghĩa & Cơ chế
Khi Linux làm router (`sysctl -w net.ipv4.ip_forward=1`), mọi gói tin đi qua 5 **Netfilter Hooks** mà **`nftables`** (kế nhiệm hiện đại của `iptables`) móc vào để lọc gói và NAT, kết hợp bảng trạng thái **`conntrack`** (`conntrack -L`):

```text
          ┌───────────────┐
Ingress ─►│  PREROUTING   │──► [Routing Decision] ──► INPUT ──► Local Process
          │ (DNAT/Raw)    │           │                              │
          └───────────────┘           ▼                              ▼
                                  FORWARD                         OUTPUT
                                 (Filter)                     (Filter/DNAT)
                                      │                              │
                                      ▼                              ▼
                                 POSTROUTING ◄───────────────────────┘
                             (SNAT / MASQUERADE) ──► Egress
```
- **SNAT / MASQUERADE** (ở `POSTROUTING`): Đổi IP nguồn gói đi ra WAN (ví dụ LAN `10.10.1.0/24` ra ngoài dưới IP router).
- **DNAT / Port Forwarding** (ở `PREROUTING`): Đổi IP/port đích gói từ ngoài vào server nội bộ.
- **Stateful Firewall (`ct state established,related accept`)**: Dựa trên `conntrack` để cho phép chiều phản hồi mà không cần mở toang cổng.

### Ví dụ minh họa (Dựng lab `client — router — server` bằng `ip netns` + `veth`)
```bash
# 1. Tạo 3 namespace & 2 cặp veth: [client]--(10.10.1.0/24)--[router]--(10.10.2.0/24)--[server]
ip netns add ns_cli; ip netns add ns_rtr; ip netns add ns_srv
ip link add v_c type veth peer name v_rc
ip link add v_s type veth peer name v_rs
ip link set v_c  netns ns_cli; ip link set v_rc netns ns_rtr
ip link set v_rs netns ns_rtr; ip link set v_s  netns ns_srv

# 2. Cấu hình IP, Link UP & Route
ip -n ns_cli addr add 10.10.1.10/24 dev v_c  && ip -n ns_cli link set v_c up  && ip -n ns_cli link set lo up
ip -n ns_rtr addr add 10.10.1.1/24  dev v_rc && ip -n ns_rtr link set v_rc up && ip -n ns_rtr link set lo up
ip -n ns_rtr addr add 10.10.2.1/24  dev v_rs && ip -n ns_rtr link set v_rs up
ip -n ns_srv addr add 10.10.2.20/24 dev v_s  && ip -n ns_srv link set v_s up  && ip -n ns_srv link set lo up

ip -n ns_cli route add default via 10.10.1.1
ip -n ns_srv route add default via 10.10.2.1
ip netns exec ns_rtr sysctl -qw net.ipv4.ip_forward=1

# 3. Thêm NAT + Firewall bằng nftables trên router (ví dụ SNAT chiều client → server)
ip netns exec ns_rtr nft -f - <<'EOF'
table ip nat {
    chain postrouting {
        type nat hook postrouting priority srcnat;
        oifname "v_rs" ip saddr 10.10.1.0/24 masquerade
    }
}
EOF

# 4. Fault-injection 3 kịch bản độc lập & khôi phục:
# (a) Mất link:   ip -n ns_rtr link set v_rc down  ... rồi set up
# (b) Đổi IP:     ip -n ns_cli addr replace 10.10.1.11/24 dev v_c && ip -n ns_cli addr del 10.10.1.10/24 dev v_c
# (c) Mất route:  ip -n ns_cli route del default   ... rồi add default via 10.10.1.1
```

### Lưu ý & Bẫy thường gặp
- **Bẫy `rp_filter` (Reverse Path Filtering)**: Khi test asymmetric routing, kernel âm thầm drop gói tin mà `tcpdump` vẫn thấy gói đến! Kiểm tra `net.ipv4.conf.all.rp_filter` và `nstat -az | grep RPFilter`.
- **Quên xóa bảng `conntrack` sau khi đổi NAT rule**: Kết nối đang mở tiếp tục đi theo entry `conntrack` cũ (`conntrack -F` nếu cần reset sạch khi test).

---

## 7. Senior · Network Software Design, Correlation & RCA

### Định nghĩa & Cơ chế
Một dịch vụ mạng cấp production không được viết bằng `while(1) { connect(); sleep(1); }` vì sẽ tạo **retry storm** khi server quá tải và không phân biệt được nguyên nhân lỗi.

```text
               (LOWER_UP)          (Has global IP+Route)        (DNS OK)
[WAIT_LINK] ──────────────► [WAIT_ADDR] ───────────────► [RESOLVE] ───► [CONNECTING]
     ▲                           ▲                           │                │
     │ (DEL/DOWN link)           │ (DEL addr/route)          │ (Fail/Timeout) │ (Connected)
     └───────────────────────────┴───────────────────────────┼──► [BACKOFF] ◄─┤
                                                             │        ▲       ▼
                                                             └──(timer)─── [CONNECTED]
                                                                       (EOF/ERR/HB timeout)
```

- **Chính sách Resilience**:
  - **Event-driven reset**: Khi ở `BACKOFF`, nếu Netlink báo link vừa `UP` lại hoặc IP mới vừa cấp, rút ngắn ngay timer để thử lại sớm (không chờ mù quáng 60s).
  - **Timeout phân tầng**: Connect timeout (3–5s), Application Heartbeat/Keepalive timeout (10–30s), DNS timeout.
  - **Exponential Backoff + Full Jitter**: `delay = random(0, min(max_cap, base * 2^retry))` kèm giới hạn `retry` (ví dụ sau N lần fail tại `CONNECTING` thì quay lại `RESOLVE` vì IP của domain có thể đã đổi do failover!).
- **Tương quan (Correlate) đa nguồn sự cố**:
  - Đồng bộ mốc thời gian 3 nguồn: **App Log** (ghi kèm `CLOCK_REALTIME` ISO-8601 + `CLOCK_MONOTONIC` ms) + **Kernel Event** (`dmesg -T` / Netlink log) + **Packet Capture** (`tcpdump -tttt -w cap.pcap`).
  - Ghép thành một timeline duy nhất theo từng millisecond để xác định ai xảy ra trước: PHY flap → Netlink `DELLINK` → App đóng socket, hay Server gửi `RST` → App kẹt không phát hiện vì thiếu timeout.
- **RCA & Regression Test**: Một báo cáo RCA chuẩn gồm: *Timeline bằng chứng → Root Cause (5 Whys) → Tác động → Fix → Regression test tự động* (script `ip netns` tái hiện đúng lỗi cũ trước khi fix và pass sau khi fix).

### Ngữ cảnh dùng trong thực tế
Xử lý sự cố ngoài hiện trường (field issue) trên hàng nghìn thiết bị IoT/gateway khi nhà mạng đổi IP, DHCP lease hết hạn, hoặc switch restart gây bão kết nối đồng thời (Thundering Herd).

### Lưu ý & Bẫy thường gặp
- **Bẫy dùng `CLOCK_REALTIME` cho timer/backoff**: Khi NTP/PTP nhảy giờ ngược hoặc nhảy tiến vài năm lúc boot, timer dùng `CLOCK_REALTIME` sẽ đóng băng hoặc nổ sớm → **luôn dùng `CLOCK_MONOTONIC`** cho mọi timeout/backoff.
- **Bẫy cache DNS vĩnh viễn**: Không phân giải lại tên miền khi kết nối chết làm daemon bám mãi vào IP cũ của server đã die.

---

## Kinh nghiệm nâng cao & Đào sâu

Khi throughput đạt ngưỡng Gbps hoặc latency cần xuống mức microsecond, ứng dụng phải tối ưu ở tầng kernel datapath và NIC:

| Kỹ thuật | Bản chất & Lợi ích | Khi nào dùng / Lưu ý |
|---|---|---|
| **eBPF / XDP** | Chạy bytecode kiểm chứng an toàn ngay tại driver NIC (XDP) **trước khi cấp phát `sk_buff`**. Có thể `XDP_DROP` (chống DDoS hàng chục Mpps), `XDP_TX`, `XDP_REDIRECT`. | Cần lọc/forward tốc độ cực cao; debug bằng `bpftool prog show` & tracepipe. |
| **Traffic Shaping (`tc`)** | Quản lý hàng đợi egress: **HTB** (Hierarchy Token Bucket) giới hạn/chia băng thông theo class; **FQ-CoDel** kiểm soát hàng đợi chủ động, triệt tiêu **bufferbloat** (giảm latency tail khi đường truyền bão hòa). | Gateway/router ưu tiên gói điều khiển/VoIP trước gói tải firmware. |
| **Hardware Offload** | Đẩy việc cắt/ghép gói & tính checksum xuống phần cứng NIC: **TSO/GSO** (segmentation lúc gửi), **GRO** (gộp gói lúc nhận), **TX/RX Checksum Offload** (`ethtool -k eth0`). | **Bẫy kinh điển**: `tcpdump` bắt gói *trước* khi NIC tính checksum/TSO nên thường hiện "bad checksum" hoặc frame > 1500B trên chiều TX — đó là bình thường! |

**Phương pháp Benchmark chuẩn (Before vs After)**:
1. **Cô lập môi trường**: Tắt CPU frequency scaling (`performance` governor), pin IRQ NIC vào 1 core và app vào core khác (`taskset`, `/proc/irq/<n>/smp_affinity`).
2. **Đo đủ 3 trục song song**:
   - *Throughput*: `iperf3 -c <ip> -t 30 -P 4`
   - *Latency (đặc biệt p99/p99.9, không chỉ trung bình!)*: `sockperf ping-pong` hoặc `netperf -t TCP_RR -- -o min_latency,mean_latency,p99_latency`
   - *CPU & SoftIRQ*: `mpstat -P ALL 1` (chú ý cột `%soft` — nghẽn ở `NET_RX` SoftIRQ) và `perf top` / `ethtool -S eth0` (kiểm tra `rx_missed_errors`, `rx_dropped`).
3. **Thay đổi đúng 1 biến mỗi lần đo** (ví dụ bật `tc qdisc replace dev eth0 root fq_codel`), lặp lại ít nhất 3 lần để xác nhận cải thiện có ý nghĩa thống kê.

---

## Tự kiểm tra nhanh

1. Vì sao trong chương trình non-blocking TCP dùng `epoll`, một lần `send()` trả về `EAGAIN` không được coi là lỗi ngắt kết nối, còn `recv()` trả về `0` lại mang ý nghĩa hoàn toàn khác?
2. Khi Host A (`192.168.1.10/24`) gửi gói tới `8.8.8.8` qua Gateway `192.168.1.1`, địa chỉ MAC đích trong Ethernet frame rời khỏi Host A là của ai? Địa chỉ IP đích có đổi qua router không (giả sử chưa bật NAT)?
3. Tại sao khi viết daemon theo dõi mạng bằng `NETLINK_ROUTE`, bạn phải `bind()` vào multicast group **trước** khi gửi `RTM_GETLINK` (`NLM_F_DUMP`), và phải làm gì nếu `recv()` trả về `ENOBUFS`?
4. Trong bài toán hàng nghìn thiết bị nhúng cùng mất kết nối khi server restart, chuyện gì xảy ra nếu chỉ dùng Exponential Backoff mà quên **Jitter**?
5. Bạn chạy `tcpdump -ni eth0` trên board và thấy gói TX hiện `length 4380` (> MTU 1500) kèm cảnh báo `cksum incorrect` — đây là lỗi driver hay hiện tượng bình thường? Dùng lệnh gì để xác minh?

---

[Trang chính](../../README.md) · [Lập trình và vận hành mạng](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 07.03](../03-service-firewall/README.md) · [Chọn phần tiếp theo](../../ROADMAP.md)
