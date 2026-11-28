# TP 5 : MLflow et DVC, version complète

Projet fil rouge : `sentiment-app`. Ce document réunit le déroulé du TP, les commandes et les explications. Il indique aussi, pour chaque opération, où elle est présentée dans les autres ressources du cours et où se trouve le code.

**Durée et travail.** Travail individuel. Le livrable est décrit à la section 8.

---

## 0. Comment lire ce document

Chaque opération du TP apparaît dans la carte de la section 1, avec trois renvois :

- **Présentée dans** : la section de l'énoncé (`TP5_enonce.md`), de l'aide-mémoire (`README.md`), du support (`support-mlops-dvc-mlflow-fusionne.pdf`) ou de la présentation (`TP5_MLflow_DVC.pptx`) où elle est expliquée ;
- **Code** : le fichier et la fonction (ou la ligne) qui l'implémentent ;
- **Commande** : la commande à taper.

Les numéros de ligne correspondent à la version livrée du projet. Si vous modifiez le code, cherchez la fonction par son nom.

---

## 1. Carte des opérations

| # | Opération | Présentée dans | Code | Commande principale |
|---|---|---|---|---|
| 1 | Installer les dépendances | README §1 ; énoncé §2 | `requirements.txt` | `pip install -r requirements.txt` |
| 2 | Définir la base de suivi MLflow | README §1 ; énoncé §2 | variable `MLFLOW_TRACKING_URI`, lue par MLflow | `$env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"` |
| 3 | Initialiser Git et DVC | README §2 ; énoncé §5.1 ; support, « Versionner les données avec DVC » ; présentation, diapositive 9 | dossier `.dvc/` | `git init`, `dvc init`, `git ls-files .dvc` |
| 4 | Générer le jeu de données | README §3 ; énoncé §5.2 | `src/make_demo.py` : `generer` (l. 43), `main` (l. 71) | `python src/make_demo.py` |
| 5 | Suivre le CSV avec DVC | README §3 ; énoncé §5.2 ; support, « Versionner les données avec DVC » | `data/demo_reviews.csv.dvc`, règle `!data/*.dvc` dans `.gitignore` | `dvc add data/demo_reviews.csv` |
| 6 | Configurer un remote et envoyer les données | README §3 ; énoncé §5.3 ; support, « Versionner les données avec DVC » | `.dvc/config` | `dvc remote add -d`, `dvc push` |
| 7 | Nettoyer, dédoublonner, découper | README §4 ; énoncé §6.1 ; support, « Pipelines reproductibles » | `src/prepare.py` : `nettoyer` (l. 19), `preparer` (l. 26) | `python src/prepare.py data/demo_reviews.csv` |
| 8 | Entraîner et journaliser un run | énoncé §3.1 et §3.2 ; README §5 ; support, « Suivi des expériences et registre de modèles » ; présentation, diapositive 5 | `src/train.py` : `construire_pipeline` (l. 33), `entrainer` (l. 43), `main` (l. 52), journalisation (l. 81 à 86) | `python src/train.py` |
| 9 | Enregistrer params, métrique, artefact et modèle | énoncé §3.1 ; README §5 ; support, « Tracking des hyperparamètres et des métriques » ; présentation, diapositive 5 | `src/train.py` l. 81 à 86 : `log_param`, `log_metric`, `log_artifact`, `log_model` | voir l'opération 8 |
| 10 | Faire varier un paramètre (expérience) | énoncé §3.2 et §6.3 ; README §5 ; support, « Expériences DVC » | `params.yaml`, option `--set-param` | `dvc exp run --set-param train.ngram_max=3` |
| 11 | Comparer les essais dans MLflow | énoncé §3.2 ; README §5 ; support, « Suivi des expériences » | interface MLflow ; script de comparaison (README §5) | `mlflow ui --backend-store-uri $env:MLFLOW_TRACKING_URI` |
| 12 | Sélectionner le meilleur run et promouvoir | énoncé §4.1 ; README §6 ; support, « Le registre de modèles » ; présentation, diapositives 7 et 8 | `src/promote.py` : `promouvoir` (l. 21), `search_runs` (l. 32), `register_model` (l. 47), alias (l. 50) | `python src/promote.py` |
| 13 | Tester le refus sous le seuil | énoncé §4.2 ; README §6 | `src/promote.py`, `main` (l. 54) ; seuil dans `params.yaml`, section `promote` | modifier `min_f1`, puis `python src/promote.py` |
| 14 | Charger et prédire avec le modèle | README §7 ; support, « Charger le modèle servi » | `src/predict.py` : `charger` (l. 22), `charger_registre` (l. 27), `predire` (l. 34), `main` (l. 39) | `python src/predict.py --registre "..."` |
| 15 | Décrire le pipeline | énoncé §6.1 ; README §4 ; support, « Déclarer un pipeline » ; présentation, diapositive 10 | `dvc.yaml` (étapes `prepare` et `train`) | `dvc dag` |
| 16 | Relancer le pipeline sélectivement | énoncé §6.2 ; README §4 ; support, « Exécution sélective avec dvc repro » | `dvc.yaml`, `dvc.lock` | `dvc repro` |
| 17 | Lancer l'entraînement avec MLflow Projects | énoncé §8 bis ; README §10 ; support, « Dictionnaire » (entrées MLproject et python_env.yaml) ; présentation, diapositive 12 | `MLproject`, `python_env.yaml`, option `--ngram-max` de `src/train.py` | `mlflow run . -e train -P ngram_max=3 --experiment-name sentiment-app --env-manager local` |
| 18 | Tester le projet | énoncé §7 ; README §8 | `tests/` (30 tests) | `pytest -q` |
| 19 | Vérifier la cohérence des fichiers | README §8 ; `tests/test_pipeline_files.py` | `dvc.yaml`, `params.yaml`, `MLproject`, `python_env.yaml` | `pytest tests/test_pipeline_files.py` |
| 20 | Retrouver la définition d'un terme | support, « Dictionnaire » | aucun | aucune |

