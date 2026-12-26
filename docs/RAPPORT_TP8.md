# Rapport du TP 8 : pipeline Kubeflow

Monôme : Hind Hilal · Date : 26/12/2026

Poste : Windows 11, Docker 29.3.1, image `tp8-kfp` (Python 3.12, KFP 2.18.3, pandas 3.1.2, scikit-learn 1.10.0). Le pipeline est exécuté en local, dans un conteneur, sans cluster.

## T1 : sortie du pipeline au seuil 0,80

```text
train : 217 avis, test : 73 avis
11:30:33.708 - INFO - Task 'preparer' finished with status SUCCESS
ngram_max = 1 : F1 macro = 0.8445
11:30:35.364 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 2 : F1 macro = 0.8368
11:30:37.379 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 3 : F1 macro = 0.7693
11:30:39.012 - INFO - Task 'entrainer' finished with status SUCCESS
Meilleur F1 : 0.8445
11:30:39.424 - INFO - Task 'choisir' finished with status SUCCESS
Modèle promu (F1 = 0.8445)
11:30:39.834 - INFO - Task 'promouvoir' finished with status SUCCESS
11:30:39.841 - INFO - Pipeline 'sentiment-app' finished with status SUCCESS
Durée : 9.2 s (seuil 0.8, cache inactif)
```

Les F1 sont ceux du TP5 (0,8445, 0,8368 et 0,7693). Le meilleur essai est `ngram_max = 1` ; il dépasse 0,80, il est donc promu. Une seconde exécution donne les mêmes F1 en 8,4 s. Le modèle promu est le fichier `champion` de `local_outputs/<exécution>/promouvoir/`.

## T2 : graphe

```mermaid
graph LR
  P[preparer] -->|train, test| E1[entrainer n = 1]
  P --> E2[entrainer n = 2]
  P --> E3[entrainer n = 3]
  E1 -->|F1, modele| C[choisir]
  E2 --> C
  E3 --> C
  C --> D{F1 >= seuil ?}
  D -->|oui| V[promouvoir]
```

Repères lus dans `pipeline.yaml` après compilation (4 lignes `image:`, 1 ligne `condition:`) :

| Repère | Ce qu'il décrit |
|---|---|
| `dependentTasks` | `for-loop-2` attend `preparer`, `choisir` attend `for-loop-2`, la condition attend `choisir` |
| `raw: '[1, 2, 3]'` | La liste parcourue par `ParallelFor` |
| `condition:` | Le F1 de `choisir` comparé au paramètre `seuil` |
| `image: python:3.12-slim` | L'image de chaque composant, utilisée seulement sur un cluster |

La compilation n'exécute aucune étape : elle traduit le code en `pipeline.yaml`.

## T3 : sortie au seuil 0,85

```text
train : 217 avis, test : 73 avis
11:31:00.398 - INFO - Task 'preparer' finished with status SUCCESS
ngram_max = 1 : F1 macro = 0.8445
11:31:02.387 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 2 : F1 macro = 0.8368
11:31:04.350 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 3 : F1 macro = 0.7693
11:31:07.161 - INFO - Task 'entrainer' finished with status SUCCESS
Meilleur F1 : 0.8445
11:31:07.701 - INFO - Task 'choisir' finished with status SUCCESS
11:31:07.721 - INFO - Pipeline 'sentiment-app' finished with status SUCCESS
Durée : 9.8 s (seuil 0.85, cache inactif)
```

Le meilleur F1 (0,8445) est sous 0,85 : `promouvoir` ne s'exécute pas. Pourtant, le pipeline finit en `SUCCESS`, et rien ne signale le refus. `SUCCESS` veut dire que les étapes prévues se sont bien déroulées, pas qu'un modèle est en service. En production, l'équipe croirait que le nouveau modèle est en ligne alors que l'ancien tourne toujours.

## T4 : durées avec le cache

| Lancement (`lancer.py 0.80 --cache`) | Durée | Étapes exécutées |
|---|---|---|
| Premier | 8,7 s | Toutes : `preparer`, trois `entrainer`, `choisir`, `promouvoir` |
| Deuxième, sans changement | 0,1 s | Aucune : toutes les sorties viennent du cache, les F1 ne s'affichent pas |
| Troisième, avec `ngram_max = 4` | 3,3 s | Le nouvel `entrainer` (F1 = 0,7564), puis `choisir` et `promouvoir` |

Une étape est refaite quand ses entrées ou son code changent. Au troisième lancement, `preparer` et les trois premiers essais n'ont pas changé. `choisir` reçoit une liste de quatre scores au lieu de trois, il est donc refait, et `promouvoir` après lui. Quatre mots au plus dans un n-gramme n'améliorent rien : le meilleur essai reste `ngram_max = 1`.

## T5 : l'étape de refus

```python
@dsl.component(base_image=IMAGE)
def signaler_refus(f1: float, seuil: float):
    """Annonce qu'aucun modèle n'est promu : sans elle, le pipeline finirait en silence."""
    print(f"Refus : F1 = {f1:.4f}, sous le seuil {seuil:.2f}")
```

Appel dans `pipeline_sentiment` :

