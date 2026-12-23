# Biên soạn và dựng HTML

[Trang chính](../README.md) · [Mẫu bài học](lesson-template.md)

Từ thư mục gốc, dùng Python 3.11 trở lên và chạy hai lệnh sau.

```sh
python -m pip install -r tools/requirements.txt
python tools/build.py
```

Mở html/index.html để đọc offline. Trình dựng kiểm tra liên kết nội bộ, mã bài và dữ liệu draw.io, sau đó tạo các trang trong html/course. GitHub Pages chạy cùng lệnh trước khi xuất bản. Các trang tương tác cũ được giữ riêng trong html/interactive.html.

## Thêm hoặc sửa bài

1. Sửa Markdown trong thư mục phần tương ứng. README.md của từng bài là bản chính. Dùng đường dẫn tương đối, ghi rõ mục tiêu và điều kiện lab.
2. Khi thêm bài, cập nhật mục lục của phần, ROADMAP.md, liên kết trước và sau, cùng số lượng trên trang chính. Giữ các mã đã cấp ổn định.
3. Đặt hình trong diagrams của bài. Mở .drawio.svg bằng File → Open From → Device. Khi xuất SVG, chọn Include a copy of my diagram.
4. Chỉ tạo examples, labs và exercises.md khi có tài liệu riêng. Lab ngắn có thể đặt ngay trong bài. Ghi rõ cách chạy, kết quả dự kiến và cách hoàn tác.
5. Dựng lại HTML. Sửa từ nguồn Markdown nếu phát hiện lỗi. Các bản HTML tương tác cũ là tài liệu lưu trữ và không tự đồng bộ nội dung bài.
