# Rapport de TP6 : conteneuriser l'API et la déployer avec Docker Compose

Monôme : Hind Hilal   Date : ....................

Remplissez ce fichier au fil du TP (contrôles T3 à T12). Les valeurs servent à répondre aux questions de la fin.

## 1. Mesures

| Mesure | Valeur | Contrôle |
|---|---|---|
| Contexte envoyé à Docker, build v1 sans .dockerignore | 449,53 Mo | T3 |
| Contexte envoyé à Docker, build v1 avec .dockerignore | 150,58 ko | T3 |
| Fichier .env visible dans l'image v1 construite sans .dockerignore (oui/non) | oui | T3 |
| Taille de l'image v1 | 760 Mo | T4 |
| Temps de build v1 à froid (s) | 158,9 | T4 |
| Temps de build v1 après modification de api/main.py (s) | 153,7 | T4 |
| Taille de l'image v2 | 590 Mo | T5 |
| Temps de build v2 à froid (s) | 137,1 | T5 |
| Temps de build v2 après modification de api/main.py (s) | 42,3 puis 3,5 / 3,0 / 2,7 | T5 |
| Temps de build v2 après modification de requirements-api.txt (s) | 98,5 | T5 |
| Taille de l'image v3 (multi-étapes) | 607 Mo | T7 |

## 2. Test de réception

Collez ici la sortie complète de `python scripts/smoke_test.py` (contrôle T12).

```
== Test de réception TP6 ==
1) Démarrage : docker compose up -d --wait --wait-timeout 180 --build
  [OK    ] docker compose up --wait (services healthy)
2) API
  [OK    ] GET /health répond 200 (code 200)
  [OK    ] l'API annonce son modèle ({"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"})
  [OK    ] POST /predict avis positif (pas NEGATIVE) ({"text":"Livraison rapide, produit conforme, très satisfait","label":"POSITIVE",)
  [OK    ] POST /predict avis négatif (pas POSITIVE) ({"text":"Produit cassé et service injoignable, à fuir","label":"NEGATIVE","score)
  [OK    ] POST /predict texte vide refusé (422) (code 422)
3) Interface
  [OK    ] Streamlit répond (/_stcore/health) (code 200)
4) Hygiène de l'image
  [OK    ] l'API ne tourne pas en root (uid 10001)
  [OK    ] aucun .env dans l'image
Pile laissée démarrée (--keep). Arrêt : docker compose down
Résultat : 9/9 vérifications réussies

pytest -q tests\test_api.py tests\test_tp6_conformite.py
32 passed, 13 warnings
```

## 3. Réponses aux questions

**1.** Docker compare chaque instruction et les fichiers qu'elle copie à ceux du build précédent. Dès qu'une couche change, elle est refaite ainsi que *toutes* les suivantes. En v1, `COPY . .` précède `RUN pip install` : un commentaire dans `api/main.py` change la couche copiée, donc pip réinstalle tout (153,7 s, contre 3,4 à 13,6 s sans changement). En v2, `COPY requirements-api.txt` et `pip install` passent avant `COPY api` : seule la dernière copie est refaite (3,0 s (médiane)). Si on modifie `requirements-api.txt` en v2, la couche copiée avant pip change et l'installation est refaite (98,5 s), même pour un simple commentaire : Docker compare le contenu du fichier, pas son sens.

**2.** (a) Sur le poste, le navigateur et l'API partagent la même interface `127.0.0.1`. Dans le conteneur, `127.0.0.1` ne désigne que le conteneur ; le trafic du port publié arrive par son interface réseau. La panne 2 du T6 le montre : conteneur démarré, réponse correcte depuis l'intérieur, échec depuis l'hôte. `0.0.0.0` écoute sur toutes les interfaces. (b) Pour la même raison, `localhost` dans le service `ui` désignerait le conteneur de l'interface, où aucune API n'écoute. Compose fournit un DNS interne où le nom du service, `api`, donne l'adresse du bon conteneur. Le port est 8000, celui du conteneur, et non 8010, qui n'existe que sur l'hôte.

**3.** Non : la v3 pèse 607 Mo et la v2 590 Mo, soit 17 Mo de plus. L'essentiel de l'image, ce sont les bibliothèques Python (numpy, scipy, scikit-learn) : la couche `pip install` fait 318 Mo en v2, et l'image de base environ 180 Mo. Ces mêmes paquets sont recopiés dans la v3 avec le venv, qui ajoute sa propre copie de pip. Ici, l'étape `builder` ne contient rien de lourd à jeter, car toutes les dépendances sont des *wheels* déjà compilées. Le gain devient important quand la construction exige des outils absents de l'exécution : compilateur C ou Rust, en-têtes, SDK, dépendances Node pour produire un site statique, etc.

**4.** **Avantages** : on change de modèle sans reconstruire ni republier l'image ; l'image est plus légère et ne diffuse pas le modèle. **Inconvénients** : l'image seule ne suffit pas, il faut fournir le bon fichier au bon endroit (panne 1 du T6) ; la version du modèle n'est pas liée à celle du code, donc un modèle incompatible avec la version de scikit-learn peut être monté par erreur. Nous l'embarquerions dans l'image pour un déploiement où l'on veut un artefact unique et immuable, par exemple plusieurs répliques sur un orchestrateur : même étiquette, même code, même modèle, et retour arrière en changeant d'étiquette.

**5.** **Risques observés** : `.env` se trouvait dans `/app`, lisible par quiconque obtient l'image ; `.git` et `.venv` aussi, soit l'historique complet du projet et 449,53 Mo envoyés à chaque build. **Clé secrète** : nous la fournirions à l'exécution, par `env_file` avec un `.env` ignoré par Git et par Docker en local, et par les secrets de Compose ou de l'orchestrateur en production. Jamais par `ENV` ou `ARG`, dont la valeur reste lisible avec `docker history`.

## 4. Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
|---|---|---|
| Port 8000 de l'hôte déjà occupé | Une autre API tourne sur le poste | `API_PORT=8010` dans `.env` ; le port du conteneur reste 8000 |
| Contexte affiché de 2,02 ko après l'ajout de `.dockerignore` | BuildKit n'envoie que les fichiers modifiés depuis le build précédent | Mesure refaite sur une copie neuve : 150,58 ko |

## 5. Extension (facultative)

Non réalisée.

## 6. Répartition du travail

Travail rendu en monôme : pas de répartition entre membres.
