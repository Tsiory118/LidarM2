from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
import matplotlib.pyplot as plt
import numpy as np
from queue import Queue
import threading
import json
import csv
from datetime import datetime
import os

# ==================================================
#          FASTAPI + MODELES
# ==================================================
app = FastAPI()

class Measurement(BaseModel):
    distance_mm: int
    angle_deg: float
    height_m: float

class LidarMatrix(BaseModel):
    matrix: List[List[Measurement]]
    timestamp: str

# ==================================================
#          QUEUE POUR DONNEES
# ==================================================
queue = Queue()

# ==================================================
#          THREAD POUR SURFACE 3D
# ==================================================
def plotting_thread():
    plt.ion()
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_subplot(111, projection='3d')

    while True:
        matrix = queue.get()

        # --- S'assurer que la matrice est 8x8 ---
        while len(matrix) < 8:
            matrix.append([Measurement(distance_mm=0, angle_deg=0, height_m=0) for _ in range(8)])
        for row in matrix:
            while len(row) < 8:
                row.append(Measurement(distance_mm=0, angle_deg=0, height_m=0))

        # Convertir en matrice numpy 8x8
        Z = np.array([[c.distance_mm / 1000.0 for c in row] for row in matrix])
        rows, cols = Z.shape
        X, Y = np.meshgrid(np.arange(cols), np.arange(rows))

        ax.clear()
        ax.plot_surface(
            X, Y, Z,
            color="lightgray",
            edgecolor="black",
            linewidth=0.5,
            antialiased=True
        )

        ax.set_title("Surface 3D dynamique (8x8 garanti)")
        ax.set_xlabel("Colonne")
        ax.set_ylabel("Ligne")
        ax.set_zlabel("Distance (m)")
        ax.set_zlim(0, max(1, Z.max() * 1.2))
        ax.view_init(elev=35, azim=45)

        plt.draw()
        plt.pause(0.001)

# Lancer le thread graphique
threading.Thread(target=plotting_thread, daemon=True).start()

# ==================================================
#          FONCTIONS POUR SAUVEGARDE
# ==================================================
def save_to_json(data: dict, filename="data.json"):
    if os.path.exists(filename):
        with open(filename, "r") as f:
            try:
                existing_data = json.load(f)
            except json.JSONDecodeError:
                existing_data = []
    else:
        existing_data = []

    existing_data.append(data)

    with open(filename, "w") as f:
        json.dump(existing_data, f, indent=4)

def save_to_csv(matrix: List[List[Measurement]], timestamp: str, filename="data.csv"):
    with open(filename, "a", newline="") as f:
        writer = csv.writer(f)
        for row in matrix:
            # Remplir les colonnes manquantes pour CSV
            while len(row) < 8:
                row.append(Measurement(distance_mm=0, angle_deg=0, height_m=0))
            writer.writerow([timestamp] + [c.distance_mm for c in row])

# ==================================================
#          ENDPOINT FASTAPI
# ==================================================
@app.post("/lidar")
async def receive_lidar(data: LidarMatrix):
    # --- S'assurer que la matrice est 8x8 ---
    while len(data.matrix) < 8:
        data.matrix.append([Measurement(distance_mm=0, angle_deg=0, height_m=0) for _ in range(8)])
    for row in data.matrix:
        while len(row) < 8:
            row.append(Measurement(distance_mm=0, angle_deg=0, height_m=0))

    # Ajouter à la queue pour affichage
    queue.put(data.matrix)

    # Convertir en dict pour JSON
    matrix_dict = [
        [{"distance_mm": c.distance_mm, "angle_deg": c.angle_deg, "height_m": c.height_m} for c in row]
        for row in data.matrix
    ]
    data_to_save = {"timestamp": data.timestamp, "matrix": matrix_dict}

    # Sauvegarder JSON
    save_to_json(data_to_save)

    # Sauvegarder CSV
    save_to_csv(data.matrix, data.timestamp)

    return {"status": "ok", "updated": True}