---

## 2. Déroulé du TP

### Étape 1 : préparer l'environnement

Créez un environnement virtuel, puis installez les dépendances. Le fichier `requirements.txt` fixe les versions minimales. MLflow doit être en version 3.x.

```powershell
cd sentiment-app
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Définissez la base de suivi MLflow. Sans cette variable, MLflow écrit dans le dossier `mlruns/` et les commandes suivantes ne retrouvent pas les runs.

```powershell
$env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"
```

Si PowerShell refuse l'activation, exécutez une seule fois `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. Si `py` n'est pas reconnu, utilisez `python` à la place de `py -3`.

**Vérification.** `python -c "import mlflow, dvc, sklearn; print(mlflow.__version__, sklearn.__version__)"` affiche deux versions sans erreur.

### Étape 2 : initialiser Git et DVC

DVC s'appuie sur Git. Le dépôt Git doit donc exister avant `dvc init`. Commencez par identifier votre situation, puis suivez la ligne correspondante.

**2.1 Identifier l'état du dépôt.**

```powershell
Test-Path .git
Test-Path .dvc
```

| `Test-Path .git` | `Test-Path .dvc` | Situation | Action |
|---|---|---|---|
| `False` | `False` | dépôt neuf | 2.2 en entier |
| `True` | `False` | Git existe, DVC non | 2.2 à partir de `dvc init` |
| `True` | `True` | DVC est déjà initialisé | passer à 2.3 |

**2.2 Initialiser Git et DVC.**

```powershell
git init                         # seulement si Test-Path .git vaut False
git add .
git commit -m "Projet initial"
dvc init                         # ne pas ajouter -f
git add .dvc .dvcignore
git commit -m "Initialisation de DVC"
```

