"""Recherche des passages les plus proches d'une question : par le sens (embedding) et par les mots (BM25)."""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from rag.index import Embedder, get_collection


@dataclass
class Hit:
    texte: str
    source: str
    section: str
    tp: str
    score: float          # similarité cosinus, 1 = identique


MOTS_VIDES = set(
    "a au aux avec ce ces cette comment d dans de des du elle en entre est et il l la le les n ne on ou par pas "
    "plus pour pourquoi qu quand que quel quelle quelles quels qui quoi s sans se si sont sur un une y".split()
)
RRF = 60              # constante habituelle de la fusion de rangs (reciprocal rank fusion)


def mots_cles(texte: str) -> list[str]:
    """Mots sans accent, sans mots vides, coupés à 7 lettres pour rapprocher singulier et pluriel."""
    sans_accent = "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")
    return [m[:7] for m in re.findall(r"[a-z0-9]+", sans_accent) if len(m) > 1 and m not in MOTS_VIDES]


def scores_bm25(question: str, textes: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Score BM25 de chaque texte : mots de la question présents, les mots rares comptant davantage."""
    sacs = [Counter(mots_cles(t)) for t in textes]
    longueurs = [sum(s.values()) for s in sacs]
    moyenne = sum(longueurs) / max(len(longueurs), 1) or 1
    scores = [0.0] * len(textes)
    for mot in set(mots_cles(question)):
        presents = sum(1 for s in sacs if s[mot])
        idf = math.log(1 + (len(textes) - presents + 0.5) / (presents + 0.5))
        for i, s in enumerate(sacs):
            if s[mot]:
                scores[i] += idf * s[mot] * (k1 + 1) / (s[mot] + k1 * (1 - b + b * longueurs[i] / moyenne))
    return scores


class Retriever:
    def __init__(self, emb: Embedder | None = None, col=None) -> None:
        self.emb = emb or Embedder()
        self.col = col if col is not None else get_collection()

    def search(self, question: str, k: int = 4, tp: str | None = None) -> list[Hit]:
        """Fusionne deux classements. `score` reste la similarité cosinus, celle que RAG_SEUIL contrôle."""
        n = self.col.count()
        if n == 0:
            return []
        where = {"tp": tp} if tp else None
        res = self.col.query(query_embeddings=self.emb.encode([question]), n_results=n, where=where)
        hits = [
            Hit(doc, meta["source"], meta["section"], meta["tp"], score=1.0 - dist)
            for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]
        lexical = scores_bm25(question, [h.texte for h in hits])
        fusion = [1 / (RRF + rang) for rang in range(len(hits))]          # hits est déjà trié par le sens
        for rang, i in enumerate(sorted(range(len(hits)), key=lambda i: -lexical[i])):
            if lexical[i] > 0:
                fusion[i] += 1 / (RRF + rang)
        return [hits[i] for i in sorted(range(len(hits)), key=lambda i: -fusion[i])[:k]]
