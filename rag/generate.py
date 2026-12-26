"""Génération : prompt avec contexte délimité, réponse JSON validée, citations vérifiées."""
from __future__ import annotations

import os
import re
from difflib import SequenceMatcher

from llm.client import LLMClient
from rag.prompts import SYSTEM_RAG
from rag.retrieve import Hit, Retriever, mots_cles
from rag.schemas import Citation, RagAnswer
from rag.structured import ask_structured

SEUIL_PERTINENCE = float(os.getenv("RAG_SEUIL", "0.60"))   # garde-fou grossier : en dessous, abstention sans appel LLM


def formater_contexte(hits: list[Hit]) -> str:
    """Chaque passage est numéroté et délimité ; la source est donnée pour la citation."""
    blocs = []
    for i, h in enumerate(hits, 1):
        blocs.append(f'<passage n="{i}" source="{h.source}" section="{h.section}">\n{h.texte}\n</passage>')
    return "<contexte>\n" + "\n".join(blocs) + "\n</contexte>"


MOTS_COURT = 3          # en dessous, un extrait ne prouve rien (« Forte » figure partout)
MOTS_MIN = 6            # longueur minimale, en mots, d'un morceau gardé à la place de l'extrait entier
EXTRAIT_MAX = 300       # limite de Citation.extrait


def _mots(texte: str) -> list[tuple[str, int, int]]:
    """[(mot comparable, début, fin)] : casse, ponctuation de bord et marques Markdown sont ignorées."""
    paires = []
    for m in re.finditer(r"\S+", texte):
        cle = m.group().replace("’", "'").lower().strip("`*_|\"«»“”()[]{}<>…,;:.!?⚠")
        if any(car.isalnum() for car in cle):
            paires.append((cle, m.start(), m.end()))
    return paires


def _partie_exacte(extrait: str, passage: str) -> str | None:
    """Plus longue suite de mots de l'extrait présente telle quelle dans le passage, ou None.

    Elle doit couvrir l'extrait entier (MOTS_COURT mots au moins), ou MOTS_MIN mots et la moitié de l'extrait.
    Le texte renvoyé est celui du passage : une citation affichée est donc toujours exacte.
    """
    a, b = _mots(extrait), _mots(passage)
    m = SequenceMatcher(None, [x[0] for x in a], [x[0] for x in b], autojunk=False).find_longest_match()
    entier = m.size == len(a) and m.size >= MOTS_COURT
    if not entier and (m.size < MOTS_MIN or 2 * m.size < len(a)):
        return None
    debut = b[m.b][1]
    fins = [fin for _, _, fin in b[m.b : m.b + m.size] if fin - debut <= EXTRAIT_MAX]
    return passage[debut : fins[-1]] if fins else None      # découpé dans le passage, ponctuation comprise


def verifier_citations(reponse: RagAnswer, hits: list[Hit], question: str = "") -> tuple[RagAnswer, list[Citation]]:
    """Garde les citations dont l'extrait figure vraiment dans un passage fourni.

    Un extrait mêlant du vrai et de l'ajouté est ramené à sa partie exacte ; la source et la section
    sont celles du passage où elle se trouve, pas celles que le modèle annonce. Un extrait exact mais sans
    aucun mot significatif commun avec la question ou la réponse ne prouve rien : il est rejeté aussi.
    """
    valides, rejetees = [], []
    sujet = set(mots_cles(f"{question} {reponse.reponse}"))
    for c in reponse.citations:
        # Le fichier annoncé d'abord : une même phrase peut figurer dans plusieurs passages.
        candidats = [(h, _partie_exacte(c.extrait, h.texte)) for h in sorted(hits, key=lambda h: h.source != c.source)]
        trouves = [(h, t) for h, t in candidats if t and sujet & set(mots_cles(t))]
        if not trouves:
            rejetees.append(c)
            continue
        h, texte = max(trouves, key=lambda x: len(_mots(x[1])))
        citation = Citation(source=h.source, section=h.section, extrait=texte)
        if citation not in valides:
            valides.append(citation)
    if not valides and not reponse.hors_corpus:
        # Aucune citation vérifiable : on dégrade en abstention plutôt que de livrer une réponse non fondée.
        reponse = RagAnswer(
            reponse="Je ne peux pas étayer de réponse à partir du cours : " + reponse.reponse,
            citations=[], confiance=min(reponse.confiance, 0.3), hors_corpus=True,
        )
    else:
        reponse = reponse.model_copy(update={"citations": valides})
    return reponse, rejetees


def relance_citation(rejetees: list[Citation]) -> str:
    """Message ajouté à la question quand aucune citation n'a été retrouvée dans les passages."""
    fautes = "\n".join(f"- {c.extrait}" for c in rejetees)
    return (
        "\n\nTa réponse précédente citait des extraits introuvables dans les passages :\n" + fautes +
        "\nRecopie mot pour mot 6 à 25 mots qui se suivent dans un seul passage. "
        "Si aucun passage ne répond à la question, mets hors_corpus à true, sans citation."
    )


class RagPipeline:
    def __init__(self, llm: LLMClient | None = None, retriever: Retriever | None = None) -> None:
        self.llm = llm or LLMClient()
        self.retriever = retriever or Retriever()

    def ask(self, question: str, k: int = 4, tp: str | None = None) -> dict:
        hits = self.retriever.search(question, k=k, tp=tp)
        if not hits or max(h.score for h in hits) < SEUIL_PERTINENCE:
            reponse = RagAnswer(
                reponse="Le cours ne semble pas traiter cette question.",
                citations=[], confiance=0.0, hors_corpus=True,
            )
            return {"answer": reponse.model_dump(), "hits": [h.__dict__ for h in hits], "citations_rejetees": 0, "llm_appele": False}

        user = formater_contexte(hits) + f"\n\nQuestion : {question}"
        try:
            brute = ask_structured(self.llm, RagAnswer, SYSTEM_RAG, user)
        except Exception as err:                      # JSON invalide deux fois, délai, serveur absent
            brute = RagAnswer(reponse=f"Réponse indisponible ({type(err).__name__}).",
                              citations=[], confiance=0.0, hors_corpus=True)
        reponse, rejetees = verifier_citations(brute, hits, question)
        latence = self.llm.last_latency_s
        if rejetees and reponse.hors_corpus:          # aucune citation exacte : une seule relance, ciblée
            try:
                brute = ask_structured(self.llm, RagAnswer, SYSTEM_RAG, user + relance_citation(rejetees), essais=1)
                reponse, rejetees = verifier_citations(brute, hits, question)
                latence += self.llm.last_latency_s
            except Exception:                         # la relance a échoué : l'abstention est conservée
                pass
        return {
            "answer": reponse.model_dump(),
            "hits": [h.__dict__ for h in hits],
            "citations_rejetees": len(rejetees),
            "llm_appele": True,
            "latence_s": round(latence, 2),
        }
