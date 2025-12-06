from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import PointCloud2, PointField
import struct
import threading
import subprocess
import json
import os
from datetime import datetime

# ----- LANCEMENT AUTOMATIQUE RVIZ2 -----
def launch_rviz():
    try:
        subprocess.Popen(["rviz2", "-d", "lidar_view.rviz"])
        print("✔️ RViz2 lancé automatiquement")
    except Exception as e:
        print("❌ Impossible de lancer RViz2 :", e)

# ----- FASTAPI -----
app = FastAPI()

# ----- ROS2 -----
rclpy.init()
node = Node("vl53_fastapi_node")
pc_pub = node.create_publisher(PointCloud2, "/vl53_cloud", 10)

def ros_spin():
    rclpy.spin(node)

threading.Thread(target=ros_spin, daemon=True).start()

# ----- MODELES -----
class Measurement(BaseModel):
    distance_mm: int
    angle_deg: float
    height_m: float

class LidarMatrix(BaseModel):
    matrix: List[List[Measurement]]
    timestamp: str


# ----- GENERATION DU POINTCLOUD -----
def create_pointcloud(matrix):
    points = []
    for i, row in enumerate(matrix):
        for j, cell in enumerate(row):
            dist_m = cell.distance_mm / 1000.0
            x = j * 0.02
            y = i * 0.02
            z = dist_m
            points.append((x, y, z))

    msg = PointCloud2()
    msg.header.stamp = node.get_clock().now().to_msg()
    msg.header.frame_id = "lidar_frame"

    msg.height = 1
    msg.width = len(points)

    msg.fields = [
        PointField(name="x", offset=0, datatype=PointField.FLOAT32, count=1),
        PointField(name="y", offset=4, datatype=PointField.FLOAT32, count=1),
        PointField(name="z", offset=8, datatype=PointField.FLOAT32, count=1),
    ]

    msg.is_bigendian = False
    msg.point_step = 12
    msg.row_step = msg.point_step * msg.width
    msg.is_dense = True

    buffer = []
    for p in points:
        buffer.append(struct.pack("fff", *p))

    msg.data = b"".join(buffer)
    return msg


# ----- ENREGISTREMENT AUTOMATIQUE DANS data.json -----

DATAFILE = "data.json"

# Créer fichier si existe pas
if not os.path.exists(DATAFILE):
    with open(DATAFILE, "w") as f:
        json.dump({"data": []}, f)

def save_data(entry):
    with open(DATAFILE, "r") as f:
        content = json.load(f)

    content["data"].append(entry)

    with open(DATAFILE, "w") as f:
        json.dump(content, f, indent=2)


# ----- API POST -----
@app.post("/lidar")
async def receive_lidar(data: LidarMatrix):

    # Publier ROS2
    cloud = create_pointcloud(data.matrix)
    pc_pub.publish(cloud)

    # Sauvegarder raw data
    entry = {
        "timestamp": data.timestamp,
        "matrix": [
            [{"distance_mm": c.distance_mm, "angle_deg": c.angle_deg, "height_m": c.height_m}
             for c in row]
            for row in data.matrix
        ],
        "datetime": datetime.now().isoformat()
    }
    save_data(entry)

    return {"status": "ok", "saved": True}


# ----- Lancer RViz au démarrage -----
launch_rviz()
