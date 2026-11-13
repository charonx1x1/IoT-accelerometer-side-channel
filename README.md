# Localisation de frappes par vibrations avec un accéléromètre

Projet en binôme du module **Sécurité IoT et IA** (Master 2 Cybersécurité, Université de Caen / ENSICAEN).

Auteurs : Marwane Zerrik et Mayas Ould Kaci

Un objet connecté posé sur une table peut-il deviner, à partir des seules vibrations, sur quelle zone d'un pavé on frappe ? Si oui, il peut faire fuiter un code tapé sur ce pavé : c'est une attaque par canal auxiliaire. On a testé l'idée avec un Arduino Nano 33 BLE Rev2, dont l'accéléromètre enregistre les vibrations de la table, et un modèle d'apprentissage automatique qui prédit la zone frappée.

## En bref

- Avec la carte placée au centre, au-dessus du pavé, les zones sont indiscernables (33 % pour 4 zones, résultat non significatif). Le montage est symétrique, et l'échantillonnage à 100 Hz perd l'essentiel du choc.
- Avec la carte décalée sur le côté et une acquisition à 800 Hz, une régression logistique retrouve la bonne zone pour **66,7 %** (mercredi) et **68,8 %** (vendredi) des frappes de test, pour 25 % au hasard.
- Du point de vue de l'attaquant (test de vendredi), la bonne zone est toujours parmi les deux plus probables, et un code de 4 frappes est retrouvé en 3 essais ou moins dans 45 % des cas.
- En revanche, le modèle doit être calibré sur l'installation du moment : une fois la carte recollée, le modèle de la veille tombe au niveau du hasard (20,8 %).

## Matériel

- Arduino Nano 33 BLE Rev2, accéléromètre BMI270 (bibliothèque `Arduino_BMI270_BMM150`), plage ±4 g.
- `arduino/acquisition_800hz` : le sketch principal. Il règle l'accéléromètre à 800 Hz (registre `ACC_CONF = 0xAB`, filtre « normal ») et le bus I2C à 400 kHz, garde la session en RAM (25 s au maximum) puis l'envoie au PC en CSV `t_s,x_g,y_g,z_g`. La fréquence réellement mesurée est d'environ 805 Hz.
- `arduino/acquisition_100hz` : le premier sketch, qui envoie les mesures en continu au réglage par défaut de la bibliothèque (environ 100 Hz).

## Montage

Le pavé est une feuille d'environ 21 × 28 cm découpée en 4 zones. Montage décentré, vu de dessus :

```
        +-------------+-------------+
 carte  |   zone 1    |   zone 2    |
        +-------------+-------------+
        |   zone 3    |   zone 4    |
        +-------------+-------------+
```

- **Montage centré** (premières expériences) : la carte est au-dessus de la feuille, sur son axe vertical. Les zones 1 et 2, comme les zones 3 et 4, sont alors à la même distance du capteur.
- **Montage décentré** (expériences principales) : la carte est à gauche de la zone 1, à environ 4 cm du bord de la feuille, port USB vers le haut. Distance entre la carte et le centre des zones : environ 9, 20, 17 et 24 cm pour les zones 1 à 4.

Avec le montage décentré, on frappe avec le dos d'un stylo ; les sessions du montage centré à 100 Hz ont été faites au doigt. Le participant A fait les sessions impaires, le participant B les paires.

Entre le montage centré et le montage décentré, trois choses ont changé en même temps : la position de la carte, l'objet utilisé pour frapper et la fixation.

## Protocole

Une session dure 25 s et contient 12 frappes, 3 par zone, dans un ordre tiré au hasard. Le script `src/enregistrer_session.py` annonce chaque zone à l'écran (première frappe à 1,5 s, puis une toutes les 2 s), récupère les mesures et écrit deux fichiers :

- `hf800_coin_session_N.csv` : les mesures ;
- `hf800_coin_session_N.json` : l'ordre des zones, le participant et la fréquence mesurée. **Ce sont les étiquettes : ce fichier ne doit jamais être séparé de son CSV.**

