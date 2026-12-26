# Nhánh `gh-pages`: trang chạy FiberNet trong trình duyệt

Nhánh này chỉ có một trang, `index.html`. Khi GitHub Pages bật cho nhánh này, trang ở địa chỉ https://kuroro-01.github.io/fibernet/

Trang tải Python (Pyodide) và mã của đúng một commit trên `main`, rồi chạy cả ứng dụng trong trình duyệt; không có máy chủ.

Đừng sửa tay `index.html`. Tạo lại bằng lệnh dưới đây, đứng ở nhánh `main` tại commit cần đưa lên (commit đó phải đã có trên GitHub), rồi chép tệp sang nhánh này, commit và đẩy:

    python scripts/make_online_page.py <mã commit đủ 40 ký tự> index.html

Giải thích đầy đủ: mục "Bản chạy online" trong README của nhánh `main`.

Tệp `.nojekyll` để GitHub Pages phát tệp nguyên trạng, không chạy Jekyll.
