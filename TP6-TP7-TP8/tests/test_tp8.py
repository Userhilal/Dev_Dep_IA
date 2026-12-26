"""Tests du TP8 : le pipeline est réellement compilé et exécuté en local, sans cluster.

Il faut KFP (tp8/requirements.txt), absent de l'environnement des TP précédents : ailleurs, ces tests sont ignorés.
    docker run --rm -v "${PWD}:/depot" -w /depot tp8-kfp sh -c "pip install -q pytest && pytest -q tests/test_tp8.py"
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("kfp", reason="KFP absent : voir tp8/requirements.txt")

TP8 = Path(__file__).resolve().parents[1] / "tp8"
F1_ATTENDUS = {"1": "0.8445", "2": "0.8368", "3": "0.7693", "4": "0.7564"}


@pytest.fixture(scope="module")
def dossier(tmp_path_factory):
    """Copie du dossier tp8 : les tests ne laissent aucun fichier dans le dépôt."""
    copie = tmp_path_factory.mktemp("tp8") / "tp8"
    shutil.copytree(TP8, copie, ignore=shutil.ignore_patterns("local_outputs", "__pycache__", "journal.txt", "pipeline.yaml"))
    return copie


def lancer(dossier, *arguments):
    r = subprocess.run([sys.executable, *arguments], cwd=dossier, capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def executer(dossier, seuil, *options):
    """Même chose que lancer.py, mais avec le jeu de données de la copie au lieu de /app/data."""
    script = (dossier / "lancer.py").read_text(encoding="utf-8")
    appel = "pipeline_sentiment(seuil=seuil)"
    assert script.count(appel) == 1
    source = str(dossier / "data" / "demo_reviews.csv")
    (dossier / "lancer_test.py").write_text(script.replace(appel, f"pipeline_sentiment(seuil=seuil, source={source!r})"), encoding="utf-8")
    return lancer(dossier, "lancer_test.py", seuil, *options)


def scores(sortie):
    return dict(re.findall(r"ngram_max = (\d) : F1 macro = ([\d.]+)", sortie))


def test_compilation(dossier):
    assert "pipeline.yaml écrit" in lancer(dossier, "pipeline.py")
    texte = (dossier / "pipeline.yaml").read_text(encoding="utf-8")
    assert len(re.findall(r"^\s+image:", texte, re.M)) == 5          # cinq composants
    assert len(re.findall(r"^\s+condition:", texte, re.M)) == 2      # promotion, refus
    assert "raw: '[1, 2, 3, 4]'" in texte
    assert "comp-signaler-refus" in texte


def test_refus_annonce_au_seuil_0_85(dossier):
    sortie = executer(dossier, "0.85")
    assert scores(sortie) == F1_ATTENDUS
    assert "Refus : F1 = 0.8445, sous le seuil 0.85" in sortie
    assert "Modèle promu" not in sortie


def test_promotion_au_seuil_0_80_puis_cache(dossier):
    premiere = executer(dossier, "0.80", "--cache")
    assert scores(premiere) == F1_ATTENDUS
    assert "Modèle promu (F1 = 0.8445)" in premiere and "Refus" not in premiere
    assert list((dossier / "local_outputs").rglob("champion"))
    seconde = executer(dossier, "0.80", "--cache")
    assert scores(seconde) == {}, "rien n'a changé : aucun entraînement ne doit être refait"


def test_donnees_du_tp8():
    """290 avis avant nettoyage, 217 + 73 après : les nombres annoncés dans le rapport."""
    import pandas as pd

    df = pd.read_csv(TP8 / "data" / "demo_reviews.csv")
    assert len(df) == 290 and set(df.columns) >= {"text", "label"}
