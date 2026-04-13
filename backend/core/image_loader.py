from typing import Optional, Tuple

import cv2
import numpy as np
from numpy.typing import NDArray
from skimage.measure import label, regionprops

from shared.constants import BUILDING_FILL_BGR


def load_and_preprocess_image(
    file_path: str,
    lower_threshold: Optional[int] = None,
    upper_threshold: Optional[int] = None,
    building_color_bgr: Optional[Tuple[int, int, int]] = None,
    channel_tolerance: int = 6,
    min_area: int = 50,
    morphology_kernel_size: int = 5,
) -> Tuple[NDArray[np.uint8], NDArray[np.uint8]]:
    img = cv2.imread(file_path, cv2.IMREAD_UNCHANGED)

    if len(img.shape) > 2 and img.shape[2] == 3:
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    elif len(img.shape) > 2 and img.shape[2] == 4:
        img_gray = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
    else:
        img_gray = img

    # Color maps: match building fill rgba(249, 250, 232) → BGR (232, 250, 249) with tolerance.
    # Grayscale-only inputs: use intensity band (defaults 245–249) when no color channels.
    if len(img.shape) > 2 and img.shape[2] >= 3:
        target = np.asarray(
            building_color_bgr if building_color_bgr is not None else BUILDING_FILL_BGR,
            dtype=np.int16,
        )
        lo = np.clip(target - channel_tolerance, 0, 255).astype(np.uint8)
        hi = np.clip(target + channel_tolerance, 0, 255).astype(np.uint8)
        img_bgr = img[:, :, :3] if img.shape[2] == 4 else img
        img_binary = (cv2.inRange(img_bgr, lo, hi) > 0).astype(np.uint8)
    else:
        if lower_threshold is None or upper_threshold is None:
            lower_threshold, upper_threshold = 245, 249
        img_binary = ((img_gray >= lower_threshold) & (img_gray <= upper_threshold)).astype(np.uint8)

    # Detect map label text (grayscale 80-200) and dilate to cover
    # anti-aliased halos, then erase those pixels from the building mask.
    text_mask = ((img_gray >= 80) & (img_gray <= 200)).astype(np.uint8)
    text_halo_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    text_with_halo = cv2.dilate(text_mask, text_halo_kernel)
    img_binary[text_with_halo == 1] = 0

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (morphology_kernel_size, morphology_kernel_size)
    )

    # Closing fills small gaps in building boundaries,
    # producing solid shapes and reducing fragmented skeleton branches.
    img_binary = cv2.morphologyEx(img_binary, cv2.MORPH_CLOSE, kernel)

    labeled_image, num_labels = label(img_binary, connectivity=2, return_num=True)
    regions = regionprops(labeled_image)
    large_labels = [region.label for region in regions if region.area >= min_area]
    img_filtered = np.isin(labeled_image, large_labels).astype(np.uint8)

    return img, img_filtered
