"""
Backend server for processing images.

This server receives a buildings_image (with one green pixel for takeoff and one red pixel
for landing), a satellite_image, and diagonal coordinates. It applies skeletonization,
junction detection, graph construction and pathfinding (Dijkstra), then converts the
computed path's pixel coordinates into real-world coordinates and overlays the path on
both the buildings and satellite images.
"""

import logging
import os

from flask import Flask, request
from flask_cors import CORS

from services import mission_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

app = Flask(__name__)
CORS(app, origins=["https://www.skyops.co.il", "http://localhost:3000"])

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(BASE_DIR, 'static', 'uploads'), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, 'static', 'outputs'), exist_ok=True)


@app.route("/api/create-mission", methods=["POST"])
def create_mission_route():
    return mission_service.create_mission(request)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
