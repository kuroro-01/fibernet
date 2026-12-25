"""Thiết lập chung cho mọi bài kiểm thử."""
from hypothesis import settings

# R4 đòi hạt giống cố định: derandomize lấy hạt giống từ chính bài kiểm thử, nên lần nào cũng sinh cùng dữ liệu.
settings.register_profile("tai-lap", derandomize=True)
settings.load_profile("tai-lap")
