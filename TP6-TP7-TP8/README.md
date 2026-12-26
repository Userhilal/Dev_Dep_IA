# sentiment-app

21-10-2026

Application fil rouge du cours *Développement et déploiement d'applications intelligentes*.
Ce dépôt grandit chaque semaine ; la semaine 1 met en place le cadrage et l'environnement.

## Installation (3 commandes)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Vérifier son installation

```bash
python scripts/check_setup.py    # diagnostic lisible : versions, dossiers, Git
pytest -q                        # mêmes vérifications sous forme de tests
```

La démarche complète de test, étape par étape, est dans `TESTS.md`.

## Structure

```text
sentiment-app/
├── README.md
├── TP1-ENONCE.md    # énoncé du TP de la semaine 1
├── TESTS.md         # démarche à suivre pour le test
├── requirements.txt
├── .gitignore
├── data/            # jeux de données (versionnés par DVC à partir de la semaine 7)
├── models/          # modèles entraînés (jamais dans Git)
├── app/             # API FastAPI (semaine 3)
├── ui/              # Streamlit (semaine 5)
├── tests/           # pytest (semaine 1 : tests d'environnement)
├── scripts/         # utilitaires (check_setup, nouveau cas de cadrage)
└── docs/cadrage/    # fiches de cadrage du TP1
```

## Assistant du cours (TP7, RAG local)

Il faut Ollama lancé, avec le modèle `qwen2.5:3b`. Une fenêtre PowerShell par serveur :

```powershell
pip install -r requirements-rag.txt
python -m rag.ingest --vider
uvicorn api.main:app --port 8010
```

```powershell
$env:API_URL = "http://127.0.0.1:8010"
python -m streamlit run ui/rag_app.py --server.port 8502
```

- Test de l'interface avec le vrai modèle (environ 5 min) : `python scripts/tester_rag_app.py --api http://127.0.0.1:8010`
- Évaluation des réponses : `python -m rag.eval --reponses`
- Rapport : `docs/RAPPORT_TP7.md`

## Pipeline Kubeflow (TP8, sans cluster)

```powershell
cd tp8
docker build -t tp8-kfp .
docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py 0.80 --cache
```

Rapport : `docs/RAPPORT_TP8.md`

## Auteur (monôme)

| Rôle | Nom | Identifiant GitHub | Travail de la semaine 1 |
| --- | --- | --- | --- |
| Monôme | Hind Hilal | [@Userhilal](https://github.com/Userhilal) | |
