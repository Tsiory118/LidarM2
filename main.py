from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
import matplotlib.pyplot as plt
import numpy as np
from queue import Queue
import threading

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

        # Convertir en matrice 8x8 de hauteurs
        Z = np.array([[c.distance_mm / 1000.0 for c in row] for row in matrix])
        rows, cols = Z.shape
        X, Y = np.meshgrid(np.arange(cols), np.arange(rows))

        ax.clear()

        # --- SURFACE SANS COULEUR ---
        ax.plot_surface(
            X, Y, Z,
            color="lightgray",   # couleur uniforme
            edgecolor="black",   # lignes de maillage
            linewidth=0.5,
            antialiased=True
        )

        ax.set_title("Surface 3D dynamique (sans colormap)")
        ax.set_xlabel("Colonne")
        ax.set_ylabel("Ligne")
        ax.set_zlabel("Distance (m)")
        ax.set_zlim(0, max(1, Z.max() * 1.2))

        # Vue similaire MATLAB
        ax.view_init(elev=35, azim=45)

        plt.draw()
        plt.pause(0.001)


# Lancer le thread graphique
threading.Thread(target=plotting_thread, daemon=True).start()


# ==================================================
#          ENDPOINT FASTAPI
# ==================================================
@app.post("/lidar")
async def receive_lidar(data: LidarMatrix):
    queue.put(data.matrix)
    return {"status": "ok", "updated": True}
