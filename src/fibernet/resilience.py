"""Thiệt hại khi đứt một tuyến, mạng dự phòng và thêm r tuyến (vai trò 2: F3, F4, F5)."""
from __future__ import annotations

import heapq
import math
import statistics
from collections import deque

from fibernet.mst import Edge

_LAMBDAS = (0.0, 0.125, 0.25, 0.5, 1.0, 2.0, 4.0)

# Một tuyến ngoài cây kèm mặt nạ bit các cạnh cây mà nó che: bit v ứng với cạnh (cha của v, v).
_Link = tuple[Edge, int]


class NoBackupError(ValueError):
    """Không thể có mạng 2-liên thông cạnh: tuyến `edge` là cầu của chính đồ thị các tuyến được phép."""

    def __init__(self, edge: Edge) -> None:
        super().__init__(f"Không thể dự phòng: tuyến {edge.u} - {edge.v} là đường nối duy nhất giữa hai phần của mạng.")
        self.edge = edge


def _by_weight(edge: Edge) -> tuple[float, int, int]:
    """Khóa (w, u, v). Viết mọi tuyến theo u < v thì kết quả không phụ thuộc cách ghi dữ liệu."""
    return edge.weight_km, edge.u, edge.v


def _total_weight(links: list[_Link]) -> float:
    return math.fsum(edge.weight_km for edge, _ in links)


def _check_input(num_nodes: int, center: int = 0) -> None:
    if num_nodes < 1:
        raise ValueError("Số điểm phải từ 1 trở lên.")
    if not 0 <= center < num_nodes:
        raise ValueError(f"Trung tâm phải nằm trong khoảng 0 đến {num_nodes - 1}.")


def _adjacency_list(num_nodes: int, edges: list[Edge]) -> list[list[tuple[int, int]]]:
    """Danh sách kề: với mỗi điểm, các cặp (điểm kề, số thứ tự tuyến)."""
    adj: list[list[tuple[int, int]]] = [[] for _ in range(num_nodes)]
    for i, edge in enumerate(edges):
        adj[edge.u].append((edge.v, i))
        adj[edge.v].append((edge.u, i))
    return adj


def edge_failures(num_nodes: int, edges: list[Edge], center: int) -> list[list[int]]:
    """Với mỗi tuyến (đúng thứ tự `edges`): các điểm mất đường tới trung tâm khi tuyến đó đứt, tăng dần.

    Một lượt DFS low-link từ trung tâm, không đệ quy. Cạnh cây DFS (p, v) là cầu khi low(v) > tin(p); phần
    mất kết nối là cây con của v, tức đoạn cuối của thứ tự thăm lúc v được duyệt xong.
    Thời gian O(n + m) cộng phần in danh sách, xấu nhất O(n² log n) (mạng là đường thẳng). Bộ nhớ O(n² + m).
    """
    _check_input(num_nodes, center)
    adj = _adjacency_list(num_nodes, edges)
    lost: list[list[int]] = [[] for _ in edges]
    tin = [-1] * num_nodes
    low = [0] * num_nodes
    tin[center] = 0
    order = [center]
    stack = [(center, -1, iter(adj[center]))]
    while stack:
        v, via, neighbours = stack[-1]
        for w, i in neighbours:
            if i == via:  # so theo số tuyến, không theo điểm cha, để hai tuyến trùng đầu mút không bị coi là cầu
                continue
            if tin[w] < 0:
                tin[w] = low[w] = len(order)
                order.append(w)
                stack.append((w, i, iter(adj[w])))
                break
            low[v] = min(low[v], tin[w])
        else:
            stack.pop()
            if stack:
                parent = stack[-1][0]
                low[parent] = min(low[parent], low[v])
                if low[v] > tin[parent]:
                    lost[via] = sorted(order[tin[v]:])
    if len(order) < num_nodes:
        raise ValueError("Mạng không liên thông: có điểm không nối tới trung tâm.")
    return lost


def edge_failures_bfs(num_nodes: int, edges: list[Edge], center: int) -> list[list[int]]:
    """Bản cơ sở để đối chứng và đo: bỏ từng tuyến rồi duyệt theo chiều rộng từ trung tâm.

    Mỗi lượt duyệt dừng khi đã tới đủ n điểm. Thời gian xấu nhất O(m(n + m)), bộ nhớ O(n + m) chưa kể kết quả.
    """
    _check_input(num_nodes, center)
    adj = _adjacency_list(num_nodes, edges)

    def unreached(removed: int) -> list[int]:
        seen = [False] * num_nodes
        seen[center] = True
        reached = 1
        queue = deque([center])
        while queue and reached < num_nodes:
            for w, i in adj[queue.popleft()]:
                if i != removed and not seen[w]:
                    seen[w] = True
                    reached += 1
                    queue.append(w)
        return [v for v in range(num_nodes) if not seen[v]]

    if unreached(-1):
        raise ValueError("Mạng không liên thông: có điểm không nối tới trung tâm.")
    return [unreached(i) for i in range(len(edges))]


