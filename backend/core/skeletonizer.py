import cv2
import numpy as np
from numpy.typing import NDArray
from skimage.morphology import skeletonize


def skeletonize_image(binary_image: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Creates a skeleton from a binary image (inverts, skeletonizes, cleans borders)."""
    img_inverted = 1 - binary_image
    skeleton_image = skeletonize(img_inverted).astype(np.uint8)
    skeleton_image[0, :] = skeleton_image[-1, :] = skeleton_image[:, 0] = skeleton_image[:, -1] = 0
    return skeleton_image


def detect_deadends(skeleton_image: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Detects dead-end pixels (pixels with only one neighbor) in the skeleton."""
    neighbors_kernel = np.array([[1, 1, 1],
                                 [1, 0, 1],
                                 [1, 1, 1]], dtype=np.uint8)
    neighbor_counts = cv2.filter2D(skeleton_image.astype(np.uint8), -1, neighbors_kernel)
    return ((skeleton_image == 1) & (neighbor_counts == 1)).astype(np.uint8)


def remove_deadends(skeleton_image: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Removes dead-end pixels from the skeleton in a loop until none remain."""
    refined_skeleton = skeleton_image.copy()
    while True:
        deadends = detect_deadends(refined_skeleton)
        if np.count_nonzero(deadends) == 0:
            break
        refined_skeleton[deadends == 1] = 0
    return refined_skeleton
