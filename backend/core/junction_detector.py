import cv2
import numpy as np
from numpy.typing import NDArray
from skimage.measure import label


def detect_junction_mask(skeleton_mask: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Returns a binary mask of skeleton pixels with >= 3 neighbors (junction points)."""
    neighbors_kernel = np.array([[1, 1, 1],
                                 [1, 0, 1],
                                 [1, 1, 1]], dtype=np.uint8)
    neighbor_counts = cv2.filter2D(skeleton_mask.astype(np.uint8), -1, neighbors_kernel)
    return ((skeleton_mask == 1) & (neighbor_counts >= 3)).astype(np.uint8)


def refine_junction_mask(junction_mask: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Keeps one representative pixel per connected junction cluster (topmost pixel)."""
    labeled_junctions, num_labels = label(junction_mask, connectivity=2, return_num=True)
    refined = np.zeros_like(junction_mask)
    for label_idx in range(1, num_labels + 1):
        region = np.where(labeled_junctions == label_idx)
        top_idx = np.argmin(region[0])
        refined[region[0][top_idx], region[1][top_idx]] = 1
    return refined