def _rooted_tree(num_nodes: int, tree: list[Edge], center: int) -> tuple[list[int], list[int], list[int], list[int]]:
    """Đặt gốc cây tại trung tâm: (thứ tự duyệt trước, cha, cỡ cây con s(v), mặt nạ up(v) các cạnh từ gốc tới v)."""
    _check_input(num_nodes, center)
    adj: list[list[int]] = [[] for _ in range(num_nodes)]
    for edge in tree:
        adj[edge.u].append(edge.v)
        adj[edge.v].append(edge.u)
    for neighbours in adj:
        neighbours.sort(reverse=True)  # ngăn xếp lấy từ cuối, nên điểm số nhỏ được thăm trước
    parent = [-1] * num_nodes
    up = [0] * num_nodes
    order: list[int] = []
    stack = [center]
    while stack and len(order) < num_nodes:
        v = stack.pop()
        order.append(v)
        for w in adj[v]:
            if w != parent[v]:
                parent[w] = v
                up[w] = up[v] | 1 << w
                stack.append(w)
    if len(tree) != num_nodes - 1 or len(set(order)) != num_nodes:
        raise ValueError("Cây khung không hợp lệ: phải có n - 1 tuyến và nối mọi điểm.")
    size = [1] * num_nodes
    for v in reversed(order[1:]):
        size[parent[v]] += size[v]
    return order, parent, size, up


def _links_outside_tree(edges: list[Edge], tree: list[Edge], up: list[int]) -> list[_Link]:
    """Các tuyến ngoài cây theo (w, u, v), kèm mặt nạ P(x, y) = up(x) xor up(y)."""
    in_tree = {frozenset((edge.u, edge.v)) for edge in tree}
    return [(e, up[e.u] ^ up[e.v]) for e in sorted(edges, key=_by_weight) if frozenset((e.u, e.v)) not in in_tree]


def _greedy_cover(links: list[_Link], need: int, penalty: float) -> list[_Link]:
    """COVER(N, λ): tham lam phủ tập, mỗi lần lấy tuyến có (w + λ) / số cạnh mới che được nhỏ nhất.

    Tỷ số của một tuyến chỉ tăng khi N co lại, nên đống ưu tiên tính lại muộn cho đúng tuyến mà quét toàn bộ sẽ chọn.
    Mọi cạnh trong `need` phải có tuyến che được. Thời gian xấu nhất O(nm(log m + ⌈n/64⌉)), bộ nhớ O(m⌈n/64⌉).
    """
    heap = [((e.weight_km + penalty) / (mask & need).bit_count(), i) for i, (e, mask) in enumerate(links) if mask & need]
    heapq.heapify(heap)
    chosen: list[_Link] = []
    while need:
        ratio, i = heapq.heappop(heap)
        edge, mask = links[i]
        gain = (mask & need).bit_count()
        if gain == 0:
            continue
        current = (edge.weight_km + penalty) / gain
        if current > ratio:
            heapq.heappush(heap, (current, i))
            continue
        chosen.append(links[i])
        need &= ~mask
    return chosen


def _drop_redundant_links(chosen: list[_Link], need: int) -> list[_Link]:
    """Bỏ các tuyến thừa (đắt trước) mà vẫn che hết `need`. Thời gian O(k²) phép trên mặt nạ."""
    kept = sorted(chosen, key=lambda link: _by_weight(link[0]), reverse=True)
    i = 0
    while i < len(kept):
        others = 0
        for j, (_, mask) in enumerate(kept):
            if j != i:
                others |= mask
        if need & ~others:
            i += 1
        else:
            del kept[i]
    return kept