Juste après, `src/verifier_session.py` contrôle que les 12 frappes sont détectées et que chaque pic tombe au moment où sa zone a été annoncée. Une session ratée est refaite (la session 2 ratée de mercredi est gardée dans `data/rejets/`).

Pour détecter les frappes, on calcule l'amplitude globale `sqrt(Σ (a - moyenne)²)` sur les 3 axes, puis on applique `find_peaks` avec un seuil égal à 3 fois le maximum mesuré au repos (`data/hf800_coin_repos.csv`, soit 0,0328 g) et au moins 1,2 s entre deux pics.

Le montage décentré a été installé deux fois :

- **mercredi 11 novembre** : sessions 1 à 10 (les sessions 1 et 2 servent de pilote) ;
- **vendredi 13 novembre** : sessions 11 à 30. Entre les deux jours, la carte a été décollée puis recollée à peu près au même endroit, et elle n'a plus bougé ensuite. Les sessions 11 à 20 ont été enregistrées de 9 h 37 à 10 h 15, les sessions 21 à 30 de 10 h 52 à 11 h 15.

On ne mélange jamais les deux installations pour entraîner un modèle.

## Méthode

Chaque frappe est décrite par 18 caractéristiques, calculées entre 0 et 0,15 s après le pic, après retrait de la ligne de base (de -0,10 à -0,03 s avant le pic) :

- amplitude crête-à-crête et RMS sur chaque axe ;
- part de l'énergie dans 4 bandes de fréquence (0-50, 50-150, 150-250 et 250-410 Hz) sur chaque axe.

Le modèle est une régression logistique, précédée d'un `StandardScaler` dans le même pipeline. Toutes les validations croisées se font par session (`GroupKFold`) : les frappes d'une même session ne sont jamais à la fois dans l'entraînement et dans la validation. Les sessions de test ne sont lues qu'une seule fois, quand tous les choix sont faits.

## Organisation du dépôt

```
arduino/
  acquisition_100hz/       sketch des premières expériences (100 Hz, envoi en continu)
  acquisition_800hz/       sketch principal (800 Hz, enregistrement en RAM)
src/
  capture.py               enregistrement avec le sketch à 100 Hz
  enregistrer_session.py   enregistrement d'une session à 800 Hz (.csv + .json)
  verifier_session.py      contrôle d'une session juste après l'enregistrement
notebooks/                 analyses, dans l'ordre chronologique
data/                      enregistrements bruts
results/                   caractéristiques exportées par le notebook 01
docs/                      rapport
```

Contenu de `data/` :

