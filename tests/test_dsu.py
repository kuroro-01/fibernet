from fibernet.dsu import DisjointSetUnion


def main() -> None:
    dsu = DisjointSetUnion(5)
    assert dsu.components == 5

    # Hợp các cạnh tạo thành 2 cụm: {0, 1, 2} và {3, 4}
    assert dsu.union(0, 1) is True
    assert dsu.union(1, 2) is True
    assert dsu.union(3, 4) is True
    assert dsu.components == 2

    # Cạnh làm phát sinh chu trình phải trả về False
    assert dsu.union(0, 2) is False
    assert dsu.connected(0, 2) is True
    assert dsu.connected(0, 4) is False
    assert dsu.component_size(2) == 3
    assert dsu.component_size(4) == 2

    # Nối 2 cụm thành 1 cây khung (5 đỉnh -> 4 cạnh được chọn)
    assert dsu.union(2, 3) is True
    assert dsu.components == 1
    assert dsu.component_size(0) == 5

    # Kiểm tra bất biến: mọi đỉnh đều có cùng gốc
    roots = {dsu.find(i) for i in range(5)}
    assert len(roots) == 1

    # Kiểm tra biên
    try:
        dsu.find(5)
        assert False, "Phải báo IndexError"
    except IndexError:
        pass

    print("OK - DisjointSetUnion vượt qua toàn bộ kiểm thử.")


if __name__ == "__main__":
    main()