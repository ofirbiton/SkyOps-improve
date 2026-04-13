from typing import Dict, List, NamedTuple, Optional, Set, Tuple

import numpy as np
from numpy.typing import NDArray

Pixel = Tuple[int, int]


class Edge(NamedTuple):
    source: Pixel
    target: Pixel
    weight: float


AdjacencyDict = Dict[Pixel, List[Edge]]


def bresenham_line_points(x1: int, y1: int, x2: int, y2: int) -> List[Tuple[int, int]]:
    """Returns all (x, y) raster pixels on the line between two points using Bresenham's algorithm."""
    points: List[Tuple[int, int]] = []
    dx = abs(x2 - x1)
    sx = 1 if x1 < x2 else -1
    dy = -abs(y2 - y1)
    sy = 1 if y1 < y2 else -1
    err = dx + dy
    cx, cy = x1, y1
    while True:
        points.append((cx, cy))
        if cx == x2 and cy == y2:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            cx += sx
        if e2 <= dx:
            err += dx
            cy += sy
    return points


def line_intersects_building(
    x1: int, y1: int, x2: int, y2: int,
    building_mask: NDArray[np.uint8],
) -> bool:
    """Returns True if the line between two points crosses a building in the mask."""
    points = np.array(bresenham_line_points(x1, y1, x2, y2))
    px, py = points[:, 0], points[:, 1]
    h, w = building_mask.shape[:2]

    if np.any((py < 0) | (py >= h) | (px < 0) | (px >= w)):
        return True

    return bool(np.any(building_mask[py, px] == 1))


def _find_neighbors(
    y: int,
    x: int,
    skeleton_mask: NDArray[np.uint8],
    junction_mask: NDArray[np.uint8],
) -> List[Tuple[int, int]]:
    """Neighbor junctions for skeleton node (y, x): direct 8-adjacent junctions, plus one
    junction per skeleton arm — the first junction along each arm when walking skeleton
    pixels only (degree-2 chain), without crossing other junction pixels.

    This matches "first radius" along each branch: not every junction in the same
    8-connected skeleton component (which BFS would wrongly collect, including
    past the first junction or via diagonal shortcuts around junction clusters).
    """
    h, w = skeleton_mask.shape
    neighbors: List[Tuple[int, int]] = []
    seen: Set[Tuple[int, int]] = set()

    def add_junction(jrow: int, jcol: int) -> None:
        if (jrow, jcol) in seen:
            return
        seen.add((jrow, jcol))
        neighbors.append((jcol, jrow))  # (x, y) Pixel order

    # 1) Junction pixels touching this junction (same cluster or neighbor cluster)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            ny, nx = y + dy, x + dx
            if ny < 0 or nx < 0 or ny >= h or nx >= w:
                continue
            if junction_mask[ny, nx] > 0 and (ny, nx) != (y, x):
                add_junction(ny, nx)

    # 2) Walk each skeleton arm from (y, x); stop at the first junction on that arm
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            ny, nx = y + dy, x + dx
            if ny < 0 or nx < 0 or ny >= h or nx >= w:
                continue
            if junction_mask[ny, nx] > 0:
                continue
            if skeleton_mask[ny, nx] == 0:
                continue

            prev_y, prev_x = y, x
            cy, cx = ny, nx
            visited_on_arm: Set[Tuple[int, int]] = {(y, x)}
            while True:
                if (cy, cx) in visited_on_arm:
                    break
                visited_on_arm.add((cy, cx))
                adj_j: Optional[Tuple[int, int]] = None
                for jy in (-1, 0, 1):
                    for jx in (-1, 0, 1):
                        if jy == 0 and jx == 0:
                            continue
                        ay, ax = cy + jy, cx + jx
                        if ay < 0 or ax < 0 or ay >= h or ax >= w:
                            continue
                        if junction_mask[ay, ax] > 0 and (ay, ax) != (y, x):
                            adj_j = (ay, ax)
                            break
                    if adj_j is not None:
                        break
                if adj_j is not None:
                    add_junction(adj_j[0], adj_j[1])
                    break

                nxt: Tuple[int, int] | None = None
                for jy in (-1, 0, 1):
                    for jx in (-1, 0, 1):
                        if jy == 0 and jx == 0:
                            continue
                        ay, ax = cy + jy, cx + jx
                        if ay < 0 or ax < 0 or ay >= h or ax >= w:
                            continue
                        if skeleton_mask[ay, ax] == 0:
                            continue
                        if junction_mask[ay, ax] > 0:
                            continue
                        if (ay, ax) == (prev_y, prev_x):
                            continue
                        if nxt is not None:
                            nxt = min(nxt, (ay, ax))
                        else:
                            nxt = (ay, ax)
                if nxt is None:
                    break
                prev_y, prev_x = cy, cx
                cy, cx = nxt

    return neighbors


def build_graph(
    junction_mask: NDArray[np.uint8],
    skeleton_mask: NDArray[np.uint8],
    building_mask: NDArray[np.uint8],
) -> Tuple[List[Pixel], AdjacencyDict]:
    """Builds a navigation graph from binary masks. Returns (node_list, adjacency_dict)."""
    junction_coords = np.column_stack(np.where(junction_mask > 0))
    node_list: List[Pixel] = [(int(x), int(y)) for (y, x) in junction_coords]
    adjacency_dict: AdjacencyDict = {node: [] for node in node_list}

    connected_pairs: Set[frozenset] = set()
    for (x1, y1) in node_list:
        neighbors_list = _find_neighbors(y1, x1, skeleton_mask, junction_mask)
        for (x2, y2) in neighbors_list:
            pair = frozenset({(x1, y1), (x2, y2)})
            if pair in connected_pairs:
                continue
            connected_pairs.add(pair)
            if line_intersects_building(x1, y1, x2, y2, building_mask):
                continue
            dist = float(np.hypot(x2 - x1, y2 - y1))
            adjacency_dict[(x1, y1)].append(Edge((x1, y1), (x2, y2), dist))
            adjacency_dict[(x2, y2)].append(Edge((x2, y2), (x1, y1), dist))

    return node_list, adjacency_dict


def add_point_to_graph(
    new_xy: Pixel,
    adjacency_dict: AdjacencyDict,
    building_mask: NDArray[np.uint8],
    ignore_building: bool = False,
) -> bool:
    """Adds new_xy as a node to adjacency_dict and connects to nearest reachable node.

    Returns True if the node was connected successfully.
    """
    existing_nodes = list(adjacency_dict.keys())
    if not existing_nodes:
        adjacency_dict[new_xy] = []
        return True

    nodes_arr = np.array(existing_nodes)
    diffs = nodes_arr - np.array(new_xy)
    distances = np.hypot(diffs[:, 0], diffs[:, 1])
    sorted_indices = np.argsort(distances)

    for idx in sorted_indices:
        candidate = existing_nodes[idx]
        cx, cy = candidate
        if ignore_building or not line_intersects_building(new_xy[0], new_xy[1], cx, cy, building_mask):
            distance_val = float(distances[idx])
            if new_xy not in adjacency_dict:
                adjacency_dict[new_xy] = []
            adjacency_dict[new_xy].append(Edge(new_xy, candidate, distance_val))
            adjacency_dict[candidate].append(Edge(candidate, new_xy, distance_val))
            return True
    return False
