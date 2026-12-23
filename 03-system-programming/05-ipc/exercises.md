# Bài tập · Vòng đời đầu ghi

[Lab](labs/README.md) · [Bài IPC](README.md)

1. Trên bản sao của chương trình, bỏ riêng lệnh đóng đầu ghi ở tiến trình cha. Dùng lại lệnh timeout trong lab. Dự đoán mã thoát.
2. Giữ nguyên chương trình gốc nhưng cho con chờ một giây ngay sau khi gửi byte. Lần đọc nào có thể phải chờ con đóng đầu ghi?
3. So sánh với hàng đợi FreeRTOS. Hàng đợi rỗng có cho biết tác vụ sản xuất đã kết thúc không?

<details>
<summary>Đối chiếu lời giải</summary>

1. Mã 124 khi hết thời gian. Cha tự giữ một đầu ghi nên chưa nhận được EOF dù con đã thoát.
2. Lần đọc thứ hai chờ nếu cha đọc hết dữ liệu trong lúc con còn giữ đầu ghi.
3. Không. Cần quy ước kết thúc, ví dụ bản tin cuối. Pipe có cơ chế EOF dựa trên số tham chiếu còn mở.

</details>
