# 📈 Tableau de bord — prédiction des ventes

Projet étudiant : tableau de bord de prévision des ventes avec visualisation
Plotly, alertes e-mail automatisées et contrôle qualité des données.

- **Python 3.11+** (testé avec 3.12), pandas, numpy, streamlit, plotly,
  sympy, smtplib/email, python-dotenv, kaleido, pytest.

---

## 🚀 Démarrage rapide (aucune configuration nécessaire)

| Plateforme | Action |
|---|---|
| **Windows** | Double-clic sur `lancer.bat` |
| **Mac** | Double-clic sur `lancer.command` (si macOS bloque : clic droit → Ouvrir) |
| **Linux** | `python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt && python -m src.donnees && streamlit run app.py` |

Le double-clic :
1. crée l'environnement virtuel `venv/` s'il n'existe pas ;
2. installe `requirements.txt` ;
3. génère `data/ventes.csv` s'il est absent (données réalistes, graine fixe 42,
   avec quelques anomalies **volontaires** pour tester les contrôles) ;
4. ouvre le dashboard dans le navigateur (http://localhost:8501).

L'application fonctionne **sans aucune configuration** : les e-mails restent en
**mode simulation** tant que le fichier `.env` n'est pas rempli.

## ✉️ Activer l'envoi réel des e-mails

1. Copier `.env.example` en `.env` et remplir ses identifiants SMTP
   (pour Gmail : activer la validation en deux étapes puis créer un
   « mot de passe d'application »).
2. Dans le dashboard, décocher « Mode simulation ».
3. Tant que le `.env` est absent ou incomplet, l'envoi est automatiquement
   simulé (l'e-mail est affiché à l'écran, rien ne part).

## 🧪 Lancer les tests

```bash
pytest tests/ -v
```

5 tests : zéro justifié, journée manquante, absence de fuite de données,
MAE, et prévision comparée à un calcul fait entièrement à la main.

---

## 📁 Structure du projet

```
projet_ventes/
├── data/ventes.csv          # données (générées si absentes)
├── src/
│   ├── donnees.py           # Partie 1 : génération, chargement, contrôle qualité
│   ├── previsions.py        # Partie 2 : prévisions (shift(1) = anti-fuite)
│   ├── evaluation.py        # Partie 3 : découpage chronologique, MAE, choix méthode
│   └── alertes.py           # Partie 5 : écarts %, seuil, e-mail SMTP/simulation
├── tests/test_previsions.py # Partie 6 : tests pytest
├── app.py                   # Partie 4 : dashboard Streamlit (+ innovations)
├── .env.example             # modèle de configuration e-mail
├── requirements.txt
├── lancer.bat / lancer.command
└── README.md
```

---

## ✅ Choix simples (points ambigus) — tous documentés

1. **Zéro vs NaN** : une ligne présente avec `quantite = 0` signifie
   « magasin ouvert, aucune vente » → CA = 0 (zéro *justifié*). Une date
   absente du CSV → journée *non renseignée* → **NaN** (jamais 0).
2. **Anomalies** : signalées dans le rapport qualité, **jamais corrigées en
   silence**. Une ligne invalide (date illisible, quantité négative ou non
   entière, prix ≤ 0, doublon) est **exclue du CA** mais listée.
3. **Doublon** (même date + même produit) : la première occurrence est gardée,
   la suivante est signalée et exclue (pour ne pas compter la vente 2 fois).
4. **NaN dans la fenêtre de la moyenne mobile** : la moyenne est calculée sur
   les jours *connus* de la fenêtre à condition qu'il y en ait **au moins 3**
   (`min_periods=3`). Moins de 3 → prévision NaN (on ne prévoit pas).
5. **Dernière valeur** : `shift(1)` puis `ffill` — si le jour J-1 est NaN, on
   remonte à la dernière valeur connue avant le jour prédit.
6. **Prévu = 0** : écart = 0 si réel = 0 ; écart = infini sinon → alerte
   systématique avec un message spécial (on ne divise jamais par zéro).
7. **Anti-doublon d'e-mail** : mémoire dans `st.session_state` (valide pendant
   la session du navigateur) + bouton « Réinitialiser ».
8. **kaleido 0.2.1 + plotly 5.24.1 figés** : les versions plus récentes de
   kaleido exigent l'installation de Chrome ; ce choix garde le projet « qui
   marche partout sans configuration ». Si l'image échoue, l'e-mail part sans
   graphique (géré par `try/except`).
9. **Données générées** : tendance +30 % sur 90 jours, plus de ventes le
   week-end, bruit normal (graine 42), 6 anomalies volontaires.

## 🗺️ Les 6 parties

| Partie | Où | Contenu |
|---|---|---|
| 1. Données | `src/donnees.py` | CSV `date, produit, quantite, prix_unitaire` ; 90 jours, 3 produits ; contrôle dates/doublons/jours absents/quantités/prix ; CA = quantite × prix_unitaire |
| 2. Prévisions | `src/previsions.py` | Dernière valeur + moyenne mobile 7 jours, `shift(1)` **avant** `rolling` (anti-fuite), règle NaN documentée |
| 3. Évaluation | `src/evaluation.py` | Découpage chronologique sans mélange : jours 63-76 = validation (choix de la méthode), 77-90 = test (MAE finale) ; jours manquants exclus de la MAE, nombre de jours évalués affiché |
| 4. Dashboard | `app.py` | Filtres produit/période/méthode, graphique Plotly réel + 2 prévisions, indicateurs (CA, MAE, alertes), export CSV du comparatif |
| 5. Alertes | `src/alertes.py` | Écart % = (réel − prévu)/prévu × 100, seuil réglable (30 %), SMTP via `.env`, simulation par défaut, anti-doublon |
| 6. Tests | `tests/test_previsions.py` | 5 tests pytest (voir plus haut) |

## 💡 Les 4 innovations

1. **Choix automatique de la méthode par produit** : décidé sur la
   **validation uniquement**, jamais sur le test (`comparer_methodes`).
2. **Bouton « Montre-moi le calcul »** : formule SymPy de l'écart %, valeurs
   réelles substituées, résultat exact (fraction) puis décimal ; montre aussi
   d'où vient la prévision (fenêtre détaillée jour par jour).
3. **E-mail intelligent** : graphique en image (kaleido), écart chiffré et
   explication basée **uniquement sur les chiffres** — aucune cause inventée.
4. **Score de qualité des données** : % de lignes sans problème + liste
   complète des anomalies détectées.

---

## 📖 Explication simple de chaque fichier

- **`src/donnees.py`** — S'occupe de tout ce qui touche aux données. `generer_donnees`
  fabrique 90 jours de ventes réalistes (avec anomalies volontaires), `charger_donnees`
  lit le CSV, `controler_donnees` vérifie chaque règle et **liste** les anomalies,
  `construire_ca_journalier` calcule le CA quotidien par produit (0 si zéro justifié,
  NaN si journée absente), `score_qualite` donne le score qualité.
- **`src/previsions.py`** — Les deux méthodes de prévision. Le point clé est
  `shift(1)` : il décale la série d'un jour AVANT tout calcul, donc la prévision du
  jour J n'utilise que les jours < J. Aucune triche possible.
- **`src/evaluation.py`** — Mesure la qualité des prévisions. `mae` calcule l'erreur
  absolue moyenne en excluant les jours manquants, `evaluer_sur_periode` évalue sur
  la validation ou le test, `comparer_methodes` choisit la meilleure méthode par
  produit sur la validation seulement.
- **`src/alertes.py`** — Calcule l'écart en % (avec gestion du prévu = 0), détecte
  les alertes au-delà du seuil, écrit le corps HTML de l'e-mail et l'envoie en SMTP
  (ou le simule si le `.env` n'est pas rempli).
- **`app.py`** — Le tableau de bord Streamlit : filtres à gauche, graphique Plotly,
  indicateurs, alertes avec envoi d'e-mail, export CSV, « Montre-moi le calcul »
  (SymPy) et score qualité.
- **`tests/test_previsions.py`** — Les 5 tests pytest qui prouvent que les règles
  sont respectées (zéro justifié, journée manquante, pas de fuite, MAE, calcul à la main).
- **`data/ventes.csv`** — Les données brutes (générées automatiquement si absentes).
- **`.env.example`** — Modèle à copier en `.env` pour l'envoi réel des e-mails.
- **`requirements.txt`** — La liste des bibliothèques à installer.
- **`lancer.bat` / `lancer.command`** — Un double-clic et tout est prêt
  (venv + dépendances + données + navigateur).
- **`conftest.py`** — Fichier vide qui permet à pytest de trouver le package `src/`.

## ❓ 10 questions probables du prof (avec réponses)

1. **« Pourquoi shift(1) ? »**
   Parce que pour prédire le jour J, on ne doit pas utiliser la vente du jour J
   (ce serait tricher : le jour J, on ne la connaît pas encore). `shift(1)` décale
   toute la série d'un jour : à la ligne du jour J se trouve la valeur du jour J-1.
   On teste même dans les tests que modifier la vente du jour J ne change pas sa
   propre prévision.
2. **« Différence entre validation et test ? »**
   La validation (jours 63-76) sert à **choisir** la meilleure méthode. Le test
   (jours 77-90) sert à **mesurer** la MAE finale. Si on choisissait sur le test,
   on « copierait sur l'examen » : l'estimation serait optimiste et fausse.
3. **« Pourquoi un zéro n'est pas toujours une vraie valeur ? »**
   Un zéro peut vouloir dire deux choses : « le magasin était ouvert mais personne
   n'a acheté » (vrai 0, ligne présente avec quantite = 0) ou « on n'a pas
   renseigné le fichier ce jour-là » (information manquante, NaN). Les confondre
   fausse les moyennes : ici, absence de ligne = NaN.
4. **« Que fait la MAE exactement ? »**
   Mean Absolute Error : la moyenne des écarts absolus entre réel et prévision,
   en € . Ici par ex. MAE ≈ 13 € pour le café : en moyenne, la prévision se
   trompe d'environ 13 € par jour. Elle exclut les jours manquants et affiche
   combien de jours ont servi au calcul.
5. **« Pourquoi exclure les jours manquants de la MAE ? »**
   Un NaN n'est pas une erreur de prévision, c'est une donnée absente. Le compter
   comme 0 (ou le sauter en silence) fausserait la mesure ; on l'exclut et on
   affiche le nombre de jours réellement évalués pour être transparent.
6. **« Que se passe-t-il si prévu = 0 ? »**
   On ne peut pas diviser par zéro. Convention : si réel = 0 aussi, écart = 0 % ;
   si réel > 0, écart « infini » → alerte systématique avec un message spécial.
7. **« Comment garantissez-vous qu'aucun e-mail n'est envoyé par accident ? »**
   Double sécurité : la case « Mode simulation » est cochée par défaut, ET si le
   `.env` est absent/incomplet, la fonction force elle-même la simulation. De plus,
   un dictionnaire en mémoire de session (`st.session_state`) empêche de renvoyer
   deux fois la même alerte au rechargement de la page.
8. **« Pourquoi une graine fixe (seed 42) pour les données ? »**
   Pour que la génération aléatoire donne **toujours les mêmes chiffres** : mes
   résultats et mes tests sont reproductibles, le prof obtient exactement les
   mêmes nombres que moi.
9. **« Pourquoi figer plotly 5.24.1 et kaleido 0.2.1 ? »**
   Les dernières versions de kaleido exigent l'installation du navigateur Chrome
   pour fabriquer les images. Avec ce couple de versions, tout fonctionne sans
   installation supplémentaire ; et si kaleido échoue, l'e-mail part quand même,
   sans image (`try/except`).
10. **« Pourquoi SymPy alors que Python sait déjà calculer ? »**
    Python donne directement le résultat numérique. SymPy permet d'afficher la
    **formule symbolique**, puis la formule **avec les valeurs substituées**, puis
    le résultat **exact en fraction** (ex. 125/3) avant l'arrondi décimal
    (41,67 %). C'est pédagogique : on voit tout le calcul, étape par étape.

## 🎬 Scénario de démo de 5 minutes

1. **(0:00) Lancement** : double-clic sur `lancer.bat`/`lancer.command` → le
   navigateur s'ouvre. Montrer que tout marche « direct », sans configuration.
2. **(0:30) Données et qualité** : descendre à « Qualité des données » → score
   98,5 %, ouvrir la liste des 7 anomalies (date illisible, doublon, quantité
   négative, prix nul, journées absentes). Message : « chaque anomalie est
   signalée, rien n'est corrigé en silence ».
3. **(1:30) Graphique** : produit « Café », période complète → courbes réelles
   (trait plein) et prévisions (pointillés). Montrer les lignes orange/rouge
   (validation / test) et les pics du week-end.
4. **(2:30) Évaluation** : montrer le comparatif par produit : la méthode
   retenue (moyenne mobile pour café/chocolat, dernière valeur pour le thé) a
   été **choisie sur la validation uniquement**, la MAE finale vient du test.
   Cliquer sur « Exporter le comparatif en CSV ».
5. **(3:30) Montre-moi le calcul** : choisir une date → la formule SymPy, les
   valeurs substituées, la fraction exacte puis le pourcentage, et le verdict
   « au-delà / en-deçà du seuil ».
6. **(4:15) Alertes** : seuil 30 % → tableau des alertes, prévisualisation de
   l'e-mail, clic sur « Envoyer » (mode simulation : aperçu, rien n'est envoyé).
   Recharger la page et recliquer : « aucune nouvelle alerte » → anti-doublon.
   Mentionner : « en production, on remplit le .env et on décoche la case ».
7. **(4:45) Tests** : `pytest tests/ -v` → 5 tests passent (zéro justifié,
   journée manquante, anti-fuite, MAE, calcul à la main).