Si `git add .` ajoute `data/demo_reviews.csv` (le CSV existe déjà et n'est pas encore ignoré), retirez-le avec `git rm --cached data/demo_reviews.csv` avant de committer. L'étape 3.2 explique ce cas.

**Cas `ERROR: failed to initiate DVC - '.dvc' exists`.** Cela signifie que `.dvc/` existe déjà. N'utilisez pas `dvc init -f` : cette option réinitialise la configuration de DVC et peut effacer un stockage distant déjà configuré. Passez directement à 2.3.

**Explication.** `dvc init` crée `.dvc/`, qui contient la configuration (`.dvc/config`), un fichier `.dvc/.gitignore` et des dossiers temporaires. La configuration est versionnée dans Git. Le cache et les dossiers temporaires ne le sont pas.

**2.3 Vérifier ce que Git suit dans `.dvc/`.**

```powershell
git ls-files .dvc
```

Résultat attendu : exactement `.dvc/.gitignore` et `.dvc/config`. Si la liste contient `.dvc/tmp/...`, un fichier temporaire est suivi par erreur. Retirez-le du suivi :

```powershell
git rm -r --cached .dvc/tmp
git add .dvc/.gitignore
git commit -m "Ne pas suivre .dvc/tmp"
git ls-files .dvc
```

Après correction, `git ls-files .dvc` ne doit plus afficher `.dvc/tmp`, et `git status` ne doit plus signaler `.dvc/tmp/lock`.

### Étape 3 : générer et suivre les données

```powershell
python src/make_demo.py
```

Sortie attendue : `290 avis écrits dans ...\data\demo_reviews.csv`, suivie de la répartition des labels (`145 positifs, 145 négatifs`, puis `dont 100 avis mitigés et 30 neutres`).

**Explication.** La graine fixée dans `src/make_demo.py` rend le jeu toujours identique. Les avis mixtes (un éloge et une critique) reçoivent le label `neutre`.

**3.1 Vérifier que Git ne bloque pas le fichier `.dvc`.** Le dossier `data/` est souvent ignoré par Git. DVC doit pourtant écrire `data/demo_reviews.csv.dvc`, et Git doit pouvoir le suivre.

```powershell
git check-ignore data/demo_reviews.csv.dvc
$LASTEXITCODE
```

- Aucune sortie et `1` : le fichier n'est pas ignoré. Passez à 3.2.
- Le chemin s'affiche et `$LASTEXITCODE` vaut `0` : une règle l'ignore. Ouvrez `.gitignore` (`notepad .gitignore`). Si vous voyez une ligne `data/`, remplacez-la par ces trois lignes :

```gitignore
data/*
!data/*.dvc
!data/.gitignore
```

Les trois lignes ont chacune un rôle. `data/*` ignore le contenu du dossier, `!data/*.dvc` réinclut les fichiers `.dvc`, et `!data/.gitignore` réinclut le `.gitignore` que DVC peut créer. Il faut écrire `data/*` et non `data/` : Git ne peut pas réinclure un fichier dont le dossier parent est ignoré.

Ces lignes s'écrivent dans le fichier `.gitignore`, jamais dans PowerShell. Enregistrez le fichier, puis relancez `git check-ignore data/demo_reviews.csv.dvc` : la sortie doit être vide et `$LASTEXITCODE` doit valoir `1`.

Vérifiez aussi que le CSV reste ignoré (la commande doit renvoyer `0`) :

```powershell
git check-ignore --no-index data/demo_reviews.csv
$LASTEXITCODE
```

**3.2 Retirer le CSV de Git s'il y est déjà suivi.** Si Git suit déjà le CSV, `dvc add` refuse de le prendre en charge.

```powershell
git ls-files data/demo_reviews.csv
```

Si la commande affiche `data/demo_reviews.csv`, retirez le fichier du suivi Git (le fichier reste sur le disque) :

```powershell
git rm --cached data/demo_reviews.csv
git commit -m "Retirer le CSV de Git"
```

Si la commande ne renvoie rien, passez à l'étape suivante.

**3.3 Ajouter le CSV à DVC.**

```powershell
dvc add data/demo_reviews.csv
Test-Path data\demo_reviews.csv.dvc
```

Résultat attendu : `True`. Si `dvc add` échoue, lisez le message :

- `bad DVC file name ... is git-ignored` : la règle de 3.1 n'est pas corrigée.
- Un message indiquant que le fichier est suivi par Git : appliquez 3.2.

**Explication.** `dvc add` calcule le hash du CSV, place le fichier dans le cache, et écrit le hash dans `data/demo_reviews.csv.dvc`. Git suit ce petit fichier, pas les données.

**3.4 Versionner le fichier `.dvc` dans Git.** Le fichier `data/.gitignore` n'est pas toujours créé par DVC. Ajoutez-le seulement s'il existe.

```powershell
git add data/demo_reviews.csv.dvc .gitignore
if (Test-Path data\.gitignore) { git add data\.gitignore }
git commit -m "Données versionnées avec DVC"
git ls-files data
```

Résultat attendu : `data/demo_reviews.csv.dvc` apparaît dans la liste, et `data/demo_reviews.csv` n'y apparaît pas.

**3.5 Configurer un stockage distant.** Vérifiez d'abord les remotes existants :

```powershell
New-Item -ItemType Directory -Force -Path C:\dvc-remote | Out-Null
dvc remote list
```

- La liste est vide : ajoutez le remote, puis versionnez la configuration.

```powershell
dvc remote add -d monstockage C:\dvc-remote
git add .dvc/config
git commit -m "Stockage distant DVC"
```

- `monstockage` existe déjà mais pointe ailleurs : remplacez-le avec `dvc remote add -f -d monstockage C:\dvc-remote`, puis committez `.dvc/config`.
- `monstockage` existe déjà avec la bonne adresse : ne rien faire.

Envoyez ensuite les données :

```powershell
dvc push
dvc status -c
```

Résultat attendu de `dvc status -c` : `Cache and remote 'monstockage' are in sync.` Lors du premier envoi, `dvc push` affiche les fichiers envoyés ; lors des envois suivants, il affiche `Everything is up to date.`

**Explication.** `dvc push` copie le cache vers le remote. `dvc pull` fait l'inverse, sur un autre poste par exemple. Le remote est un dossier ici. En projet réel, ce serait un bucket S3, un serveur SSH ou un autre stockage partagé.

**3.6 Vérifier l'étape.**

```powershell
git log --oneline -5
git status --short
dvc status -c
```

`git status --short` ne doit lister aucun fichier du dossier `data/`. Un avertissement du type `Output 'models/sentiment.joblib' ... is missing version info` peut apparaître à ce stade : il concerne le pipeline, pas les données, et disparaît après `dvc repro` (étape 4).

### Étape 4 : nettoyer, découper et entraîner

Le pipeline `dvc.yaml` décrit deux étapes. Lancez-les avec une seule commande :

```powershell
dvc repro
```

DVC exécute `prepare`, puis `train`, dans l'ordre déduit des dépendances.

- `prepare` lance `python src/prepare.py data/demo_reviews.csv`. Il supprime les avis vides et les doublons, puis découpe en jeux d'entraînement et de test de façon stratifiée. Sortie attendue : `train : 217 avis, test : 73 avis -> data/prepared`.
- `train` lance `python src/train.py`. Il entraîne un pipeline TF-IDF suivi d'une régression logistique, puis journalise le run. Sortie attendue : `F1 macro (test) : 0.8368 | run MLflow : <identifiant>`.

**Explication du journal MLflow.** Le code de `src/train.py` (l. 81 à 86) enregistre les réglages (`log_param`), la métrique (`log_metric`), le fichier `metrics.json` (`log_artifact`) et le modèle (`log_model`). Chaque exécution crée un run dans l'expérience `sentiment-app`.

Vérifiez le graphe et la métrique :

```powershell
dvc dag
dvc metrics show
```

Relancez sans rien changer :

```powershell
dvc repro
```

Sortie attendue : `Data and pipelines are up to date.`

### Étape 5 : comparer trois essais

Faites varier `ngram_max`. Chaque valeur donne un run distinct :

```powershell
dvc exp run --set-param train.ngram_max=1
dvc exp run --set-param train.ngram_max=3
```

Relancez aussi la configuration de référence, `ngram_max` égal à 2, avec `dvc repro` ou `python src/train.py`.

Résultats mesurés sur le jeu de démonstration :

| n-gramme | F1 macro |
|---|---|
| 1 | 0,8445 |
| 2 | 0,8368 |
| 3 | 0,7693 |

**Attention.** `dvc exp run` applique le résultat à l'espace de travail. Pour revenir à la configuration de référence, restaurez `params.yaml` depuis Git :

```powershell
git checkout params.yaml
```

Affichez les expériences et les paramètres :

```powershell
dvc exp show --only-changed
dvc params diff
```

Pour comparer les runs dans MLflow :

```powershell
mlflow ui --backend-store-uri $env:MLFLOW_TRACKING_URI
```

Ouvrez l'adresse affichée (par défaut `http://127.0.0.1:5000`), cochez les trois runs et ouvrez la comparaison.

**Question de réflexion.** Le meilleur score est obtenu avec `n = 1` sur ce petit jeu de 290 avis. Expliquez pourquoi un vocabulaire plus long ne gagne pas toujours.

### Étape 6 : promouvoir le meilleur run

Le script `src/promote.py` (fonction `promouvoir`, l. 21) fait trois choses. Il cherche le run terminé au meilleur `f1_macro` (l. 32, `search_runs`). Il compare ce score au seuil `promote.min_f1` de `params.yaml`. Si le seuil est atteint, il enregistre le modèle sous le nom `sentiment` (l. 47, `register_model`) et pose l'alias `champion` (l. 50).

```powershell
python src/promote.py
echo "code de retour : $LASTEXITCODE"
```

Sortie attendue : `Promu : version 1 (F1 0.8368, run <identifiant>)`, avec le code de retour `0`.

Pendant l'enregistrement, MLflow 3 affiche un avertissement du type « has no artifacts at artifact path 'model' ». Il est attendu : le modèle est un modèle journalisé, et l'enregistrement réussit.

**Tester le refus.** Dans `params.yaml`, passez `min_f1` à `0.85`, puis relancez :

```powershell
python src/promote.py
echo "code de retour : $LASTEXITCODE"
```

Sortie attendue : `Refusé : F1 0.8368 < seuil 0.85 (run <identifiant>)`, avec le code de retour `1`. Restaurez ensuite `0.80`.

**Explication de l'alias.** Le code client charge `models:/sentiment@champion` (`src/predict.py`, constante `URI_REGISTRE`). Déplacer l'alias vers une autre version change le modèle servi, sans modifier le code client.

### Étape 7 : prédire

```powershell
python src/predict.py "Le film est excellent, je recommande." "Le service est décevant."
```

Sortie attendue :

```
positif	Le film est excellent, je recommande.
neutre	Le service est décevant.
```

La seconde prédiction est une limite à discuter. Le jeu d'entraînement compte 116 avis neutres sur 217, soit la classe la plus fréquente. Une phrase négative courte tombe donc souvent dans cette classe, même si la probabilité du négatif reste supérieure à celle du positif.

Pour prédire avec le modèle servi par le registre :

```powershell
python src/predict.py --registre "Le film est excellent, je recommande."
```

**Explication.** La fonction `charger` lit le fichier local `models/sentiment.joblib`. La fonction `charger_registre` charge `models:/sentiment@champion` via `mlflow.pyfunc.load_model`. Les deux chemins donnent le même résultat tant que le modèle n'a pas changé.

### Étape 8 : décrire et rejouer le pipeline

Le fichier `dvc.yaml` décrit chaque étape. Une étape déclare sa commande (`cmd`), ses dépendances (`deps`), ses paramètres (`params`), ses sorties (`outs`) et ses métriques (`metrics`).

- `prepare` dépend de `src/prepare.py` et de `data/demo_reviews.csv`, utilise `prepare.seed` et `prepare.test_size`, et produit `data/prepared/`.
- `train` dépend de `src/train.py` et de `data/prepared/`, utilise `train.seed`, `train.ngram_max` et `train.min_df`, et produit `models/sentiment.joblib` et `models/metrics.json`.

Modifiez `min_df` de `2` à `3` dans `params.yaml`, puis lancez :

```powershell
dvc repro
```

**Observation attendue.** Seule l'étape `train` est relancée, car `min_df` n'apparaît que dans `train`. Le F1 obtenu est `0.8312`. Relancez ensuite `dvc repro` : rien n'est recalculé. Restaurez `min_df: 2` avec `git checkout params.yaml` si vous voulez revenir à la référence.

Committez le pipeline, son état et les paramètres :

```powershell
git add dvc.yaml dvc.lock params.yaml
git commit -m "Pipeline DVC"
```

**Explication.** `dvc.lock` fige les hashs des dépendances et des sorties. Un collègue qui clone le dépôt doit committer ou récupérer `dvc.lock` pour reproduire exactement les mêmes résultats.

### Étape 9 : tester

```powershell
pytest -q
```

Sortie attendue : `30 passed`.

| Fichier | Ce qu'il vérifie |
|---|---|
| `tests/test_make_demo.py` | 290 avis, labels autorisés, avis uniques, reproductibilité |
| `tests/test_prepare.py` | nettoyage, retrait des doublons et des vides, découpage stratifié sans recouvrement |
| `tests/test_train.py` | F1 dans [0, 1], effet de `ngram_max` sur le vocabulaire, fichiers de sortie |
| `tests/test_mlflow_tracking.py` | run terminé, paramètres, métrique, modèle rechargeable, option `ngram_max` |
| `tests/test_promote.py` | promotion acceptée avec alias posé, refus sous le seuil sans alias |
| `tests/test_predict.py` | une étiquette par avis, orientation des probabilités |
| `tests/test_pipeline_files.py` | cohérence entre `dvc.yaml`, `params.yaml`, `MLproject` et `python_env.yaml` |

**Exercice.** Ajoutez un test qui vérifie qu'une valeur `ngram_max` inférieure à 1 est refusée. Constatez d'abord que `construire_pipeline(0, 2, 42)` ne lève aucune erreur, puis écrivez la validation.

### Étape 10 : lancer le projet avec MLflow Projects (bonus)

Le fichier `MLproject` déclare le point d'entrée `train`, avec le paramètre `ngram_max`. `python_env.yaml` décrit l'environnement.

```powershell
dvc repro
mlflow run . -e train -P ngram_max=3 --experiment-name sentiment-app --env-manager local
```

Sortie attendue : `F1 macro (test) : 0.7693 | run MLflow : <identifiant>`.

**Points d'attention.**

- `--experiment-name sentiment-app` est nécessaire. Sans lui, le run part dans l'expérience `Default`.
- `--env-manager local` utilise l'environnement courant. Sans lui, MLflow crée un environnement isolé à partir de `python_env.yaml`.
- Le nom du run est généré par MLflow. Le nom `tfidf-logreg-ngram{n}` n'est donné que par `python src/train.py`.

**Question bonus.** Quelle est la différence de rôle entre `dvc.yaml` et `MLproject` ? Pourquoi `MLproject` ne peut-il pas remplacer `dvc.yaml` pour reproduire le pipeline complet ?

---

## 3. Dépannage

| Message ou symptôme | Cause probable | Solution |
|---|---|---|
| `Python est introuvable` | le alias Python du Microsoft Store est actif | utiliser `py -3` ; sinon installer Python depuis python.org en cochant « Add python.exe to PATH » |
| `Set-ExecutionPolicy` ou « l'exécution de scripts est désactivée » | politique PowerShell trop stricte | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, une seule fois |
| `ERROR: failed to initiate DVC - '.dvc' exists` | DVC est déjà initialisé | ne pas utiliser `-f` ; passer à 2.3 |
| `.dvc/tmp/lock` apparaît dans `git status` | un fichier temporaire de DVC est suivi par Git | `git rm -r --cached .dvc/tmp`, puis `git commit` (étape 2.3) |
| `ERROR: bad DVC file name 'data\demo_reviews.csv.dvc' is git-ignored` | `.gitignore` ignore le fichier `.dvc` | étape 3.1 : remplacer `data/` par `data/*`, `!data/*.dvc`, `!data/.gitignore` |
| `Le terme « !data/... » n'est pas reconnu` | des lignes de `.gitignore` ont été tapées dans PowerShell | écrire ces lignes dans le fichier, avec `notepad .gitignore` |
| `fatal: pathspec 'data/demo_reviews.csv.dvc' did not match any files` | `dvc add` n'a pas créé le fichier | corriger l'erreur de `dvc add`, puis relancer `git add` |
| `fatal: pathspec 'data/.gitignore' did not match any files` | DVC n'a pas créé ce fichier | ajouter seulement les fichiers existants (étape 3.4) |
| `dvc add` refuse le CSV, car Git le suit | le CSV est déjà dans l'index Git | étape 3.2 : `git rm --cached data/demo_reviews.csv` |
| `nothing to commit, working tree clean` | le commit existe déjà | vérifier avec `git log --oneline -5` |
| `remote 'monstockage' already exists` | le remote est déjà configuré | `dvc remote list` ; utiliser `-f` seulement si l'adresse doit changer |
| `cannot import name '_DIR_MARK' from 'pathspec...'` | version de `pathspec` incompatible avec DVC | `pip install "pathspec<1"`, puis relancer `dvc repro` |
| `dvc repro` ne fait rien | aucune dépendance n'a changé | normal ; modifier `params.yaml` pour forcer un recalcul |
| `Refusé : F1 ... < seuil` | le modèle est sous `promote.min_f1` | améliorer le modèle, ou justifier le seuil |
| `dvc exp run` a changé `params.yaml` | comportement attendu de DVC | `git checkout params.yaml` |
| `mlflow run` crée un run dans `Default` | option `--experiment-name` absente | ajouter `--experiment-name sentiment-app` |
| Les runs n'apparaissent pas dans `mlflow ui` | `MLFLOW_TRACKING_URI` non défini dans cette session | `$env:MLFLOW_TRACKING_URI = "sqlite:///mlflow.db"` |

---

## 4. Livrable

Remettez un dépôt Git contenant :

1. le code modifié, avec un commit par étape (initialisation, données, pipeline, tests) ;
2. `dvc.yaml`, `dvc.lock`, `params.yaml` et `data/demo_reviews.csv.dvc` ;
3. un fichier `RAPPORT.md` (une à deux pages) qui contient :
   - le tableau des trois essais (n-gramme, F1 macro, identifiant du run) ;
   - les réponses aux questions de l'énoncé et du bonus ;
   - la sortie de `pytest -q` ;
   - une justification du seuil `min_f1`.

Barème proposé (sur 20, à valider) : suivi MLflow 3, promotion 3, données DVC 3, pipeline 4, tests 3, réponses 4.
