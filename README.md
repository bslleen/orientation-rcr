# Système Intelligent d'Orientation Universitaire

TP Représentation des Connaissances et Raisonnement (RCR), 4e année Ingéniorat IA,
Université 8 Mai 1945 Guelma, 2026/2027.

> Les règles et les seuils sont des **hypothèses de modélisation**. Ce ne sont pas des conditions officielles d'admission.

## 1. Objectif
Aider un étudiant à identifier les spécialités adaptées à son profil (Intelligence Artificielle, Génie Logiciel, Cybersécurité)
avec trois raisonnements indépendants : logique classique, logique des défauts, logique floue. Chaque conclusion est expliquée.

## 2. Installation et exécution (Windows, CMD)
Prérequis : Python 3.10 ou plus récent (https://www.python.org, cocher « Add Python to PATH »).

```bat
cd chemin\vers\university_orientation
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python app.py
```
Ouvrir ensuite http://127.0.0.1:5000. Arrêt : Ctrl+C. Raccourci : double-cliquer sur `run.bat`.
La connexion Internet ne sert qu'à installer Flask : Bootstrap, les icônes et Chart.js sont inclus dans `static/vendor`.

Tests et export des résultats :
```bat
python -m pip install -r requirements-dev.txt
python -m pytest -q
python export_results.py
```

## 3. Technologies et architecture
Python, Flask, HTML5/CSS3/JavaScript, Bootstrap 5, Chart.js, fichiers JSON (aucun SGBD).

| Élément | Rôle |
|---|---|
| `app.py` | Routes Flask, tableau de bord, CRUD, jeton anti-CSRF |
| `logic/classical_logic.py` | Faits, règles, chaînage avant, conditions manquantes |
| `logic/default_reasoning.py` | Défauts, exceptions, révision |
| `logic/fuzzy_logic.py` | Inférence de Mamdani et centroïde |
| `logic/explanation.py` | Explications en français à partir des résultats |
| `logic/engine.py` | Lance les trois moteurs |
| `logic/storage.py` | Validation et persistance JSON |
| `logic/common.py` | Comparaisons et formatage |
| `plain.py` | Phrases simples pour lire les résultats (affichage uniquement) |
| `wording.py` | Singulier et pluriel à l'affichage |
| `data/rules.json` | **Base de connaissances** (séparée des moteurs) |
| `data/students.json` | 15 profils |
| `data/analyses.json` | Historique des analyses |
| `templates/`, `static/` | Interface |
| `tests/`, `resultats/`, `rapport/` | Tests, résultats, rapport |

## 4. Représentation des connaissances
Chaque note est un fait en logique des prédicats : `maths(STU-001, 18)`. Toutes les valeurs sont sur 20, décimales acceptées
(virgule ou point, deux décimales au maximum). Une compétence ou un intérêt peut être « non évalué » (`null` en JSON).

## 5. Logique classique
| Règle | Conditions | Conclusion |
|---|---|---|
| R0 | moyenne ≥ 10 | admissible |
| R1 | maths ≥ 14 ∧ algo ≥ 13 | base IA |
| R2 | admissible ∧ base IA ∧ stats ≥ 12 ∧ moyenne ≥ 12 | IA accessible |
| R3 | IA accessible ∧ prog ≥ 12 ∧ intérêt IA ≥ 13 | IA recommandée |
| R4 | prog ≥ 13 ∧ algo ≥ 12 | base développement |
| R5 | admissible ∧ base dév. ∧ conception ≥ 12 ∧ moyenne ≥ 11 | GL accessible |
| R6 | GL accessible ∧ intérêt GL ≥ 13 | GL recommandé |
| R7 | réseaux ≥ 13 ∧ systèmes ≥ 12 | base systèmes |
| R8 | admissible ∧ base systèmes ∧ prog ≥ 11 ∧ moyenne ≥ 11 | Cyber accessible |
| R9 | Cyber accessible ∧ intérêt Cyber ≥ 13 | Cyber recommandée |
| R10 à R12 | deux spécialités accessibles | profil polyvalent |

**Justification des seuils** : 10 est la validation d'une année ; 12 à 14 correspond à un bon niveau sur les matières centrales ;
l'IA est plus sélective (moyenne 12) ; la recommandation exige en plus l'intérêt (≥ 13). *Accessible* et *recommandée* sont deux
littéraux distincts.

**Chaînage avant** : la mémoire de travail est vide au départ. À chaque cycle, toutes les règles dont les prémisses sont vraies
(faits numériques ou conclusions des cycles précédents) sont déclenchées, une seule fois, jusqu'au point fixe. La trace donne
le cycle, les prémisses et l'origine de chaque littéral. Les conditions manquantes sont retrouvées en remontant les règles.
Hypothèse du monde clos : ce qui n'est pas prouvé n'est pas conclu.

## 6. Raisonnement par défaut
Forme de Reiter : `prérequis : ¬anormal_d(x) / candidat(x, S)`.

| Défaut | Prérequis | Candidat |
|---|---|---|
| D1 | maths ≥ 14 ∧ algo ≥ 13 | IA |
| D2 | prog ≥ 13 ∧ conception ≥ 12 | GL |
| D3 | réseaux ≥ 13 ∧ systèmes ≥ 12 | Cyber |
| D4 / D5 / D6 | intérêt ≥ 15 | IA / GL / Cyber |

| Exception | Condition | Défauts bloqués |
|---|---|---|
| E1 | prog < 8 | D1, D4 |
| E2 | intérêt IA < 8 | D1 |
| E3 | algo < 9 | D2, D5 |
| E4 | intérêt GL < 8 | D2 |
| E5 | réseaux < 9 **et** systèmes < 9 | D6 |
| E6 | intérêt Cyber < 8 | D3 |
| E7 | moyenne < 10 | D1 à D6 |
| E8 | maths < 8 | D4 |

Étapes : faits initiaux → conclusions **provisoires** → recherche d'exceptions → rétractation → extension finale.
Une exception prouvée rend la justification incohérente : la conclusion est retirée. Une information inconnue ne prouve rien,
le défaut reste applicable. Les exceptions sont prioritaires et aucun défaut n'en contredit un autre : l'extension est unique.
Une spécialité reste candidate si au moins un de ses défauts survit.

**Exemple de révision (STU-007)** : maths 18,5 et algo 14,5 activent D1, intérêt IA 16 active D4 ; la programmation à 6 prouve E1 ;
les deux conclusions provisoires sont rejetées.

**Démonstration non monotone (STU-014)** : réseaux et systèmes non évalués, intérêt Cyber 17 → D6 retient la Cybersécurité.
Dans la page de résultats, onglet « Par défaut », saisir Réseaux = 6 : E5 reste non prouvée (il faut les deux). Modifier ensuite
le profil avec réseaux = 6 et systèmes = 7, puis relancer : la conclusion est retirée.

## 7. Logique floue (Mamdani)
Fonctions : `trimf(x;a,b,c) = max(0, min((x−a)/(b−a), (c−x)/(c−b)))` et
`trapmf(x;a,b,c,d) = max(0, min((x−a)/(b−a), 1, (d−x)/(d−c)))` (épaules égales à 1 aux bornes 0 et 20).

| Entrées | Points | Sortie | Points |
|---|---|---|---|
| Faible | trapèze 0,0,6,10 | Très faible | trapèze 0,0,2,5 |
| Moyen | triangle 7,11,15 | Faible | triangle 3,6,9 |
| Élevé | trapèze 12,16,20,20 | Moyenne | triangle 7,10,13 |
| | | Élevée | triangle 11,14,17 |
| | | Très élevée | trapèze 15,18,20,20 |

L’ensemble Faible conserve une appartenance totale jusqu’à 6 puis décroît jusqu’à 10 pour représenter des bases insuffisantes avec une transition progressive.
L’ensemble Moyen culmine à 11 et s’étend de 7 à 15 pour représenter un niveau intermédiaire et son recouvrement avec les niveaux voisins.
L’ensemble Élevé progresse de 12 à 16 puis reste à 1 jusqu’à 20 pour représenter une compétence solide sans distinguer artificiellement les meilleures notes.

Entrées : IA (maths, algo, stats, programmation, intérêt), GL (programmation, conception, algo, intérêt),
Cyber (réseaux, systèmes, programmation, algo, intérêt). 30 règles F1 à F30 (10 par spécialité), consultables dans « Base de règles ».

F9, F19 et F30 exigent désormais aussi `ET (A faible OU A moyen OU B faible OU B moyen)`.
Pour l’IA, A = maths et B = algo. Pour le GL, A = programmation et B = conception. Pour la Cyber, A = réseaux et B = systèmes.
F9 combine statistiques élevées et intérêt IA élevé, F19 et F30 combinent algorithmique élevée et intérêt correspondant élevé, avec cette condition supplémentaire pour conclure Élevée.
Sans cette condition, une meilleure note pouvait activer davantage la sortie Élevée et abaisser le centroïde d’un profil déjà Très élevé.
Avec 20 partout, les trois spécialités donnent environ 18,15. Abaisser seulement les statistiques à 10 n’augmente plus le score IA.
De petites baisses de score peuvent toutefois subsister avec les combinaisons min/max et la défuzzification par centroïde.

1. **Fuzzification** : degré de chaque valeur dans Faible, Moyen, Élevé.
2. **Évaluation** : ET = min, OU = max.
3. **Implication et agrégation** : chaque sortie est tronquée à la force de la règle, puis on prend le max.
4. **Centroïde** : `z* = Σ x·μ(x) / Σ μ(x)`, échantillonnage de 0 à 20 au pas 0,01.

La plage mesurée est d’environ 3,75 à 18,15, avec 0 partout puis 20 partout, sans atteindre exactement 0 ou 20.
Si une entrée d'une spécialité est inconnue, son score n'est pas calculé. La moyenne académique n'est pas une entrée floue :
le score mesure l'adéquation des compétences et de l'intérêt, pas le droit d'accès.

### Calcul complet de STU-007 en IA

Les entrées sont maths = 18,5, algo = 14,5, statistiques = 16, programmation = 6 et intérêt IA = 16.

| Entrée | Faible | Moyen | Élevé |
|---|---:|---:|---:|
| Maths 18,5 | 0 | 0 | 1 |
| Algo 14,5 | 0 | (15 − 14,5)/4 = 0,125 | (14,5 − 12)/4 = 0,625 |
| Statistiques 16 | 0 | 0 | 1 |
| Programmation 6 | 1 | 0 | 0 |
| Intérêt IA 16 | 0 | 0 | 1 |

F1 = min(1, 0,625, 1) = 0,625 vers Très élevée.
F2 = min(max(min(1, 0,125), min(0, 0,625)), 1) = 0,125 vers Élevée.
F9 = min(1, 1, max(0, 0, 0, 0,125)) = 0,125 vers Élevée.
F10 = 1 vers Faible. Toutes les autres règles IA ont une force nulle.
Après agrégation, Faible = 1, Élevée = max(0,125, 0,125) = 0,125 et Très élevée = 0,625.

On note μ(x) la courbe agrégée. Elle est nulle hors des intervalles suivants.

| Intervalle | μ(x) | Aire ∫μ(x)dx | Moment ∫xμ(x)dx |
|---|---|---:|---:|
| 3 à 6 | (x − 3)/3 | 1,500000 | 7,500000 |
| 6 à 9 | (9 − x)/3 | 1,500000 | 10,500000 |
| 11 à 11,375 | (x − 11)/3 | 0,023438 | 0,263672 |
| 11,375 à 15,375 | 0,125 | 0,500000 | 6,687500 |
| 15,375 à 16,875 | (x − 15)/3 | 0,562500 | 9,164062 |
| 16,875 à 20 | 0,625 | 1,953125 | 36,010742 |
| Total | | 6,0390625 | 70,1259766 |

La sortie Élevée atteint 0,125 à 11 + 3 × 0,125 = 11,375. La sortie Très élevée la dépasse à 15 + 3 × 0,125 = 15,375 et atteint 0,625 à 15 + 3 × 0,625 = 16,875.
Le centroïde continu vaut 70,1259766 / 6,0390625 ≈ 11,6121, soit environ **11,61 à la main**.
Le programme échantillonne au pas de **0,01** et donne **11,62/20**. L’écart vient de cette discrétisation.

## 8. Base de données JSON
Écriture atomique (fichier temporaire puis remplacement), verrou, identifiants `STU-001` jamais réutilisés (`next_id`),
message d'erreur si un fichier est illisible. Chaque analyse enregistrée contient une copie du profil : modifier un étudiant
ne falsifie pas l'historique, et les analyses obsolètes sont signalées. La page Comparaison utilise la dernière analyse à jour.

## 9. Cas de test
La suite compte **42 tests réussis**, dont les profils à 20 partout, la baisse des statistiques, les exceptions E3, E6 et E8 et les conditions de proximité.

| Cas | Profil |
|---|---|
| IA seule / GL seul / Cyber seule | STU-002 / STU-003 / STU-004 |
| Plusieurs spécialités | STU-001, 009, 010, 011 |
| Aucune spécialité accessible | STU-005, 006, 008, 012, 014, 015 |
| Accessible mais non recommandée | STU-007, STU-013 |
| Révision par exception | STU-006, 007, 008, 009, 013 |
| Information inconnue | STU-014 |
| Classements flous différents | STU-002, 003, 004 |

Les scores mis à jour après correction des règles secondaires sont les suivants.

| Profil | IA /20 | GL /20 | Cyber /20 |
|---|---:|---:|---:|
| STU-001 | 18,15 | 18,15 | 18,01 |
| STU-002 | 18,01 | 9,22 | 5,00 |
| STU-003 | 8,58 | 18,15 | 7,42 |
| STU-007 | 11,62 | 4,43 | 5,05 |
| STU-009 | 6,00 | 15,43 | 8,58 |
| STU-011 | 18,11 | 15,43 | 8,58 |

Pour un accès refusé avec un score flou d’au moins 10, « profil proche des conditions » exige que chaque condition manquante soit connue et à un point au plus du seuil.

## 10. Préparer la soutenance
- *Accessible ≠ recommandée ?* R2 prouve l'accès, R3 ajoute programmation et intérêt.
- *Pourquoi ce n'est pas un simple IF ?* La conclusion provisoire est un objet rétractable, avec justification et exceptions
  déclarées dans la base ; ajouter un fait peut la retirer (non-monotonie).
- *Pourquoi ce n'est pas une moyenne pondérée ?* Degrés d'appartenance, règles min/max, agrégation de surfaces et centroïde.
- *Ajouter une règle ?* Modifier `data/rules.json` : les moteurs ne contiennent aucun seuil.
