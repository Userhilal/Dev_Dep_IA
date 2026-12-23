"""T3 : embeddings et similarités cosinus. Modifiez la liste PHRASES pour vos essais."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rag.index import Embedder  # noqa: E402

PHRASES = [
    "L'avis du client est négatif",
    "L'acheteur n'est pas satisfait de sa commande",
    "Le conteneur redémarre en boucle",
    "docker compose affiche l'état Restarting",
    "Il va pleuvoir demain à Casablanca",
]
emb = Embedder()
E = np.array(emb.encode(PHRASES))
print(f"{len(PHRASES)} phrases, vecteurs de dimension {E.shape[1]}, norme de la première : {np.linalg.norm(E[0]):.2f}\n")
np.set_printoptions(precision=2, suppress=True)
print(E @ E.T)
print()
for i, p in enumerate(PHRASES):
    print(f"  {i} : {p}")
