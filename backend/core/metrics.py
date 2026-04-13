import logging
from typing import List

import numpy as np

from core.graph_builder import Pixel

logger = logging.getLogger(__name__)


def compute_path_length(path: List[Pixel]) -> float:
    if len(path) < 2:
        return 0.0
    path_arr = np.array(path, dtype=np.float64)
    diffs = np.diff(path_arr, axis=0)
    return float(np.sum(np.hypot(diffs[:, 0], diffs[:, 1])))


def deviation_from_straight_line(
    path: List[Pixel], takeoff: Pixel, landing: Pixel,
) -> float:
    origin = np.array(takeoff, dtype=np.float64)
    target = np.array(landing, dtype=np.float64)
    line_vec = target - origin
    line_len = float(np.linalg.norm(line_vec))
    if line_len == 0:
        return 0.0

    path_arr = np.array(path, dtype=np.float64)
    points_vec = path_arr - origin
    unit_vec = line_vec / line_len
    proj_lens = points_vec @ unit_vec
    proj_points = origin + np.outer(proj_lens, unit_vec)
    deviations = np.linalg.norm(path_arr - proj_points, axis=1)
    return float(np.mean(deviations))


def detour_ratio(path: List[Pixel], takeoff: Pixel, landing: Pixel) -> float:
    direct_dist = float(np.linalg.norm(np.array(takeoff) - np.array(landing)))
    path_len = compute_path_length(path)
    return path_len / direct_dist if direct_dist != 0 else 1.0


def log_metrics(
    path_raw: List[Pixel],
    path_opt: List[Pixel],
    takeoff: Pixel,
    landing: Pixel,
) -> None:
    dist_raw = compute_path_length(path_raw)
    dist_opt = compute_path_length(path_opt)
    ratio = detour_ratio(path_opt, takeoff, landing)
    avg_dev = deviation_from_straight_line(path_opt, takeoff, landing)

    logger.info(
        "Metrics — length: %.2f→%.2f px | nodes: %d→%d | detour: %.2fx | deviation: %.2f px",
        dist_raw, dist_opt, len(path_raw), len(path_opt), ratio, avg_dev,
    )
