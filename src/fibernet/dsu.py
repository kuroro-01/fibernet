from __future__ import annotations


class DisjointSetUnion:
    """Cấu trúc dữ liệu Union-Find (Path Compression + Union by Size)."""

    def __init__(self, n: int) -> None:
        if n < 0:
            raise ValueError("Số đỉnh n phải >= 0")
        self.parent: list[int] = list(range(n))
        self.size: list[int] = [1] * n
        self.components: int = n

    def find(self, x: int) -> int:
        """Tìm đại diện (gốc) của x kèm nén đường đi."""
        self._check_node(x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]

        # Nén đường đi lặp (tránh RecursionError khi n lớn)
        curr = x
        while self.parent[curr] != curr:
            nxt = self.parent[curr]
            self.parent[curr] = root
            curr = nxt
        return root

    def union(self, a: int, b: int) -> bool:
        """Hợp hai tập chứa a và b. Trả về True nếu hợp mới, False nếu đã cùng tập."""
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a == root_b:
            return False

        # Hợp theo kích thước: gắn tập nhỏ hơn vào tập lớn hơn
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        self.components -= 1
        return True

    def connected(self, a: int, b: int) -> bool:
        return self.find(a) == self.find(b)

    def component_size(self, x: int) -> int:
        return self.size[self.find(x)]

    def _check_node(self, x: int) -> None:
        if not (0 <= x < len(self.parent)):
            raise IndexError(f"Đỉnh {x} nằm ngoài phạm vi [0, {len(self.parent) - 1}]")