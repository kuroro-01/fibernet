"""Thiết lập chung cho mọi bài kiểm thử."""
from hypothesis import HealthCheck, settings

# R4 đòi hạt giống cố định: derandomize lấy hạt giống từ chính bài kiểm thử, nên lần nào cũng sinh cùng dữ liệu.
# Bỏ hạn thời gian mỗi ca (mặc định 200 ms): máy chậm thì bài chạy lâu hơn, chứ không được hỏng.
settings.register_profile(
    "tai-lap", derandomize=True, deadline=None, suppress_health_check=(HealthCheck.too_slow,)
)
settings.load_profile("tai-lap")
