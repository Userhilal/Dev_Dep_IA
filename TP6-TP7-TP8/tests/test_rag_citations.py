"""Citations du RAG : seules les parties recopiées mot pour mot sont gardées, et la relance reste unique."""
import json

import pytest

pytest.importorskip("chromadb")
pytest.importorskip("sentence_transformers")

from pydantic import BaseModel  # noqa: E402

from llm.client import LLMClient, LLMConfig  # noqa: E402
from rag.generate import EXTRAIT_MAX, RagPipeline, verifier_citations  # noqa: E402
from rag.retrieve import Hit, scores_bm25  # noqa: E402
from rag.schemas import Citation, RagAnswer  # noqa: E402

PIEGES = Hit("1.6 Pièges fréquents\n- ⚠ **Premier appel très lent** : le modèle se charge en mémoire. "
             "Ollama le décharge après 5 minutes d'inactivité (`OLLAMA_KEEP_ALIVE` pour changer).",
             "Chapitre4_support.md", "1.6 Pièges fréquents", "AUTRE", 0.7)
CHUNKS = Hit("4.7 Tableau\n| Taille des chunks (`MOTS_MAX`) | 150 mots | Contexte plus complet, mais recherche moins précise |",
             "Chapitre4_support.md", "4.7 Tableau", "AUTRE", 0.6)
PREREQUIS = Hit("3. Télécharger le modèle\n```powershell ollama pull qwen2.5:3b ollama list ```",
                "TP7_prerequis.md", "3. Télécharger le modèle", "TP7", 0.8)
HITS = [PREREQUIS, PIEGES, CHUNKS]


def verifier(extrait, source="Chapitre4_support.md", reponse="Le modèle se charge : ollama pull, 150 mots"):
    r = RagAnswer(reponse=reponse, confiance=0.9, citations=[Citation(source=source, section="annoncée", extrait=extrait)])
    return verifier_citations(r, HITS)


def test_extrait_exact_malgre_la_mise_en_forme():
    reponse, rejetees = verifier("`ollama pull qwen2.5:3b`", "TP7_prerequis.md")
    assert not rejetees and not reponse.hors_corpus
    assert reponse.citations[0].extrait == "ollama pull qwen2.5:3b"


def test_extrait_melange_ramene_a_sa_partie_exacte_et_a_sa_vraie_source():
    """Cas relevé avec qwen2.5:3b : ajout au milieu, et mauvais fichier annoncé."""
    reponse, rejetees = verifier("Premier appel très lent (plus de 60 s) : le modèle se charge en mémoire. "
                                 "Ollama le décharge après 5 minutes d'inactivité", "TP7_prerequis.md")
    c = reponse.citations[0]
    assert not rejetees and "60" not in c.extrait
    assert c.extrait in PIEGES.texte and c.source == PIEGES.source and c.section == PIEGES.section


@pytest.mark.parametrize("extrait", [
    "Confiance : Forte",                                            # inventé
    "mots",                                                         # présent, mais ne prouve rien
    "La taille maximale est de 900 mots",                           # chiffre faux
    "le modèle se décharge de la mémoire après 60 minutes d'inactivité",   # reformulé
])
def test_extrait_inexact_devient_abstention(extrait):
    reponse, rejetees = verifier(extrait)
    assert reponse.hors_corpus and reponse.citations == [] and len(rejetees) == 1


def test_ponctuation_du_passage_conservee():
    reponse, _ = verifier("**Premier appel très lent** le modèle se charge en mémoire")
    assert "très lent** : le modèle" in reponse.citations[0].extrait


def test_extrait_exact_mais_sans_rapport_rejete():
    """Cas relevé avec qwen2.5:3b : une phrase bien présente, mais qui ne parle pas du sujet."""
    reponse, rejetees = verifier("Ollama le décharge après 5 minutes d'inactivité", reponse="Le chevauchement vaut 2.")
    assert reponse.hors_corpus and len(rejetees) == 1


