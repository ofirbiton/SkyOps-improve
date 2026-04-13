from typing import Tuple

Color = Tuple[int, int, int]

# BGR color tuples for OpenCV drawing operations
GREEN_BGR: Color = (0, 255, 0)
RED_BGR: Color = (0, 0, 255)
BLUE_BGR: Color = (255, 0, 0)
YELLOW_BGR: Color = (0, 255, 255)
CYAN_BGR: Color = (255, 255, 0)
WHITE_BGR: Color = (255, 255, 255)
# Building footprint fill on map exports: CSS rgba(249, 250, 232) → OpenCV BGR
BUILDING_FILL_BGR: Color = (232, 250, 249)
