"""Interface RAG (ui/rag_app.py) de bout en bout : vraie page, vraies routes de l'API, vrai index temporaire.

Seul le modèle de langage est remplacé par un faux, et les appels HTTP restent dans le processus de test.
Le corpus du dépôt n'est jamais touché : la page est copiée dans un dossier temporaire.
"""
import shutil
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("chromadb")

import chromadb  # noqa: E402
import httpx  # noqa: E402
from chromadb.config import Settings  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from api.rag_router import router  # noqa: E402
from rag.generate import RagPipeline  # noqa: E402
from rag.index import Embedder  # noqa: E402
from rag.ingest import ingerer  # noqa: E402
from rag.retrieve import Retriever  # noqa: E402
from tests.test_rag import DOC_DOCKER, DOC_MLFLOW, FakeLLM  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
API = "http://api-de-test"
QUESTION = "Comment lance-t-on l'interface MLflow ?"


@pytest.fixture(scope="module")
def emb():
    return Embedder()


@pytest.fixture
def depot(tmp_path, monkeypatch, emb):
    """Petit dépôt temporaire (page + corpus) et API en mémoire branchée dessus."""
    corpus = tmp_path / "data" / "corpus"
    corpus.mkdir(parents=True)
    (tmp_path / "ui").mkdir()
    shutil.copy(RACINE / "ui" / "rag_app.py", tmp_path / "ui" / "rag_app.py")
    (corpus / "TP5_enonce.md").write_text(DOC_MLFLOW, encoding="utf-8")
    monkeypatch.chdir(tmp_path)                       # l'API lit data/corpus depuis le dossier courant
    monkeypatch.setenv("API_URL", API)

    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"), settings=Settings(anonymized_telemetry=False))
    col = client.get_or_create_collection("test_ui", metadata={"hnsw:space": "cosine"})
    ingerer(corpus, col=col, emb=emb)
    app = FastAPI()
    app.include_router(router)
    app.state.rag = RagPipeline(llm=FakeLLM(), retriever=Retriever(emb=emb, col=col))
    api = TestClient(app)
    monkeypatch.setattr(httpx, "get", lambda url, **kw: api.get(url.removeprefix(API)))
    monkeypatch.setattr(httpx, "post", lambda url, json=None, **kw: api.post(url.removeprefix(API), json=json))
    return tmp_path


def ouvrir(depot):
    at = AppTest.from_file(str(depot / "ui" / "rag_app.py"), default_timeout=120).run()
    assert not at.exception
    return at


def sources(depot):
    return {h["source"] for h in httpx.post(f"{API}/v1/rag/ask", json={"question": "Réseau entre conteneurs", "k": 10}).json()["sources"]}


def bouton(at, libelle):
    return next(b for b in at.button if b.label == libelle)


def test_onglet_interroger_affiche_reponse_et_citation(depot):
    at = ouvrir(depot)
    assert [t.label for t in at.tabs] == ["Interroger", "Corpus"]
    assert at.sidebar.success[0].value == "API joignable"
    at.text_area[0].input(QUESTION)
    bouton(at, "Interroger").click().run()
    assert not at.exception
    assert at.main.success[0].value == "Réponse fondée."
    mesures = {m.label: m.value for m in at.main.metric}
    assert mesures["Abstention"] == "non" and mesures["Citations rejetées"] == "0"
    assert any("(1)" in s.value for s in at.subheader if s.value.startswith("Citations"))


def test_question_trop_courte(depot):
    at = ouvrir(depot)
    at.text_area[0].input("ok")
    bouton(at, "Interroger").click().run()
    assert "au moins 3 caractères" in at.error[0].value


def test_ajout_puis_retrait_visibles_sans_redemarrer_l_api(depot, tmp_path):
    """Le retrait passe par l'API : le document ne doit plus être servi juste après."""
    nouveau = tmp_path / "TP6_enonce.md"
    nouveau.write_text(DOC_DOCKER, encoding="utf-8")
    at = ouvrir(depot)
    at.text_input(key="chemin_local").input(str(nouveau))
    at.button(key="ajouter").click().run()
    assert not at.exception and any("réindexation terminée" in s.value for s in at.success)
    assert "TP6_enonce.md" in sources(depot)

    at.selectbox(key="a_retirer").select("TP6_enonce.md").run()
    at.checkbox(key="confirme").check().run()
    at.button(key="retirer").click().run()
    assert not at.exception
    assert not (depot / "data" / "corpus" / "TP6_enonce.md").exists()
    assert sources(depot) == {"TP5_enonce.md"}
    assert not any("redémarrez-la (Ctrl+C" in w.value for w in at.warning)


def test_fichier_non_markdown_et_doublon_refuses(depot, tmp_path):
    texte = tmp_path / "notes.txt"
    texte.write_text("texte", encoding="utf-8")
    at = ouvrir(depot)
    at.text_input(key="chemin_local").input(str(texte))
    at.button(key="ajouter").click().run()
    assert "n'accepte que des fichiers Markdown" in at.error[0].value
    at.text_input(key="chemin_local").input(str(depot / "data" / "corpus" / "TP5_enonce.md"))
    at.button(key="ajouter").click().run()
    assert "existe déjà" in at.error[0].value


def test_api_arretee(depot, monkeypatch):
    def refuse(*a, **k):
        raise httpx.ConnectError("refus")
    monkeypatch.setattr(httpx, "get", refuse)
    monkeypatch.setenv("API_URL", "http://localhost:8010")
    at = ouvrir(depot)
    assert at.sidebar.error[0].value.endswith("uvicorn api.main:app --port 8010")
