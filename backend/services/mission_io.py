import json
import logging
import os
from typing import Dict, List, Optional, Set, Tuple

import cv2
import numpy as np
from numpy.typing import NDArray
from flask import jsonify

from core.graph_builder import Pixel, AdjacencyDict
from shared.constants import GREEN_BGR, RED_BGR, BLUE_BGR, YELLOW_BGR, CYAN_BGR

logger = logging.getLogger(__name__)

LOCAL_URL = "http://localhost:5000"
OUTPUT_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static', 'outputs')


def _draw_path(
    image: NDArray[np.uint8],
    path: List[Pixel],
    color: Tuple[int, int, int],
    thickness: int = 2,
) -> None:
    """Draws a polyline path onto an image in-place."""
    pts = np.array(path, dtype=np.int32).reshape((-1, 1, 2))
    cv2.polylines(image, [pts], isClosed=False, color=color, thickness=thickness)


def create_graph_visualization(
    building_mask: NDArray[np.uint8],
    skeleton_mask: NDArray[np.uint8],
    node_list: List[Pixel],
    adjacency_dict: AdjacencyDict,
    special_nodes: Optional[Set[Pixel]] = None,
) -> NDArray[np.uint8]:
    """Creates a visualization image with buildings, skeleton, graph nodes, and edges.

    Nodes in *special_nodes* (e.g. takeoff / landing) are drawn with a
    distinct style so they stand out from regular junction markers.
    """
    if special_nodes is None:
        special_nodes = set()

    h, w = building_mask.shape
    image = np.zeros((h, w, 3), dtype=np.uint8)
    image[building_mask == 1] = [255, 255, 255]
    image[skeleton_mask == 1] = [0, 0, 255]

    for (x, y) in node_list:
        cv2.rectangle(image, (x - 1, y - 1), (x + 1, y + 1), CYAN_BGR, -1)

    drawn_edges: Set[frozenset] = set()
    for node, edges in adjacency_dict.items():
        for edge in edges:
            pair = frozenset({edge.source, edge.target})
            if pair in drawn_edges:
                continue
            drawn_edges.add(pair)
            x1, y1 = edge.source
            x2, y2 = edge.target
            is_special = edge.source in special_nodes or edge.target in special_nodes
            if is_special:
                cv2.line(image, (x1, y1), (x2, y2), RED_BGR, 2)
            else:
                sx = int(x1 + np.sign(x2 - x1))
                sy = int(y1 + np.sign(y2 - y1))
                ex = int(x2 - np.sign(x2 - x1))
                ey = int(y2 - np.sign(y2 - y1))
                cv2.line(image, (sx, sy), (ex, ey), BLUE_BGR, 1)

    for node in special_nodes:
        cv2.circle(image, node, 3, YELLOW_BGR, -1)

    return image


def generate_and_respond_path(
    path_int: List[Pixel],
    original_image: NDArray[np.uint8],
    satellite_path: str,
    X_top_left: float,
    Y_top_left: float,
    X_bottom_right: float,
    Y_bottom_right: float,
) -> Tuple:
    height, width = original_image.shape[:2]
    path_arr = np.array(path_int, dtype=np.float64)
    real_x = X_top_left + path_arr[:, 0] * ((X_bottom_right - X_top_left) / width)
    real_y = Y_top_left + path_arr[:, 1] * ((Y_bottom_right - Y_top_left) / height)
    real_path: List[Dict[str, float]] = [
        {"x": float(rx), "y": float(ry)} for rx, ry in zip(real_x, real_y)
    ]

    final_image = original_image.copy()
    _draw_path(final_image, path_int, GREEN_BGR)

    rgb_out = cv2.cvtColor(final_image, cv2.COLOR_BGR2RGB)
    output_graph_filename = "auto_route.png"
    route_image_path = os.path.join(OUTPUT_FOLDER, output_graph_filename)
    cv2.imwrite(route_image_path, rgb_out)

    satellite_image = cv2.imread(satellite_path)
    if satellite_image.shape[2] == 4:
        satellite_image = cv2.cvtColor(satellite_image, cv2.COLOR_BGRA2BGR)

    _draw_path(satellite_image, path_int, BLUE_BGR)

    output_satellite_filename = "mission_satellite.png"
    satellite_output_path = os.path.join(OUTPUT_FOLDER, output_satellite_filename)
    cv2.imwrite(satellite_output_path, satellite_image)

    coord_filename = "auto_route_coordinates.txt"
    coord_filepath = os.path.join(OUTPUT_FOLDER, coord_filename)
    with open(coord_filepath, "w", encoding="utf-8") as f:
        json.dump({"path": real_path}, f, indent=2)

    logger.info("Final URLs:")
    logger.info("  routeImageUrl: %s/static/outputs/%s", LOCAL_URL, output_graph_filename)
    logger.info("  satelliteImageUrl: %s/static/outputs/%s", LOCAL_URL, output_satellite_filename)
    logger.info("  coordinatesFileUrl: %s/static/outputs/%s", LOCAL_URL, coord_filename)

    return jsonify({
        "message": "Mission created successfully (path processed)",
        "success": True,
        "routeImageUrl": f"{LOCAL_URL}/static/outputs/{output_graph_filename}",
        "satelliteImageUrl": f"{LOCAL_URL}/static/outputs/{output_satellite_filename}",
        "coordinatesFileUrl": f"{LOCAL_URL}/static/outputs/{coord_filename}",
    }), 200


def handle_direct_route(
    takeoff_pixel: Pixel,
    landing_pixel: Pixel,
    building_mask: NDArray[np.uint8],
    satellite_path: str,
    X_top_left: float,
    Y_top_left: float,
    X_bottom_right: float,
    Y_bottom_right: float,
) -> Tuple:
    mask_image = (building_mask * 255).astype(np.uint8)
    mask_image = cv2.cvtColor(mask_image, cv2.COLOR_GRAY2BGR)
    cv2.line(mask_image, takeoff_pixel, landing_pixel, GREEN_BGR, 2)
    path_int: List[Pixel] = [takeoff_pixel, landing_pixel]

    return generate_and_respond_path(
        path_int=path_int,
        original_image=mask_image,
        satellite_path=satellite_path,
        X_top_left=X_top_left,
        Y_top_left=Y_top_left,
        X_bottom_right=X_bottom_right,
        Y_bottom_right=Y_bottom_right,
    )