| Fichiers | Contenu |
|---|---|
| `repos.csv`, `frappes_test.csv`, `zone_4_session_1.csv` | Premiers essais à 100 Hz |
| `pilote_4_zones_session_1.csv` à `_10.csv` | Montage centré, 100 Hz, frappe au doigt (l'ordre des zones est dans le notebook 01) |
| `hf800_repos.csv`, `hf800_session_1.csv`, `hf800_session_2.csv` | Montage centré, 800 Hz |
| `hf800_coin_repos.csv` | Repos du montage décentré, sert à fixer le seuil de détection |
| `hf800_coin_session_1.csv` à `_30.csv` | Montage décentré, 800 Hz : 1 à 10 mercredi, 11 à 30 vendredi |
| `dataset_120_frappes.csv` | Caractéristiques des 10 sessions à 100 Hz (notebook 01) |
| `rejets/` | Session 2 ratée de mercredi, refaite ensuite |

## Installation

Testé avec Python 3.14.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
jupyter lab
```

Les notebooks sont prévus pour être lancés depuis le dossier `notebooks/` (les chemins vers les données sont relatifs : `../data`).

Pour enregistrer une nouvelle session, téléverser `arduino/acquisition_800hz/acquisition_800hz.ino` avec l'IDE Arduino (bibliothèque `Arduino_BMI270_BMM150`), puis, depuis la racine du dépôt :

```bash
python src/enregistrer_session.py --port /dev/ttyACM0 --sortie data/hf800_coin_session_31.csv --participant A
python src/verifier_session.py data/hf800_coin_session_31.csv
```

Sous Windows, le port s'appelle par exemple `COM3`.

## Notebooks et résultats

| Notebook | Contenu | Résultat principal |
|---|---|---|
| `01_analyse_signaux` | Montage centré, 100 Hz : premières analyses, SVM et Random Forest | 33,3 % en validation croisée (sessions 1 à 8) |
| `02_diagnostic_zones` | Pourquoi ça ne marche pas : test de permutation, rapport signal/bruit, signaux moyens | p = 0,07, non significatif ; signaux moyens confondus |
| `03_pilote_800hz` | Pilote à 800 Hz, montage centré puis décentré | Centré : zones toujours confondues. Décentré : différences d'amplitude et de spectre |
| `04_classification_800hz` | Mercredi : choix des caractéristiques et du modèle, test final | Validation croisée 64,6 % (p = 0,002) ; **test sur les sessions 9-10 : 16/24 = 66,7 %** |
| `05_amelioration` | Mercredi : courbe d'apprentissage, validation imbriquée, point de vue de l'attaquant | Validation imbriquée 67,7 % ; top-2 87,5 % ; test sur 11-12 (vendredi) : 20,8 % |
| `06_derive_entre_jours` | Pourquoi le modèle de mercredi échoue vendredi | Jour deviné à 95,8 % ; test sur 19-20 : M 29,2 %, V 54,2 %, M+V 37,5 % |
| `07_vendredi_complet` | Vendredi : dérive, courbe d'apprentissage, test final | Validation imbriquée 52,6 % ; **test sur les sessions 27-30 : 33/48 = 68,8 %** |

Les deux évaluations du montage décentré, du point de vue de l'attaquant :

| | Mercredi | Vendredi (test 27-30) |
|---|---|---|
| Précision par frappe | 16/24 = 66,7 % (test 9-10) | 33/48 = 68,8 % |
| Intervalle de confiance à 95 % | 44,7 – 84,4 % | 53,7 – 81,3 % |
| Top-2 | 87,5 % (validation croisée) | 100 % |
| Code de 4 frappes trouvé en 3 essais ou moins | 37,8 % (validation croisée) | 44,8 % |
| Nombre médian d'essais pour un code | 6 (validation croisée) | 4 |

Avec 4 zones, il existe 256 codes de 4 frappes : au hasard, 3 essais suffisent dans 1,2 % des cas, et il faut 128 essais en médiane.

## Ce qu'on en retient

- Le montage centré échoue à cause de sa symétrie : vues du capteur, les zones 1 et 2 (comme 3 et 4) sont équivalentes.
- Avec le montage décentré, l'information vient de l'amplitude (liée à la distance) et du spectre. La part d'énergie sous 50 Hz sur l'axe y (`bande_y_0_50`) sépare la rangée du haut de celle du bas ; c'est aussi la seule caractéristique qui reste stable d'une installation à l'autre.
- L'attaque marche si elle est calibrée sur l'installation du moment (environ 67 à 69 % sur deux installations). Elle ne survit pas à un recollage du capteur, et les mesures dérivent même au cours d'une matinée : un classifieur distingue les deux blocs de sessions de vendredi dans 72,4 % des cas.
- Vendredi, le test final (68,8 %) dépasse nettement la validation croisée imbriquée (52,6 %). Ce peut être la chance, ou bien, c'est une hypothèse, le fait que les sessions de test ont été enregistrées juste après les dernières sessions d'entraînement.

## Limites

- Les conditions sont favorables : frappe au stylo, une seule surface, deux participants.
- Le pavé n'a que 4 zones, soit 256 codes de 4 frappes, contre 10 000 pour un vrai pavé numérique.
- Les codes de 4 frappes sont simulés à partir de frappes indépendantes.
- Toutes les sessions ont désormais servi de test au moins une fois : une nouvelle analyse sur ces données ne peut être qu'exploratoire. Un nouveau test final demande d'enregistrer de nouvelles sessions.