```python
    with dsl.If(choix.outputs["Output"] >= seuil):
        promouvoir(candidat=choix.outputs["meilleur"], f1=choix.outputs["Output"])
    with dsl.Else():
        signaler_refus(f1=choix.outputs["Output"], seuil=seuil)
```

Sortie au seuil 0,85 :

```text
train : 217 avis, test : 73 avis
11:31:49.361 - INFO - Task 'preparer' finished with status SUCCESS
ngram_max = 2 : F1 macro = 0.8368
11:31:51.602 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 1 : F1 macro = 0.8445
11:31:54.367 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 3 : F1 macro = 0.7693
11:31:56.567 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 4 : F1 macro = 0.7564
11:31:58.571 - INFO - Task 'entrainer' finished with status SUCCESS
Meilleur F1 : 0.8445
11:31:59.242 - INFO - Task 'choisir' finished with status SUCCESS
Refus : F1 = 0.8445, sous le seuil 0.85
11:31:59.747 - INFO - Task 'signaler-refus' finished with status SUCCESS
11:31:59.758 - INFO - Pipeline 'sentiment-app' finished with status SUCCESS
Durée : 11.7 s (seuil 0.85, cache inactif)
```

Sortie au seuil 0,80 :

```text
train : 217 avis, test : 73 avis
11:32:05.376 - INFO - Task 'preparer' finished with status SUCCESS
ngram_max = 1 : F1 macro = 0.8445
11:32:08.012 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 2 : F1 macro = 0.8368
11:32:09.673 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 3 : F1 macro = 0.7693
11:32:11.676 - INFO - Task 'entrainer' finished with status SUCCESS
ngram_max = 4 : F1 macro = 0.7564
Meilleur F1 : 0.8445
11:32:13.913 - INFO - Task 'choisir' finished with status SUCCESS
11:32:13.929 - INFO - Skipping conditional task condition-5 (condition evaluated to False)
Modèle promu (F1 = 0.8445)
11:32:14.481 - INFO - Task 'promouvoir' finished with status SUCCESS
11:32:14.493 - INFO - Pipeline 'sentiment-app' finished with status SUCCESS
Durée : 11.6 s (seuil 0.8, cache inactif)
```

Le refus et la promotion ne s'affichent jamais ensemble : `dsl.Else` porte la condition inverse de `dsl.If`. Après recompilation, `pipeline.yaml` contient 5 lignes `image:` et 2 lignes `condition:`.

## Tests automatiques

`tests/test_tp8.py` compile le pipeline (5 `image:`, 2 `condition:`), puis l'exécute vraiment : refus à 0,85, promotion à 0,80, second lancement servi par le cache, et les quatre F1 attendus. La tâche `tp8` de la CI le lance à chaque push, avec les versions de `tp8/requirements.txt`.

## Réponses aux questions 1 à 5

> À compléter : le texte des questions 1, 2, 3 et 5 est dans `TP8_enonce.md`, introuvable dans les documents fournis. Seule la question 4 est connue, car la suite du TP la cite.

**Question 4 (pourquoi `pipeline.yaml` échouerait tel quel sur un cluster).** Pour deux raisons. Les données : `/app/data/demo_reviews.csv` n'existe que dans le conteneur local, où le dossier `tp8` est monté ; un pod du cluster ne le voit pas. Les bibliothèques : l'image `python:3.12-slim` ne contient ni pandas ni scikit-learn. L'exécution locale cache ces deux problèmes, car toutes les étapes tournent dans l'image `tp8-kfp`. Il faut donc une image qui contient les bibliothèques, et des données accessibles aux pods : dans l'image pour 290 avis, sur un stockage partagé pour un gros volume.

## Questions « Vérifiez-vous » du support (partie B, section 3.6)

**1. Pourquoi `choisir` ne peut-il pas démarrer avant les trois entraînements ?** Il compare tous les essais. Ses entrées sont les listes de scores et de modèles rassemblées par `dsl.Collected`, et elles ne sont complètes qu'à la fin de la boucle. Dans `pipeline.yaml`, `choisir` dépend de `for-loop-2`.

**2. Quel est le point commun entre le cache de Kubeflow et `dvc repro` ?** Les deux ne refont que les étapes dont le code ou les entrées ont changé, et réutilisent les autres sorties : ici, 0,1 s au lieu de 8,7 s. Une différence compte : DVC compare le contenu des fichiers, alors que notre pipeline reçoit le chemin du CSV sous forme de texte. Si le contenu change sans que le chemin change, le cache rend l'ancien résultat. Il faut alors changer le nom du fichier ou désactiver le cache.

**3. Un entraînement dure cinq heures et douze réglages sont comparés chaque semaine : que recommander ?** À la suite sur un seul poste, cela fait 60 heures par semaine. Les essais sont indépendants, donc un orchestrateur se justifie : avec douze machines, la comparaison prend environ cinq heures. Kubeflow Pipelines convient si quelqu'un peut administrer un cluster ; sinon, une plateforme gérée comme Azure ML. MLflow reste utile pour garder la trace des essais.

## Suite facultative sur Kubeflow (T6 à T10)

Non réalisée : elle demande un cluster Kubernetes, et le poste n'avait plus assez de mémoire ni de disque libres pour l'installer.
