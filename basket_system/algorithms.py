"""Advanced data structures and the algorithms that run on them.

1. ``MinHeap`` / ``top_k``      - a hand-written binary heap for efficient top-k ranking.
2. ``ItemCooccurrenceGraph``    - weighted, undirected graph: items are nodes, an edge
                                  (a, b) with weight w means a and b were bought in
                                  the same basket w times.  Supports BFS traversal,
                                  connectivity ranking and "also bought" recommendations.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import combinations
from typing import Callable, Generic, Iterable, Iterator, TypeVar

import pandas as pd

T = TypeVar("T")


# =============================================================================
# 1. Binary min-heap
# =============================================================================
class MinHeap(Generic[T]):
    """Array-based binary min-heap ordered by ``key(item)``.

    Parent of index i is (i-1)//2, children are 2i+1 and 2i+2.
    push / pop: O(log n), peek: O(1), space O(n).
    """

    def __init__(self, key: Callable[[T], object] = lambda x: x) -> None:
        self._data: list[T] = []
        self._key = key

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return bool(self._data)

    def peek(self) -> T:
        if not self._data:
            raise IndexError("peek from empty heap")
        return self._data[0]

    def push(self, item: T) -> None:
        self._data.append(item)
        self._sift_up(len(self._data) - 1)

    def pop(self) -> T:
        if not self._data:
            raise IndexError("pop from empty heap")
        last = self._data.pop()
        if not self._data:
            return last
        top, self._data[0] = self._data[0], last
        self._sift_down(0)
        return top

    def replace_top(self, item: T) -> T:
        """Pop the minimum and push *item* in one O(log n) step."""
        top, self._data[0] = self._data[0], item
        self._sift_down(0)
        return top

    def _sift_up(self, i: int) -> None:
        data, key = self._data, self._key
        while i > 0:
            parent = (i - 1) // 2
            if key(data[i]) < key(data[parent]):
                data[i], data[parent] = data[parent], data[i]
                i = parent
            else:
                break

    def _sift_down(self, i: int) -> None:
        data, key, n = self._data, self._key, len(self._data)
        while True:
            smallest, left, right = i, 2 * i + 1, 2 * i + 2
            if left < n and key(data[left]) < key(data[smallest]):
                smallest = left
            if right < n and key(data[right]) < key(data[smallest]):
                smallest = right
            if smallest == i:
                return
            data[i], data[smallest] = data[smallest], data[i]
            i = smallest


def top_k(items: Iterable[T], k: int, key: Callable[[T], object]) -> list[T]:
    """Return the *k* largest items by *key*, largest first.

    Keeps a min-heap of size k: each new item is compared with the smallest of
    the current top-k (the heap root) and replaces it if larger.
    Time O(n log k), extra space O(k) - better than sorting (O(n log n)) when k << n.
    """
    if k <= 0:
        return []
    heap: MinHeap[T] = MinHeap(key=key)
    for item in items:
        if len(heap) < k:
            heap.push(item)
        elif key(item) > key(heap.peek()):
            heap.replace_top(item)
    result = [heap.pop() for _ in range(len(heap))]
    result.reverse()
    return result


# =============================================================================
# 2. Item co-occurrence graph
# =============================================================================
@dataclass(frozen=True)
class Recommendation:
    item: str
    together: int        # baskets containing both items
    confidence: float    # P(item | source)
    lift: float          # confidence / P(item); > 1 means positive association


class ItemCooccurrenceGraph:
    """Weighted undirected graph stored as an adjacency map.

    ``_adj[a][b] = w`` - items a and b appeared together in w baskets.
    ``_support[a]``    - number of baskets that contain a (node weight).
    Space O(V + E).
    """

    def __init__(self) -> None:
        self._adj: dict[str, dict[str, int]] = {}
        self._support: dict[str, int] = {}
        self.basket_count = 0

    # ---------------------------------------------------------------- building
    @classmethod
    def from_baskets(cls, baskets: Iterable[Iterable[str]]) -> "ItemCooccurrenceGraph":
        g = cls()
        for basket in baskets:
            g.add_basket(basket)
        return g

    def add_basket(self, items: Iterable[str]) -> None:
        """Add one basket: O(k^2) for a basket of k distinct items."""
        unique = sorted(set(items))
        if not unique:
            return
        self.basket_count += 1
        for item in unique:
            self._support[item] = self._support.get(item, 0) + 1
            self._adj.setdefault(item, {})
        for a, b in combinations(unique, 2):
            self._adj[a][b] = self._adj[a].get(b, 0) + 1
            self._adj[b][a] = self._adj[b].get(a, 0) + 1

    # ------------------------------------------------------------------- queries
    @property
    def nodes(self) -> list[str]:
        return list(self._adj)

    def __contains__(self, item: str) -> bool:
        return item in self._adj

    def node_count(self) -> int:
        return len(self._adj)

    def edge_count(self) -> int:
        return sum(len(n) for n in self._adj.values()) // 2

    def support(self, item: str) -> int:
        return self._support.get(item, 0)

    def weight(self, a: str, b: str) -> int:
        return self._adj.get(a, {}).get(b, 0)

    def neighbours(self, item: str) -> dict[str, int]:
        if item not in self._adj:
            raise KeyError(f"Unknown item: {item!r}")
        return dict(self._adj[item])

    def degree(self, item: str) -> int:
        return len(self._adj.get(item, {}))

    def weighted_degree(self, item: str) -> int:
        return sum(self._adj.get(item, {}).values())

    def edges(self, min_weight: int = 1) -> Iterator[tuple[str, str, int]]:
        """Each undirected edge once (a < b). O(V + E)."""
        for a, nbrs in self._adj.items():
            for b, w in nbrs.items():
                if a < b and w >= min_weight:
                    yield a, b, w

    # ---------------------------------------------------------------- algorithms
    def top_pairs(self, k: int = 10, min_weight: int = 1) -> list[tuple[str, str, int]]:
        """Strongest edges via heap top-k. O(E log k)."""
        return top_k(self.edges(min_weight), k, key=lambda e: (e[2], e[0], e[1]))

    def most_connected(self, k: int = 10, weighted: bool = False) -> list[tuple[str, int]]:
        """Hub items: highest (weighted) degree. O(V + E) to compute + O(V log k) to rank."""
        score = self.weighted_degree if weighted else self.degree
        return top_k(((n, score(n)) for n in self._adj), k, key=lambda x: (x[1], x[0]))

    def recommend(self, item: str, k: int = 5, rank_by: str = "confidence",
                  min_together: int = 1) -> list[Recommendation]:
        """'Customers who bought *item* also bought ...'.

        Scans the item's neighbours (O(d)) and keeps the best k with a heap
        (O(d log k)), where d is the item's degree.
        """
        if item not in self._adj:
            raise KeyError(f"Unknown item: {item!r}")
        if rank_by not in {"confidence", "lift", "together"}:
            raise ValueError("rank_by must be 'confidence', 'lift' or 'together'")
        src = self._support[item]
        n = self.basket_count
        recs = (
            Recommendation(other, w, w / src, (w / src) / (self._support[other] / n))
            for other, w in self._adj[item].items() if w >= min_together
        )
        return top_k(recs, k, key=lambda r: (getattr(r, rank_by), r.together, r.item))

    def bfs(self, start: str, max_depth: int = 2, min_weight: int = 1) -> dict[str, int]:
        """Breadth-first traversal from *start* over edges with weight >= min_weight.

        Returns {item: hop distance}. Discovers items that are related
        indirectly (bought with something that is bought with *start*).
        O(V + E) in the worst case.
        """
        if start not in self._adj:
            raise KeyError(f"Unknown item: {start!r}")
        dist = {start: 0}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            if dist[node] >= max_depth:
                continue
            for nbr, w in self._adj[node].items():
                if w >= min_weight and nbr not in dist:
                    dist[nbr] = dist[node] + 1
                    queue.append(nbr)
        return dist

    def connected_components(self, min_weight: int = 1) -> list[set[str]]:
        """Groups of items linked by edges of at least *min_weight* (repeated BFS). O(V + E)."""
        seen: set[str] = set()
        components = []
        for node in sorted(self._adj):
            if node in seen:
                continue
            comp = set(self.bfs(node, max_depth=len(self._adj), min_weight=min_weight))
            seen |= comp
            components.append(comp)
        components.sort(key=len, reverse=True)
        return components

    def subgraph(self, items: Iterable[str]) -> "ItemCooccurrenceGraph":
        keep = set(items)
        g = ItemCooccurrenceGraph()
        g.basket_count = self.basket_count
        for a in keep & self._adj.keys():
            g._support[a] = self._support[a]
            g._adj[a] = {b: w for b, w in self._adj[a].items() if b in keep}
        return g


# =============================================================================
# Service facade used by the UI
# =============================================================================
class AlgorithmService:
    """Builds the structures from repository data and returns tidy DataFrames."""

    def __init__(self, baskets: pd.DataFrame) -> None:
        """*baskets* must have columns: basket_code, member_id, transaction_date, items (list)."""
        self.baskets = baskets
        self.graph = ItemCooccurrenceGraph.from_baskets(baskets["items"])

    def graph_stats(self) -> dict[str, float]:
        v, e = self.graph.node_count(), self.graph.edge_count()
        return {"nodes (items)": v, "edges (item pairs)": e,
                "baskets": self.graph.basket_count,
                "density": round(2 * e / (v * (v - 1)), 4) if v > 1 else 0.0}

    def top_pairs(self, k: int = 10, min_weight: int = 1) -> pd.DataFrame:
        rows = self.graph.top_pairs(k, min_weight)
        return pd.DataFrame(rows, columns=["item_a", "item_b", "baskets_together"])

    def most_connected(self, k: int = 10, weighted: bool = False) -> pd.DataFrame:
        col = "weighted_degree" if weighted else "degree"
        return pd.DataFrame(self.graph.most_connected(k, weighted), columns=["item", col])

    def recommend(self, item: str, k: int = 5, rank_by: str = "confidence",
                  min_together: int = 1) -> pd.DataFrame:
        recs = self.graph.recommend(item, k, rank_by, min_together)
        df = pd.DataFrame([r.__dict__ for r in recs],
                          columns=["item", "together", "confidence", "lift"])
        df["confidence"] = df["confidence"].round(3)
        df["lift"] = df["lift"].round(3)
        return df

    def related_items(self, item: str, max_depth: int = 2, min_weight: int = 10) -> pd.DataFrame:
        dist = self.graph.bfs(item, max_depth, min_weight)
        df = pd.DataFrame(sorted(dist.items(), key=lambda x: (x[1], x[0])), columns=["item", "hops"])
        df["direct_weight"] = [self.graph.weight(item, i) for i in df["item"]]
        return df[df["hops"] > 0].reset_index(drop=True)

    def largest_baskets(self, k: int = 10) -> pd.DataFrame:
        rows = top_k(self.baskets.itertuples(index=False), k,
                     key=lambda r: (len(r.items), r.basket_code))
        return pd.DataFrame([{"basket_code": r.basket_code, "member_id": r.member_id,
                              "date": r.transaction_date, "basket_size": len(r.items),
                              "items": ", ".join(r.items)} for r in rows])

    def most_active_members(self, k: int = 10) -> pd.DataFrame:
        counts = self.baskets.groupby("member_id").size()
        rows = top_k(counts.items(), k, key=lambda x: (x[1], -x[0]))
        return pd.DataFrame(rows, columns=["member_id", "baskets"])
