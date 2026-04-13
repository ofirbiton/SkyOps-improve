from typing import List, Optional, Tuple

import numpy as np
from numpy.typing import NDArray
import matplotlib.pyplot as plt
from matplotlib.figure import Figure


def plot_image(
    image: NDArray[np.uint8],
    title: str,
    cmap: Optional[str] = None,
) -> Figure:
    """Creates and returns a matplotlib Figure displaying a single image with the given title."""
    fig = plt.figure()
    plt.imshow(image, cmap=cmap)
    plt.title(title)
    return fig


def display_images(images: List[Tuple[NDArray[np.uint8], str, Optional[str]]]) -> None:
    """Displays a list of (image, title, cmap) tuples."""
    for image, title, cmap in images:
        plot_image(image, title, cmap)
    plt.tight_layout()
    plt.show()
