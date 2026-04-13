import heapq
from typing import Dict, List, Optional, Tuple

import numpy as np
from numpy.typing import NDArray

from core.graph_builder import line_intersects_building, AdjacencyDict, Pixel


def dijkstra(
    start: Pixel,
    end: Pixel,
    adjacency_dict: AdjacencyDict,
) -> Optional[List[Pixel]]:
    """Finds the shortest path between start and end using Dijkstra's algorithm."""
    distances: Dict[Pixel, float] = {node: float('inf') for node in adjacency_dict}
    distances[start] = 0.0

    came_from: Dict[Pixel, Pixel] = {}
    visited: set[Pixel] = set()
    queue: List[Tuple[float, Pixel]] = [(0.0, start)]

    while queue:
        current_dist, u = heapq.heappop(queue)
        if u in visited:
            continue
        visited.add(u)

        if u == end:
            break

        for edge in adjacency_dict[u]:
            alt = current_dist + edge.weight
            if alt < distances[edge.target]:
                distances[edge.target] = alt
                came_from[edge.target] = u
                heapq.heappush(queue, (alt, edge.target))

    if distances[end] == float('inf'):
        return None

    path: List[Pixel] = []
    cur = end
    while True:
        path.append(cur)
        if cur == start:
            break
        cur = came_from[cur]
    path.reverse()
    return path


def optimize_path(
    path: List[Pixel],
    building_mask: NDArray[np.uint8],
) -> List[Pixel]:
    """Optimizes the path by removing unnecessary nodes (keeps only turning points and endpoints)."""
    optimized: List[Pixel] = []
    i = 0
    n = len(path)

    while i < n:
        optimized.append(path[i])
        for j in range(n - 1, i, -1):
            x1, y1 = path[i]
            x2, y2 = path[j]
            if not line_intersects_building(x1, y1, x2, y2, building_mask):
                i = j
                break
        else:
            i += 1

    return optimized