def two_edge_connected(num_nodes: int, edges: list[Edge], tree: list[Edge]) -> list[Edge]:
    """F3: mạng 2-liên thông cạnh rẻ (không chắc tối ưu), toàn bộ tuyến xếp theo (w, u, v).

    Đồ thị các tuyến được phép phải liên thông; `tree` là cây khung nhỏ nhất của nó (cây khác vẫn cho mạng đúng,
    nhưng mất tỷ số xấp xỉ đã chứng minh). Phủ mọi cạnh cây bằng COVER với vài giá trị λ, bỏ tuyến thừa, đổi tuyến;
    so với vòng khép kín 2-opt rồi lấy mạng rẻ hơn. Thời gian xấu nhất: mỗi lượt đổi tuyến thử m tuyến, mỗi lần kiểm
    lại O(n) cạnh, mỗi cạnh O(n), tức O(mn²); mỗi lượt 2-opt O(n³). Số lượt chỉ biết là hữu hạn (tổng giảm ngặt),
    chưa có cận đa thức. Bộ nhớ O(n² + m⌈n/64⌉).
    """
    order, parent, _, up = _rooted_tree(num_nodes, tree, 0)
    links = _links_outside_tree(edges, tree, up)
    covered = 0
    for _, mask in links:
        covered |= mask
    every = (1 << num_nodes) - 2  # mọi cạnh cây: bit 1 đến n-1, vì gốc là điểm 0
    bridges = [e for e in tree if not covered & (1 << (e.u if parent[e.u] == e.v else e.v))]
    if bridges:
        raise NoBackupError(min(bridges, key=_by_weight))

    unit = statistics.median(e.weight_km for e, _ in links) if links else 0.0
    added = min((_drop_redundant_links(_greedy_cover(links, every, lam * unit), every) for lam in _LAMBDAS), key=_total_weight)
    network = _exchange_edges(num_nodes, edges, tree + [e for e, _ in added])
    tour = _closed_tour(num_nodes, edges, order)
    if tour and math.fsum(e.weight_km for e in tour) < math.fsum(e.weight_km for e in network):
        network = tour
    return sorted(network, key=_by_weight)


def _is_two_edge_connected(adj: list[set[int]], a: int = -1, b: int = -1) -> bool:
    """Đồ thị (bỏ qua tuyến a - b) có liên thông và không có cầu không. DFS low-link, O(n + số tuyến)."""
    tin = [-1] * len(adj)
    low = [0] * len(adj)
    tin[0] = 0
    seen = 1
    stack = [(0, -1, iter(adj[0]))]
    while stack:
        v, up, neighbours = stack[-1]
        for w in neighbours:
            if w == up or (v == a and w == b) or (v == b and w == a):
                continue
            if tin[w] >= 0:
                low[v] = min(low[v], tin[w])
            else:
                tin[w] = low[w] = seen
                seen += 1
                stack.append((w, v, iter(adj[w])))
                break
        else:
            stack.pop()
            if stack:
                p = stack[-1][0]
                if low[v] > tin[p]:
                    return False
                low[p] = min(low[p], low[v])
    return seen == len(adj)


def _prune_spare_edges(adj: list[set[int]], network: set[Edge], new: Edge | None = None) -> list[Edge]:
    """Xét các tuyến từ đắt đến rẻ, bỏ tuyến nào mà phần còn lại vẫn 2-liên thông cạnh; trả các tuyến đã bỏ.

    `adj` bị sửa theo, `network` thì không. Khi có `new` (tuyến vừa thêm, giữ lại), dừng sớm lúc biết chắc tổng bỏ
    được không vượt giá của nó.
    """
    # Đầu mút bậc 2 mà mất thêm một tuyến thì còn bậc 1, nên tuyến đó chắc chắn không bỏ được.
    movable = sorted(
        (e for e in network if e != new and len(adj[e.u]) > 2 and len(adj[e.v]) > 2), key=_by_weight, reverse=True
    )
    left = math.fsum(e.weight_km for e in movable)
    removed: list[Edge] = []
    gain = 0.0
    for e in movable:
        if new is not None and gain + left <= new.weight_km:
            break
        left -= e.weight_km
        if len(adj[e.u]) > 2 and len(adj[e.v]) > 2 and _is_two_edge_connected(adj, e.u, e.v):
            adj[e.u].discard(e.v)
            adj[e.v].discard(e.u)
            removed.append(e)
            gain += e.weight_km
    return removed


