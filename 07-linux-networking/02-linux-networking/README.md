# 07.02 · Linux Networking

[Trang chính](../../README.md) · [Lập trình và vận hành mạng](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 07.01](../01-mang-linux/README.md) · [07.03 →](../03-service-firewall/README.md)

> Mã đối chiếu **B11**. Số bài trong nội dung gốc thuộc bộ Basic_core. [Tra số cũ](../../DOI-CHIEU.md)

**Ôn nhanh** · TCP/IP và cổng dịch vụ (bài [24](../01-mang-linux/README.md), [25](../03-service-firewall/README.md)). **Trọng tâm thực hành** · Thiết kế giao thức trên socket.

## Hai lần send có cần hai lần recv?

TCP giữ thứ tự byte nhưng không giữ ranh giới bản tin. Gửi AB rồi CD có thể nhận A rồi BCD. Nếu mỗi bản tin dài hai byte, hãy giữ A trong bộ đệm và chỉ tách AB khi nhận thêm B.

[Đối chiếu hai lộ trình](../../DOI-CHIEU.md)

> **Mục tiêu & Bức tranh tổng thể**: Hiểu trọn vẹn hành trình gói tin từ tầng vật lý đến ứng dụng (OSI/TCP-IP), lập trình POSIX Socket chuẩn production (xử lý partial I/O, byte order, socket tuning), dịch vụ hạ tầng mạng (DHCP/DNS/Routing/NAT/Multicast), giao thức IoT/bảo mật (HTTP/MQTT/TLS) và chẩn đoán thực chiến bằng `tcpdump`/Wireshark.
> **Liên hệ MCU/FreeRTOS**: Thay vì stack nhẹ như lwIP (ít bộ đệm, zero-copy thủ công), Linux có network stack đầy đủ cực kỳ mạnh mẽ (`sk_buff`, Netfilter, Netlink, TCP congestion control) tương tác với user space chủ yếu qua giao diện POSIX Socket.

---

## Sơ đồ trực quan: Vòng đời TCP Socket Client–Server, 3-Way Handshake & Đóng gói TCP/IP

![Vòng đời TCP Socket Client–Server, 3-Way Handshake & Đóng gói TCP/IP](diagrams/11-tcp-socket-lifecycle-stack.drawio.svg)

