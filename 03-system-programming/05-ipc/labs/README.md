# Lab · Khi nào pipe báo EOF?

[Quay lại bài IPC](../README.md) · [Mã nguồn pipe.c](../examples/pipe.c) · [Bài tập](../exercises.md)

Cần Linux với trình biên dịch C, không cần sudo. Chạy từ thư mục chứa README của bài IPC. Nếu học qua HTML, tải pipe.c và thay examples/pipe.c bằng đường dẫn đã tải.

```sh
cc -std=c11 -Wall -Wextra -Werror examples/pipe.c -o pipe-lab
timeout 5s ./pipe-lab
echo "$?"
```

Dự đoán lần đọc thứ hai trước khi xem kết quả.

```text
Data: A
EOF: 0, exit: 0
0
```

1. Sau fork, cha và con đều có bản sao hai đầu pipe. Cha đóng đầu ghi. Con đóng đầu đọc.
2. Con gửi một byte A rồi đóng đầu ghi. Nếu con kết thúc trước khi cha đọc, byte vẫn còn trong bộ đệm.
3. Cha đọc byte A. Lần đọc tiếp theo trả 0 sau khi mọi đầu ghi đóng và bộ đệm rỗng. Nếu con chưa đóng, lần đọc này phải chờ.
4. waitpid thu trạng thái của con. Số 0 ở dòng cuối là mã thoát của lệnh timeout khi chương trình hoàn tất bình thường.

Nếu thấy mã 124, kiểm tra xem tiến trình nào còn giữ đầu ghi. Xóa tệp thực thi pipe-lab sau khi thử xong.
