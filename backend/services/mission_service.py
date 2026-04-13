import logging
import os
from typing import List, Tuple

import cv2
import numpy as np
from numpy.typing import NDArray

from core import metrics
from core.graph_builder import (
    Pixel, AdjacencyDict, build_graph, add_point_to_graph, line_intersects_building,
)
from core.image_loader import load_and_preprocess_image
from core.skeletonizer import skeletonize_image, remove_deadends
from core.junction_detector import detect_junction_mask, refine_junction_mask
from core.pathfinder import dijkstra, optimize_path
from services.mission_utils import (
    MissionError, error_response, save_uploaded_file, parse_coord, find_color_pixel,
)
from services.mission_io import generate_and_respond_path, handle_direct_route, create_graph_visualization
from shared.constants import GREEN_BGR, RED_BGR

logger = logging.getLogger(__name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static', 'uploads')


# ---------------------------------------------------------------------------
# Pipeline steps
# ---------------------------------------------------------------------------

def _validate_request(req) -> Tuple[str, str, Tuple[float, float], Tuple[float, float]]:
    """Validates the incoming request and returns parsed inputs."""
    if "buildings_image" not in req.files or "satellite_image" not in req.files:
        raise MissionError("Missing files: buildings_image and/or satellite_image.")

    top_left_str = req.form.get("top_left_coord")
    bottom_right_str = req.form.get("bottom_right_coord")
    if not (top_left_str and bottom_right_str):
        raise MissionError("Missing top_left_coord or bottom_right_coord")

    buildings_path = save_uploaded_file(req.files["buildings_image"], UPLOAD_FOLDER)
    satellite_path = save_uploaded_file(req.files["satellite_image"], UPLOAD_FOLDER)

    try:
        top_left = parse_coord(top_left_str)
        bottom_right = parse_coord(bottom_right_str)
    except ValueError as e:
        raise MissionError(str(e))

    return buildings_path, satellite_path, top_left, bottom_right


def _load_images(buildings_path: str) -> Tuple[NDArray[np.uint8], Pixel, Pixel]:
    """Loads the buildings image and extracts takeoff / landing markers."""
    original_image, building_mask = load_and_preprocess_image(buildings_path)
    if len(original_image.shape) == 3 and original_image.shape[2] == 4:
        original_image = cv2.cvtColor(original_image, cv2.COLOR_BGRA2BGR)

    takeoff = find_color_pixel(original_image, GREEN_BGR)
    landing = find_color_pixel(original_image, RED_BGR)
    if takeoff is None or landing is None:
        raise MissionError("Could not find takeoff and/or landing pixels.")

    return building_mask, takeoff, landing


def _build_navigation_graph(
    building_mask: NDArray[np.uint8], takeoff: Pixel, landing: Pixel,
) -> Tuple[NDArray[np.uint8], List[Pixel], AdjacencyDict]:
    """Skeletonizes, detects junctions, and constructs the navigation graph."""
    skeleton = remove_deadends(skeletonize_image(building_mask))
    junction_mask = refine_junction_mask(detect_junction_mask(skeleton))
    node_list, adjacency_dict = build_graph(junction_mask, skeleton, building_mask)

    if not add_point_to_graph(takeoff, adjacency_dict, building_mask, ignore_building=True):
        raise MissionError("Could not connect takeoff node to the graph.")
    if not add_point_to_graph(landing, adjacency_dict, building_mask, ignore_building=True):
        raise MissionError("Could not connect landing node to the graph.")

    return skeleton, node_list, adjacency_dict


def _find_and_optimize_path(
    takeoff: Pixel, landing: Pixel,
    adjacency_dict: AdjacencyDict,
    building_mask: NDArray[np.uint8],
    node_list: List[Pixel],
) -> Tuple[List[Pixel], List[Pixel]]:
    """Runs Dijkstra and optimizes the resulting path."""
    if len(node_list) < 3:
        raise MissionError("No path found (too few graph nodes and direct line blocked).", 404)

    path = dijkstra(takeoff, landing, adjacency_dict)
    if path is None:
        raise MissionError("No path found.", 404)

    path_raw = path.copy()
    path_opt = optimize_path(path, building_mask)
    path_int: List[Pixel] = [(int(x), int(y)) for (x, y) in path_opt]
    return path_raw, path_int


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def create_mission(req) -> Tuple:
    try:
        buildings_path, satellite_path, (x_tl, y_tl), (x_br, y_br) = _validate_request(req)
        building_mask, takeoff, landing = _load_images(buildings_path)

        if not line_intersects_building(takeoff[0], takeoff[1], landing[0], landing[1], building_mask):
            return handle_direct_route(
                takeoff, landing, building_mask,
                satellite_path, x_tl, y_tl, x_br, y_br,
            )

        skeleton, node_list, adjacency_dict = _build_navigation_graph(building_mask, takeoff, landing)
        path_raw, path_int = _find_and_optimize_path(takeoff, landing, adjacency_dict, building_mask, node_list)

        metrics.log_metrics(
            path_raw=path_raw, path_opt=path_int,
            takeoff=takeoff, landing=landing,
        )

        viz_image = create_graph_visualization(
            building_mask, skeleton, node_list, adjacency_dict,
            special_nodes={takeoff, landing},
        )

        return generate_and_respond_path(
            path_int=path_int,
            original_image=viz_image,
            satellite_path=satellite_path,
            X_top_left=x_tl, Y_top_left=y_tl,
            X_bottom_right=x_br, Y_bottom_right=y_br,
        )

    except MissionError as e:
        return error_response(str(e), e.status_code)
    except Exception as e:
        logger.exception("Unexpected error in create_mission")
        return error_response(f"Error: {str(e)}", 500)