def _exchange_edges(num_nodes: int, edges: list[Edge], start: list[Edge]) -> list[Edge]:
    """Bỏ thừa, rồi thử thêm từng tuyến và bỏ thừa lại; giữ nếu tổng nhỏ hơn, lặp tới khi không cải thiện."""
    adj: list[set[int]] = [set() for _ in range(num_nodes)]
    network = set(start)
    for e in network:
        adj[e.u].add(e.v)
        adj[e.v].add(e.u)
    network.difference_update(_prune_spare_edges(adj, network))

    candidates = sorted(edges, key=_by_weight)

    total = math.fsum(e.weight_km for e in network)
    improved = True
    while improved:
        improved = False
        for new in candidates:
            if new.v in adj[new.u]:
                continue
            adj[new.u].add(new.v)
            adj[new.v].add(new.u)
            network.add(new)
            removed = _prune_spare_edges(adj, network, new)
            smaller = math.fsum(e.weight_km for e in network.difference(removed))
            if smaller < total:  # giảm ngặt trên số hữu hạn tập tuyến nên chắc chắn dừng
                network.difference_update(removed)
                total = smaller
                improved = True
                continue
            for e in removed:
                adj[e.u].add(e.v)
                adj[e.v].add(e.u)
            adj[new.u].discard(new.v)
            adj[new.v].discard(new.u)
            network.discard(new)
    return list(network)


def _closed_tour(num_nodes: int, edges: list[Edge], preorder: list[int]) -> list[Edge]:
    """Vòng qua mọi điểm theo thứ tự duyệt trước của cây, cải thiện bằng 2-opt. Rỗng nếu vòng cần tuyến bị cấm.

    Mỗi lượt quét xét O(n²) cặp, mỗi lần nhận thì đảo một đoạn O(n), nên xấu nhất O(n³). Bộ nhớ O(n²).
    """
    if num_nodes < 3:
        return []
    # Tuyến bị cấm mang giá lớn hơn mọi tổng thật, để 2-opt ưu tiên loại nó khỏi vòng.
    banned = 1.0 + 2.0 * math.fsum(e.weight_km for e in edges)
    weight = [[banned] * num_nodes for _ in range(num_nodes)]
    allowed: dict[tuple[int, int], Edge] = {}
    for e in edges:
        weight[e.u][e.v] = weight[e.v][e.u] = e.weight_km
        allowed[e.u, e.v] = allowed[e.v, e.u] = e
    tour = list(preorder)
    improved = True
    while improved:
        improved = False
        for i in range(num_nodes - 1):
            for j in range(i + 2, num_nodes - (i == 0)):
                a, b, c, d = tour[i], tour[i + 1], tour[j], tour[(j + 1) % num_nodes]
                if weight[a][c] + weight[b][d] < weight[a][b] + weight[c][d]:
                    tour[i + 1:j + 1] = tour[i + 1:j + 1][::-1]
                    improved = True
    steps = [(tour[i - 1], tour[i]) for i in range(num_nodes)]
    return [allowed[step] for step in steps] if all(step in allowed for step in steps) else []


def _leximin_greedy(
    links: list[_Link], r: int, order: list[int], parent: list[int], size: list[int], up: list[int]
) -> tuple[list[_Link], int]:
    """Tham lam tối đa r tuyến: mỗi lần làm dãy s(v) của các cạnh chưa che, xếp giảm dần, nhỏ nhất theo từ điển.

    Cạnh cây có s(v) = s được tính là số 2^(B·s) với 2^B > n, nên so tổng được che (lớn hơn là tốt) trùng với so
    dãy còn lại theo từ điển. Trả (các tuyến đã chọn, mặt nạ cạnh còn chưa che). Thời gian O(r(n + m)) phép số lớn.
    """
    width = len(order).bit_length()
    vertex = {mask: v for v, mask in enumerate(up)}  # up(x) & up(y) = up(tổ tiên chung gần nhất)
    left = (1 << len(order)) - 1 ^ 1 << order[0]
    chosen: list[_Link] = []
    while left and len(chosen) < r:
        above = [0] * len(order)
        for v in order[1:]:
            above[v] = above[parent[v]] + ((left >> v & 1) << width * size[v])
        best, best_gain = None, 0
        for link in links:
            x, y = link[0].u, link[0].v
            gain = above[x] + above[y] - 2 * above[vertex[up[x] & up[y]]]
            if gain > best_gain:  # hòa thì giữ tuyến đứng trước, tức rẻ hơn
                best, best_gain = link, gain
        if best is None:
            break
        chosen.append(best)
        left &= ~best[1]
    return chosen, left


