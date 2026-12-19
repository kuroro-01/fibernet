from fibernet.geo import load_provinces_json
from fibernet.mst import build_complete_graph_edges, kruskal_mst, prim_mst


def main() -> None:
    provinces = load_provinces_json()
    n = len(provinces)
    assert n == 34

    edges = build_complete_graph_edges(provinces, terrain_factor=1.0)
    assert len(edges) == n * (n - 1) // 2

    res_k = kruskal_mst(n, edges, provinces=provinces)
    res_p = prim_mst(n, edges, start=0, provinces=provinces)

    # Cả hai phải tạo đúng n - 1 cạnh
    assert len(res_k.edges) == n - 1
    assert len(res_p.edges) == n - 1

    # Tổng trọng số MST của Kruskal và Prim phải khớp nhau
    assert abs(res_k.total_weight_km - res_p.total_weight_km) < 1e-6

    # Tập cạnh (u, v) phải trùng nhau
    set_k = {(e.u, e.v) for e in res_k.edges}
    set_p = {(e.u, e.v) for e in res_p.edges}
    assert set_k == set_p

    # Phải có log từng bước cho cả hai thuật toán
    assert len(res_k.steps) > n - 1
    assert len(res_p.steps) > n - 1
    assert any(s.action == "skip_cycle" for s in res_k.steps)
    assert any(s.action == "skip_visited" for s in res_p.steps)

    # Kiểm tra tỷ lệ hệ số địa hình k = 1.4
    edges_k = build_complete_graph_edges(provinces, terrain_factor=1.4)
    res_k_14 = kruskal_mst(n, edges_k, provinces=provinces)
    assert abs(res_k_14.total_weight_km - 1.4 * res_k.total_weight_km) < 1e-5

    print(
        f"OK - MST 34 tỉnh: {res_k.total_weight_km:.2f} km "
        f"| Kruskal steps={len(res_k.steps)}, skipped={res_k.skipped_edges} "
        f"| Prim steps={len(res_p.steps)}, skipped={res_p.skipped_edges}"
    )


if __name__ == "__main__":
    main()