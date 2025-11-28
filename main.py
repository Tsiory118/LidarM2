from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
import threading
from datetime import datetime
from threading import Lock

app = FastAPI()

# --- ROS2 setup ---
rclpy.init()
node = Node("fastapi_lidar_publisher")
publisher = node.create_publisher(LaserScan, '/scan', 10)

def spin_ros():
    rclpy.spin(node)

ros_thread = threading.Thread(target=spin_ros, daemon=True)
ros_thread.start()

# --- Stockage des données en mémoire ---
data_lock = Lock()
all_data = []          # Contient les dernières valeurs
MAX_ENTRIES = 1000     # Nombre max de valeurs à garder en mémoire

# --- Modèle Pydantic pour la matrice 8x8 ---
class Measurement(BaseModel):
    distance_mm: int
    angle_deg: float
    height_m: float

class LidarMatrix(BaseModel):
    matrix: List[List[Measurement]]  # matrice 8x8
    timestamp: str

# --- Endpoint POST pour recevoir les données ---
@app.post("/lidar")
async def receive_lidar(data: LidarMatrix):
    # Publier sur ROS2 : aplatir la matrice pour LaserScan
    msg = LaserScan()
    msg.header.stamp = node.get_clock().now().to_msg()
    msg.header.frame_id = "lidar_frame"
    msg.ranges = [float(cell.distance_mm) for row in data.matrix for cell in row]
    publisher.publish(msg)

    # Ajouter un timestamp détaillé pour chaque réception
    now = datetime.now()
    entry = {
        "matrix": [[{"distance_mm": cell.distance_mm,
                     "angle_deg": cell.angle_deg,
                     "height_m": cell.height_m} for cell in row] for row in data.matrix],
        "date": now.strftime("%Y-%m-%d"),
        "heure": now.strftime("%H"),
        "minute": now.strftime("%M"),
        "seconde": now.strftime("%S"),
        "timestamp": data.timestamp
    }

    # Ajouter en mémoire avec verrou
    with data_lock:
        all_data.append(entry)
        if len(all_data) > MAX_ENTRIES:
            all_data.pop(0)  # garder seulement les N dernières valeurs

    return {"status": "ok", "received_entries": len(data.matrix)*len(data.matrix[0])}

# --- Endpoint GET pour récupérer les données en temps réel ---
@app.get("/lidar")
async def get_lidar_data():
    with data_lock:
        return all_data