> *Mẹo sử dụng*: File [`diagrams/11-tcp-socket-lifecycle-stack.drawio.svg`](diagrams/11-tcp-socket-lifecycle-stack.drawio.svg) là **SVG nhúng sẵn dữ liệu draw.io** — hiển thị trực tiếp trong Markdown/trình duyệt và có thể mở chỉnh sửa từng khối, mũi tên trên [app.diagrams.net](https://app.diagrams.net/), draw.io Desktop hoặc extension *Draw.io Integration* trên VS Code.

**Giải thích luồng trực quan:**
- **Hai cột trái–giữa (Đối xứng Server ↔ Client)**: Server mở `socket → bind → listen → accept`; Client gọi `getaddrinfo → socket → connect` kích hoạt **3-Way Handshake (`SYN → SYN-ACK → ACK`)**. Sau khi truyền dòng byte (`send/recv` có framing), bên chủ động đóng vào **`TIME_WAIT`** (~60s), còn bên nhận `FIN` vào **`CLOSE_WAIT`** cho tới khi tự gọi `close()`.
- **Cột phải (5 tầng TCP/IP thực dụng)**: Liên kết trực tiếp từng tầng giao thức (`L1 PHY` → `L2 MAC/VLAN/ARP` → `L3 IP/Routing/NAT` → `L4 TCP/UDP` → `L7 HTTP/MQTT/TLS`) với bộ lệnh chẩn đoán tương ứng (`ip`, `ss`, `tcpdump`).

---
<details>
<summary>Ôn lại kiến thức nền nếu cần</summary>

## 1. OSI Model, TCP/IP, MAC, IP, ARP, TCP & UDP

### Định nghĩa & Cơ chế
Mỗi tầng đóng gói (encapsulate) dữ liệu từ tầng trên bằng header riêng trước khi truyền ra cáp Ethernet/Wi-Fi:
```
[OSI 7 tầng]          [TCP/IP 4 tầng]   [PDU / Giao thức tiêu biểu]
7 Application   ┐
6 Presentation  ├─►   4 Application     HTTP, MQTT, DNS, DHCP, TLS
5 Session       ┘
4 Transport     ───►  3 Transport       TCP (Segment), UDP (Datagram) — định danh bằng Port (16-bit)
3 Network       ───►  2 Internet        IPv4/IPv6 (Packet), ICMP — định danh logic (IP), định tuyến liên mạng
2 Data Link     ┐     1 Network Access  Ethernet Frame — địa chỉ vật lý MAC (48-bit), ARP, VLAN 802.1Q
1 Physical      ┘                       Tín hiệu điện/quang/RF (PHY, MII/RGMII)
```
- **MAC vs IP**: **MAC** (Layer 2) chỉ có giá trị trong cùng **1 broadcast domain (LAN/VLAN)** và thay đổi qua mỗi router (hop-by-hop); **IP** (Layer 3) giữ nguyên từ nguồn đến đích (end-to-end, trừ khi qua NAT).
- **ARP (Address Resolution Protocol)**: Khi host A biết IP của host B (hoặc gateway) trong cùng subnet nhưng chưa biết MAC, A gửi gói **ARP Request** broadcast (`ff:ff:ff:ff:ff:ff`): *"Ai có IP X?"* → B trả lời **ARP Reply** unicast kèm MAC → lưu vào ARP cache (`ip neigh`). Trên IPv6, ARP được thay bằng **NDP** (ICMPv6).

| Tiêu chí | TCP (Transmission Control Protocol) | UDP (User Datagram Protocol) |
|---|---|---|
| Kết nối & Bản chất | Connection-oriented, **Byte Stream** (không giữ ranh giới message!) | Connectionless, **Datagram** (giữ nguyên ranh giới từng gói) |
| Header | 20–60 bytes (Seq, Ack, Flags, Window, Checksum...) | **8 bytes** (Src Port, Dst Port, Length, Checksum) |
| Độ tin cậy | Đảm bảo thứ tự, phát hiện mất gói & truyền lại (ARQ/SACK) | Best-effort (có thể mất, trùng lặp, đảo thứ tự) |
| Flow & Congestion Control | **Flow Control** (Sliding Window theo `rwnd` bên nhận) + **Congestion Control** (`cwnd`: Slow Start, Cubic, **BBR**) | Không có (ứng dụng tự xử lý nếu cần, vd: QUIC/HTTP3) |

### Ví dụ minh họa
```bash
ip link show                  # Xem MAC, MTU, trạng thái UP / LOWER_UP (Layer 1/2)
ip addr show                  # Xem IPv4/IPv6, prefix (Layer 3)
ip neigh show                 # Xem bảng ARP cache (IP <-> MAC, REACHABLE/STALE/FAILED)
```

### Ngữ cảnh dùng trong thực tế
- **TCP**: MQTT, HTTP/HTTPS, SSH, OTA firmware download — cần toàn vẹn dữ liệu tuyệt đối.
- **UDP**: Video/Audio streaming (RTP), telemetry tần số cao (mất 1 mẫu cũ thì bỏ, lấy mẫu mới nhất), DNS, DHCP, mDNS, PTP.

### Lưu ý & Bẫy thường gặp
- **Bẫy Byte Stream của TCP**: Gọi `send()` 2 lần (100 byte + 100 byte) có thể khiến bên nhận gọi `recv()` 1 lần ra **200 byte** (gộp gói - Nagle/coalescing) hoặc **50 byte** (tách gói - MTU fragmentation). Bắt buộc phải có **framing protocol** ở tầng ứng dụng (ví dụ prefix 4-byte length hoặc delimiter `\r\n`).
- **MTU & Fragmentation**: Ethernet chuẩn có MTU = 1500 bytes → payload UDP tối đa nên giữ `<= 1472 bytes` (1500 - 20 IP - 8 UDP) để tránh IP fragmentation (mất 1 mảnh là mất cả gói UDP).

---

</details>

## 2. Socket Programming (`socket`, `bind`, `listen`, `accept`, `connect`, `send`, `recv`)

### Định nghĩa & Cơ chế
Luồng syscall kinh điển của TCP Client-Server:
```
TCP Server: socket() -> setsockopt(SO_REUSEADDR) -> bind() -> listen() -> accept() -> recv()/send() -> close()
                                                                             ▲
TCP Client: socket() -------------------------------------> connect() ───────┘ -----> send()/recv() -> close()
```
- `socket(domain, type, proto)`: Tạo FD socket (`AF_INET`/`AF_INET6`, `SOCK_STREAM` cho TCP / `SOCK_DGRAM` cho UDP).
- `bind()`: Gán địa chỉ IP + Port cục bộ cho socket (Server bắt buộc; Client thường để kernel tự chọn ephemeral port).
- `listen(fd, backlog)`: Chuyển socket TCP sang trạng thái `LISTEN`, tạo 2 hàng đợi kernel: **SYN queue** (half-open) và **Accept queue** (established chờ ứng dụng lấy).
- `accept()`: Lấy 1 kết nối hoàn chỉnh từ Accept queue, trả về **FD mới** đại diện cho phiên client đó (`listen_fd` vẫn tiếp tục lắng nghe).
- `connect()`: Khởi tạo 3-way handshake (TCP) hoặc gán peer mặc định (UDP).
- `send()` / `recv()`: Ghi/đọc dữ liệu vào/từ socket buffer của kernel (tương đương `write()`/`read()` có thêm cờ như `MSG_NOSIGNAL`, `MSG_DONTWAIT`).
- **`getaddrinfo()`**: API hiện đại (thay thế `gethostbyname` lỗi thời) hỗ trợ song song IPv4/IPv6 (dual-stack) và thread-safe.

### Ví dụ minh họa — TCP Server dùng `getaddrinfo`, `SO_REUSEADDR` & vòng lặp `send_all`
```c
#include <sys/types.h>
#include <sys/socket.h>
#include <netdb.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

// Xử lý partial write: đảm bảo gửi đủ len bytes
ssize_t send_all(int fd, const void *buf, size_t len) {
    const uint8_t *p = buf;
    size_t sent = 0;
    while (sent < len) {
        ssize_t n = send(fd, p + sent, len - sent, MSG_NOSIGNAL); // Tránh SIGPIPE chết app!
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        sent += (size_t)n;
    }
    return (ssize_t)sent;
}

int create_tcp_server(const char *port) {
    struct addrinfo hints = { .ai_family = AF_UNSPEC, .ai_socktype = SOCK_STREAM, .ai_flags = AI_PASSIVE };
    struct addrinfo *res, *rp;
    if (getaddrinfo(NULL, port, &hints, &res) != 0) return -1;

    int lfd = -1, opt = 1;
    for (rp = res; rp != NULL; rp = rp->ai_next) {
        lfd = socket(rp->ai_family, rp->ai_socktype, rp->ai_protocol);
        if (lfd < 0) continue;
        setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)); // Restart server ngay dù còn TIME_WAIT
        if (bind(lfd, rp->ai_addr, rp->ai_addrlen) == 0 && listen(lfd, 128) == 0) break;
        close(lfd); lfd = -1;
    }
    freeaddrinfo(res);
    return lfd;
}
```

### Ngữ cảnh dùng trong thực tế
- Daemon điều khiển thiết bị qua LAN (JSON-RPC/gRPC/Protobuf over TCP), bridge serial-to-Ethernet trên gateway công nghiệp.

### Lưu ý & Bẫy thường gặp
- **Bẫy `SIGPIPE`**: Ghi vào socket mà bên kia đã đóng (`RST`) khiến kernel bắn `SIGPIPE` **giết chết tiến trình ngay lập tức** nếu không xử lý! Luôn dùng cờ `MSG_NOSIGNAL` trong `send()` hoặc `signal(SIGPIPE, SIG_IGN)`.
- **Bẫy quên `SO_REUSEADDR`**: Restart server ngay khi có client cũ đang ở `TIME_WAIT` sẽ lỗi `EADDRINUSE`.
- **`recv()` trả về `0`**: Không phải lỗi, mà là **peer đã đóng chiều ghi (nhận gói `FIN`)** — phải đóng socket và dọn tài nguyên, nếu không sẽ tạo ra vô hạn kết nối `CLOSE_WAIT` và cạn FD!

---

## 3. Byte Order, TCP Handshake, Socket Buffer & Keepalive

### Định nghĩa & Cơ chế
- **Byte Order (Endianness)**: CPU x86 và ARM Linux thường là **Little-Endian**, còn chuẩn mạng (Network Byte Order) là **Big-Endian**. Bắt buộc chuyển đổi port/IP và trường số nguyên trong giao thức binary:
  - `htons()` / `ntohs()`: 16-bit (Port).
  - `htonl()` / `ntohl()`: 32-bit (IPv4 address). (Với 64-bit dùng `htobe64()`/`be64toh()` từ `<endian.h>`).
- **TCP Handshake & Teardown**:
  ```
  [3-Way Handshake]                        [4-Way Close]
  Client              Server               Active Closer        Passive Closer
    │ ── SYN (seq=x) ──► │                    │ ──── FIN ────► │
    │ ◄─ SYN-ACK(y,x+1)─ │                    │ ◄─── ACK ───── │ (Passive vào CLOSE_WAIT)
    │ ── ACK (y+1) ────► │ (ESTABLISHED)      │ ◄─── FIN ───── │ (Khi Passive gọi close())
                                              │ ──── ACK ────► │ (Active vào TIME_WAIT 2*MSL = 60s)
  ```
  - **`TIME_WAIT`** (60s trên Linux): Giữ ở bên **chủ động đóng trước** nhằm (1) đảm bảo gói ACK cuối đến nơi nếu bị rớt, (2) không để gói tin trễ cũ của kết nối trước trộn vào kết nối mới dùng lại cùng cặp 4-tuple.
  - **`CLOSE_WAIT`**: Bên bị động đã nhận `FIN` nhưng **ứng dụng chưa gọi `close()`** → dấu hiệu kinh điển của **bug rò rỉ FD (socket leak)**!
- **Socket Buffer (`SO_RCVBUF` / `SO_SNDBUF`)**:
  - Kernel cấp bộ đệm nhận/gửi cho mỗi socket để hấp thụ burst và tính **BDP (Bandwidth-Delay Product = Bandwidth × RTT)**.
  - Linux tự động điều chỉnh (auto-tuning) trong dải `net.ipv4.tcp_rmem` / `tcp_wmem` (`min default max`) và bị chặn trần bởi `net.core.rmem_max` / `wmem_max`. Lưu ý: gọi `setsockopt(SO_RCVBUF)` thủ công sẽ **tắt auto-tuning** của kernel cho socket đó!
- **TCP Keepalive**: Mặc định TCP **không** gửi gói thăm dò nếu kết nối rảnh → nếu cáp Ethernet bị rút đột ngột (half-open connection), ứng dụng treo vĩnh viễn không biết! Bật `SO_KEEPALIVE` kết hợp 3 tham số:
  - `TCP_KEEPIDLE`: Thời gian rảnh trước khi gửi gói probe đầu tiên (mặc định 7200s = 2 giờ, quá dài cho Embedded!).
  - `TCP_KEEPINTVL`: Chu kỳ giữa các gói probe tiếp theo (mặc định 75s).
  - `TCP_KEEPCNT`: Số probe thất bại liên tiếp trước khi ngắt kết nối và báo `ETIMEDOUT` (mặc định 9).

### Ví dụ minh họa
```c
#include <netinet/tcp.h>
// Phát hiện đứt cáp sau: 10s + 3s * 3 = 19 giây
void enable_fast_keepalive(int fd) {
    int yes = 1, idle = 10, intvl = 3, cnt = 3;
    setsockopt(fd, SOL_SOCKET,  SO_KEEPALIVE,  &yes,   sizeof(yes));
    setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,  &idle,  sizeof(idle));
    setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL, &intvl, sizeof(intvl));
    setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,   &cnt,   sizeof(cnt));
    // Tùy chọn bổ sung cực mạnh trên Linux: báo lỗi nếu gói DATA gửi đi không có ACK sau 15s
    int user_to = 15000; // ms
    setsockopt(fd, IPPROTO_TCP, TCP_USER_TIMEOUT, &user_to, sizeof(user_to));
}
```
```bash
# Kiểm tra trạng thái TCP (tìm TIME_WAIT / CLOSE_WAIT) và xem buffer sysctl
ss -tanp
sysctl net.core.rmem_max net.ipv4.tcp_rmem
```

### Ngữ cảnh dùng trong thực tế
- Thiết bị IoT kết nối mạng 4G/LTE hoặc Wi-Fi không ổn định: kết hợp `TCP_KEEPALIVE` + `TCP_USER_TIMEOUT` + Application-level Ping/Pong để phát hiện đứt kết nối trong < 15 giây và tự động reconnect theo exponential backoff.

### Lưu ý & Bẫy thường gặp
- `TCP_KEEPALIVE` chỉ kích hoạt khi kết nối **hoàn toàn rảnh**; nếu ứng dụng đang có dữ liệu chưa được ACK trong send buffer, kernel dùng cơ chế **TCP retransmission timeout (RTO)** (mặc định retry ~15 phút mới bỏ cuộc!). Vì vậy trên Linux, **`TCP_USER_TIMEOUT`** là mảnh ghép bắt buộc song hành cùng Keepalive.
- Trên Linux, khi bạn gọi `setsockopt(SO_RCVBUF, val)`, kernel tự **nhân đôi** giá trị (để tính thêm overhead của `struct sk_buff`) và giới hạn bởi `2 * rmem_max`.

---

## 4. Multicast, Broadcast, DHCP, DNS, Routing & NAT

### Định nghĩa & Cơ chế
- **Broadcast** (`255.255.255.255` hoặc địa chỉ broadcast subnet vd `192.168.1.255`): Mọi thiết bị trong cùng LAN đều phải nhận và xử lý (tốn CPU). Router không chuyển tiếp broadcast. Cần bật `SO_BROADCAST` trước khi gửi.
- **Multicast** (dải IPv4 `224.0.0.0/4`, MAC `01:00:5e:...`): Chỉ những thiết bị **đăng ký tham gia nhóm** mới nhận gói tin. Thiết bị báo cho switch/router biết nhóm muốn nghe qua giao thức **IGMP** (IPv4) / **MLD** (IPv6). Trong C, ứng dụng dùng `setsockopt(IPPROTO_IP, IP_ADD_MEMBERSHIP, &mreq)`.
- **DHCP (UDP 67/68)**: Cấp phát tự động IP, subnet mask, default gateway, DNS qua quy trình **DORA** (Discover [broadcast] → Offer → Request → Ack).
- **DNS (UDP/TCP 53)**: Phân giải tên miền ↔ IP. Trên Linux, glibc tra theo `/etc/nsswitch.conf` (`/etc/hosts` trước, rồi DNS server trong `/etc/resolv.conf`).
- **Routing & LPM (Longest Prefix Match)**: Với mỗi gói tin cần gửi đi, kernel tra bảng định tuyến (`ip route`). Nếu nhiều route cùng khớp IP đích, kernel luôn chọn route có **prefix length dài nhất** (cụ thể nhất, ví dụ `/24` thắng `/16`, thắng default route `0.0.0.0/0`). Bật chuyển tiếp gói giữa các interface bằng `net.ipv4.ip_forward=1`.
- **NAT (Network Address Translation — thực hiện bởi Netfilter/conntrack)**:
  - **SNAT / Masquerade**: Đổi **IP nguồn** (thường kèm port - NAPT) của gói đi ra Internet (Masquerade là SNAT tự động lấy IP động của cổng WAN).
  - **DNAT (Port Forwarding)**: Đổi **IP/Port đích** của gói đi vào (ví dụ chuyển cổng 8080 trên Router vào IP nội bộ `192.168.10.5:80`).

### Ví dụ minh họa
```c
// Tham gia nhóm Multicast 239.255.0.1 để nhận dữ liệu discovery (UDP)
#include <arpa/inet.h>
#include <netinet/in.h>

void join_multicast(int udp_fd, const char *mcast_ip) {
    struct ip_mreq mreq = {0};
    mreq.imr_multiaddr.s_addr = inet_addr(mcast_ip);    // "239.255.0.1"
    mreq.imr_interface.s_addr = htonl(INADDR_ANY);      // Hoặc IP interface cụ thể
    setsockopt(udp_fd, IPPROTO_IP, IP_ADD_MEMBERSHIP, &mreq, sizeof(mreq));
}
```
```bash
# Kiểm tra quyết định định tuyến LPM của kernel cho 1 IP đích
ip route get 8.8.8.8

# Cấu hình Linux làm Router NAT Masquerade bằng nftables (hiện đại thay iptables)
sudo sysctl -w net.ipv4.ip_forward=1
sudo nft add table ip nat
sudo nft 'add chain ip nat postrouting { type nat hook postrouting priority 100 ; }'
sudo nft add rule ip nat postrouting oifname "eth0" masquerade
```

### Ngữ cảnh dùng trong thực tế
- **Multicast**: mDNS/Avahi tìm thiết bị trong LAN (`224.0.0.251`), DDS/ROS2 discovery trên robot, đồng bộ thời gian PTP (`224.0.1.129`), phân phối camera IP.
- **Routing + NAT**: Embedded Linux đóng vai trò Cellular/Wi-Fi Gateway (modem 4G `wwan0` làm WAN, `eth0`/`wlan0` cấp DHCP cho cảm biến nội bộ và Masquerade ra Cloud).

### Lưu ý & Bẫy thường gặp
- **Multicast trên hệ thống nhiều NIC (`eth0`, `wlan0`)**: Nếu đặt `imr_interface = INADDR_ANY`, kernel có thể gửi IGMP Join ra nhầm interface theo default route! Luôn chỉ định rõ IP/index của interface (`struct ip_mreqn`).
- **Reverse Path Filtering (`rp_filter`)**: Linux mặc định bật strict `rp_filter` → tự động âm thầm drop gói tin đến trên interface không khớp đường về trong bảng routing (rất hay gặp khi lab multi-homed hoặc VPN). Kiểm tra `sysctl net.ipv4.conf.all.rp_filter`.

---

## 5. HTTP, MQTT, TLS, Wireshark & `tcpdump`

### Định nghĩa & Cơ chế
- **HTTP (1.1 / 2 / 3)**: Mô hình Request-Response stateless. Embedded thường dùng RESTful HTTP (cURL/libcurl) cho OTA download, cấu hình thiết bị, gửi batch log.
- **MQTT (Message Queuing Telemetry Transport)**: Giao thức Pub/Sub siêu nhẹ (header tối thiểu **2 bytes**) trên nền TCP (cổng 1883 / TLS 8883), tiêu chuẩn vàng cho IoT/Embedded:
  - **Broker** (Mosquitto, EMQX): Trung gian định tuyến message theo **Topic** phân cấp (`factory/line1/temp`, wildcard `+`, `#`).
  - **3 mức QoS**:
    - **QoS 0** (*At most once*): Fire-and-forget (1 gói `PUBLISH`), không đảm bảo.
    - **QoS 1** (*At least once*): `PUBLISH` ↔ `PUBACK`, đảm bảo đến nhưng có thể **trùng lặp** → ứng dụng phải xử lý idempotent.
    - **QoS 2** (*Exactly once*): Handshake 4 bước (`PUBLISH` → `PUBREC` → `PUBREL` → `PUBCOMP`), chính xác tuyệt đối nhưng độ trễ/overhead cao nhất.
  - **LWT (Last Will and Testament)**: Thiết bị đăng ký sẵn "di chúc" khi `CONNECT`; nếu thiết bị mất kết nối đột ngột (mất điện, đứt mạng) quá thời gian Keepalive, Broker tự động publish LWT tới topic trạng thái (vd `device/01/status = offline`).
- **TLS (Transport Layer Security — chuẩn hiện nay TLS 1.3)**:
  - **Handshake** (TLS 1.3 rút gọn còn **1-RTT**): Thương lượng cipher suite, trao đổi khóa bất đối xứng (ECDHE cho Forward Secrecy), xác thực chứng chỉ server qua chuỗi CA, rồi chuyển sang mã hóa đối xứng tốc độ cao (AES-GCM / ChaCha20-Poly1305).
  - **mTLS (Mutual TLS)**: Xác thực **2 chiều** — không chỉ client xác thực server, mà server cũng xác thực **client certificate** (thường lưu private key trong TPM/SE050/TrustZone của thiết bị nhúng) → chuẩn bắt buộc cho AWS IoT Core / Azure IoT.
- **`tcpdump` & Wireshark**:
  - `tcpdump`: Bắt gói tin trực tiếp trên board Embedded Linux (chạy CLI nhẹ, dùng BPF filter ngay ở kernel), lưu ra file `.pcap`.
  - **Wireshark**: Phân tích trực quan file `.pcap` trên PC (giải mã giao thức sâu, theo dõi TCP Stream, vẽ biểu đồ RTT/Retransmission, giải mã TLS bằng `SSLKEYLOGFILE`).

### Ví dụ minh họa — Bắt gói thực chiến trên board nhúng bằng `tcpdump`
```bash
# Bắt gói TCP cổng 8883 (MQTTS) trên eth0, không phân giải DNS (-n), giữ nguyên full payload (-s 0), ghi file
sudo tcpdump -i eth0 -nn -s 0 'tcp port 8883' -w /tmp/mqtts.pcap

# Chẩn đoán nhanh TCP handshake / RST / Retransmission trực tiếp trên console
sudo tcpdump -i eth0 -nn 'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'

# Stream trực tiếp từ board qua SSH mở bằng Wireshark trên PC (không cần ổ cứng lưu pcap trên board!)
ssh root@192.168.1.50 "tcpdump -i eth0 -U -s 0 -w - 'not port 22'" | wireshark -k -i -
```

### Ngữ cảnh dùng trong thực tế
- Thiết bị gateway công nghiệp kết nối AWS IoT qua **MQTT over mTLS** (QoS 1 + LWT + Retained Message), tải firmware OTA qua **HTTPS (TLS 1.3)** có kiểm tra chữ ký số; khi khách hàng báo rớt gói hiện trường, kỹ sư kéo pcap bằng `tcpdump` và phân tích TCP Window / RST / TLS Alert trên Wireshark.

### Lưu ý & Bẫy thường gặp
- **Bẫy đồng hồ sai trên thiết bị nhúng khi chạy TLS**: Board không có pin RTC khởi động ở năm `1970-01-01` → xác thực chứng chỉ TLS thất bại hoàn toàn (`certificate is not yet valid`)! Phải đồng bộ NTP (`chrony`/`systemd-timesyncd`) trước khi kết nối TLS.
- **Overhead TLS trên CPU yếu**: Chọn **ECDSA (P-256)** thay vì RSA-2048/4096 để giảm thời gian TLS handshake hàng chục lần, và tận dụng crypto accelerator phần cứng (CAAM/CE/AES-NI) nếu SoC hỗ trợ.

---

## Kinh nghiệm nâng cao & Đào sâu

1. **Quy trình chẩn đoán sự cố mạng theo tầng (Bottom-Up)**:
   - Tầng 1/2: `ip link` (`LOWER_UP`?), `ethtool eth0` (speed, duplex, `rx_crc_errors`), `ip neigh` (ARP có `FAILED` không?).
   - Tầng 3: `ip addr`, `ip route get <dst>`, `ping` gateway vs đích.
   - Tầng 4: `ss -lntup` (app có đang listen đúng IP/port không?), `ss -ti` (xem trực tiếp `rtt`, `cwnd`, `retrans` của từng kết nối TCP), kiểm tra firewall (`nft list ruleset`).
   - Tầng 7: `tcpdump` tại cả 2 đầu để xác định lỗi do mạng rơi gói, NAT/firewall chặn, hay app gửi `RST`/timeout.
2. **Đường đi gói tin trong Linux Kernel (`NAPI` & `sk_buff`)**:
   - Khi lưu lượng lớn, NIC không bắn 1 IRQ/gói tin (gây interrupt storm) mà chuyển sang chế độ **NAPI polling** (tắt IRQ, SoftIRQ `NET_RX` kéo hàng loạt gói từ DMA ring buffer vào `struct sk_buff`). Xem thống kê drop ở tầng SoftIRQ trong `/proc/net/softnet_stat` (cột 2 = số gói bị rơi vì quá tải `netdev_max_backlog`).
3. **Bật TCP BBR cho kết nối di động/WAN**:
   - Thuật toán mặc định `cubic` giảm mạnh băng thông ngay khi thấy mất gói ngẫu nhiên trên mạng 4G/Wi-Fi. Bật `net.ipv4.tcp_congestion_control=bbr` (kèm `fq` qdisc) cải thiện rõ rệt thông lượng và giảm bufferbloat trên thiết bị IoT/camera truyền tải qua WAN.

---

## Tự kiểm tra nhanh

1. **TCP Framing**: Vì sao một lần `send(1024)` ở client không đảm bảo `recv()` ở server trả về đúng 1024 bytes? Cách xử lý đúng ở tầng ứng dụng là gì?
2. **Chẩn đoán trạng thái socket**: Chạy `ss -tan` thấy hàng trăm kết nối ở trạng thái `CLOSE_WAIT` trên server của bạn — lỗi nằm ở phía mạng, phía client, hay code server của bạn? Giải thích.
3. **Đứt mạng im lặng**: Tại sao chỉ bật `SO_KEEPALIVE` với giá trị mặc định trên Linux là không đủ để phát hiện đứt cáp mạng nhanh, và `TCP_USER_TIMEOUT` bổ sung vai trò gì?
4. **Routing & ARP**: Khi máy `192.168.1.10/24` gửi gói tin tới `8.8.8.8` qua gateway `192.168.1.1`, địa chỉ **MAC đích** và **IP đích** trong Ethernet Frame rời khỏi card mạng của máy `192.168.1.10` là gì?

---

[Trang chính](../../README.md) · [Lập trình và vận hành mạng](../README.md) · [Lộ trình](../../ROADMAP.md) · [← 07.01](../01-mang-linux/README.md) · [07.03 →](../03-service-firewall/README.md)