def test_recherche_par_les_mots_complete_la_recherche_par_le_sens():
    """BM25 seul : le mot rare de la question l'emporte, accents et pluriels ignorés."""
    textes = ["Le modèle répond en français.", "| Chevauchement | 20 mots |", "Les chunks font 150 mots."]
    scores = scores_bm25("Quels chevauchements sont utilisés ?", textes)
    assert scores[1] > 0 and scores[0] == scores[2] == 0
    assert scores_bm25("de la du", textes) == [0.0, 0.0, 0.0]


def test_extrait_affiche_toujours_present_et_borne():
    long = Hit(" ".join(f"mot{i}" for i in range(150)), "a.md", "s", "AUTRE", 0.9)
    r = RagAnswer(reponse="mot3", confiance=1, citations=[Citation(source="a.md", extrait=long.texte[:300])])
    c = verifier_citations(r, [long])[0].citations[0]
    assert c.extrait in long.texte and len(c.extrait) <= EXTRAIT_MAX


class Recherche:
    def search(self, question, k=4, tp=None):
        return HITS


class LLMScript:
    """Rejoue des sorties prévues et garde les messages reçus."""
    last_latency_s = 1.0

    def __init__(self, *sorties):
        self.sorties, self.messages, self.schemas = list(sorties), [], []

    def chat(self, system, user, *, json_mode=False):
        self.messages.append(user)
        self.schemas.append(json_mode)
        return self.sorties.pop(0)


def sortie(extrait):
    return json.dumps({"reponse": "r", "confiance": 0.9, "hors_corpus": False,
                       "citations": [{"source": "TP7_prerequis.md", "extrait": extrait}]})


def test_relance_unique_apres_une_citation_fausse():
    llm = LLMScript(sortie("une phrase inventée de toutes pièces ici"), sortie("ollama pull qwen2.5:3b"))
    r = RagPipeline(llm=llm, retriever=Recherche()).ask("Quel est le rôle d'ollama pull ?")
    assert not r["answer"]["hors_corpus"] and r["latence_s"] == 2.0
    assert "une phrase inventée" in llm.messages[1]


def test_deux_citations_fausses_restent_une_abstention():
    llm = LLMScript(sortie("une phrase inventée de toutes pièces ici"), sortie("une autre phrase inventée elle aussi"))
    r = RagPipeline(llm=llm, retriever=Recherche()).ask("Quelle commande ?")
    assert r["answer"]["hors_corpus"] and r["answer"]["citations"] == [] and len(llm.messages) == 2


def test_relance_en_echec_conserve_l_abstention():
    llm = LLMScript(sortie("une phrase inventée de toutes pièces ici"), "pas du JSON")
    r = RagPipeline(llm=llm, retriever=Recherche()).ask("Quelle commande ?")
    assert r["answer"]["hors_corpus"] and r["citations_rejetees"] == 1


def test_schema_impose_au_modele():
    llm = LLMScript(sortie("ollama pull qwen2.5:3b"))
    RagPipeline(llm=llm, retriever=Recherche()).ask("Quelle commande ?")
    schema = llm.schemas[0]
    assert schema["required"] == ["reponse", "citations", "confiance", "hors_corpus"]
    assert schema["$defs"]["Citation"]["required"] == ["source", "section", "extrait"]
    assert "citations" not in RagAnswer.model_json_schema()["required"]      # le contrat du kit est inchangé


@pytest.mark.parametrize("mode, attendu", [(False, None), (True, "json_object"), ({"type": "object"}, "json_schema")])
def test_format_demande_au_serveur(monkeypatch, mode, attendu):
    recu = {}

    class Message(BaseModel):
        content: str = "ok"

    def create(**kw):
        recu.update(kw)
        return type("R", (), {"usage": None, "choices": [type("C", (), {"message": Message()})()]})()

    client = LLMClient(LLMConfig(base_url="http://localhost:1/v1", api_key="x"))
    monkeypatch.setattr(client._client.chat.completions, "create", create)
    assert client.chat("s", "u", json_mode=mode) == "ok"
    assert recu.get("response_format", {}).get("type") == attendu