def _swap_for_cheaper(links: list[_Link], chosen: list[_Link], need: int) -> list[_Link]:
    """Bỏ tuyến thừa, đổi từng tuyến lấy tuyến rẻ hơn mà vẫn che hết `need`, lặp tới khi không cải thiện.

    Mỗi lần đổi đưa một trong k tuyến lên trước trong danh sách m tuyến xếp theo giá, nên có không quá km lần đổi.
    Thời gian xấu nhất O(k²m(k + m)) phép trên mặt nạ.
    """
    chosen = _drop_redundant_links(chosen, need)
    improved = True
    while improved:
        improved = False
        for i, (edge, _) in enumerate(chosen):
            others = 0
            for j, (_, mask) in enumerate(chosen):
                if j != i:
                    others |= mask
            must = need & ~others
            cheaper = next(link for link in links if not must & ~link[1])
            if cheaper[0].weight_km < edge.weight_km:
                chosen[i] = cheaper
                improved = True
        chosen = _drop_redundant_links(chosen, need)
    return chosen


def _worst_uncovered(links: list[_Link], size: list[int], tree_edges: int) -> int:
    """Thiệt hại lớn nhất khi có thêm `links`: s(v) lớn nhất trong các cạnh cây (bit của `tree_edges`) chưa được che."""
    for _, mask in links:
        tree_edges &= ~mask
    return max((lost for v, lost in enumerate(size) if tree_edges >> v & 1), default=0)


def add_backup_edges(num_nodes: int, edges: list[Edge], tree: list[Edge], r: int, center: int) -> list[Edge]:
    """F5: thêm không quá r tuyến vào cây để giảm thiệt hại lớn nhất; chỉ trả tuyến thêm, xếp theo (w, u, v).

    Tham lam leximin chạy tới hết. Mỗi đoạn đầu của dãy chọn đạt một mức thiệt hại D; với từng mức, tìm các cách rẻ
    để che mọi cạnh có s(v) > D. Trong các cách dùng không quá r tuyến, lấy cách có thiệt hại thật nhỏ nhất (có thể
    thấp hơn D), hòa thì rẻ nhất. r chỉ lọc, không đổi các cách được xét, nên tăng r không bao giờ cho kết quả tệ hơn.
    Không tìm được cách hạ thiệt hại lớn nhất thì không thêm tuyến nào; khi có tuyến cấm, vẫn có thể còn cách khác.
    Thời gian xấu nhất O(n³m(n + m)⌈n/64⌉), do bước đổi tuyến. Bộ nhớ O(n² + m⌈n/64⌉).
    """
    if r < 0:
        raise ValueError("Số tuyến thêm r không được âm.")
    order, parent, size, up = _rooted_tree(num_nodes, tree, center)
    links = _links_outside_tree(edges, tree, up)
    greedy, _ = _leximin_greedy(links, num_nodes, order, parent, size, up)
    unit = statistics.median(e.weight_km for e, _ in links) if links else 0.0
    every = (1 << num_nodes) - 1 ^ 1 << center
    levels: dict[int, list[list[_Link]]] = {}  # mức D: các đoạn đầu của dãy tham lam đạt đúng mức đó
    for k in range(len(greedy)):
        start = greedy[:k + 1]
        levels.setdefault(_worst_uncovered(start, size, every), []).append(start)
    fitting: list[list[_Link]] = [[]]
    for worst, tried in levels.items():
        need = sum(1 << v for v in order[1:] if size[v] > worst)
        tried += [_greedy_cover(links, need, lam * unit) for lam in _LAMBDAS]
        fitting += [c for c in (_swap_for_cheaper(links, t, need) for t in tried) if len(c) <= r]
    best = min(fitting, key=lambda added: (_worst_uncovered(added, size, every), _total_weight(added)))
    return sorted((edge for edge, _ in best), key=_by_weight)


def worst_loss_floor(num_nodes: int, tree: list[Edge], r: int, center: int) -> int:
    """Cận dưới: thêm r tuyến bất kỳ vào cây cũng không hạ được thiệt hại lớn nhất xuống dưới mức này.

    Các điểm có s(v) > D cùng trung tâm là một cây con; một tuyến thêm che được nhiều nhất hai lá của nó, nên cần
    ít nhất ⌈số lá / 2⌉ tuyến. Trả D nhỏ nhất mà r tuyến còn có thể đủ. Thời gian O(n²), bộ nhớ O(n²).
    """
    if r < 0:
        raise ValueError("Số tuyến thêm r không được âm.")
    order, parent, size, _ = _rooted_tree(num_nodes, tree, center)

    def leaves(limit: int) -> int:
        children = [0] * num_nodes
        for v in order[1:]:
            if size[v] > limit:
                children[parent[v]] += 1
        inner = sum(1 for v in order[1:] if size[v] > limit and not children[v])
        return inner + (children[center] == 1)

    return next(d for d in range(num_nodes) if (leaves(d) + 1) // 2 <= r)
