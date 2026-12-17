# Color Palette Changer

G?n?rer des palettes OKlab, extraire les couleurs d?une image et recolorer des
images. Le CLI et l?interface web partagent les m?mes palettes JSON.

## Installation et lancement

Python 3.10+ ; depuis la racine du projet :

```sh
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py --port 5000
```

Ouvrir http://127.0.0.1:5000. Le serveur local ?coute uniquement sur localhost,
sans debug. L?interface permet de g?n?rer, augmenter, importer et sauvegarder
les palettes, puis de recolorer les images. Contrat API : `/openapi.json`.

## CLI

Collecter les palettes Lospec de 16 couleurs et extraire leurs PNG + JSON :

```sh
python main.py --scrape-palettes -p 16
# Limiter aux 100 premiers resultats du tri Default :
python main.py --scrape-palettes -p 16 --limit 100
```

La collecte utilise le filtre de taille exacte et le tri `Default` de Lospec,
avec pagination jusqu'a epuisement par defaut. Les PNG sources sont conserves
dans `inputs/palettes/lospec/`, sous leur identifiant Lospec lisible (par exemple
`sweetie-16.png`, sans suffixe `-1x`). Aucun index n'est cree. Les apercus et JSON
extraits sont ecrits dans `palettes/` ; `-o` permet de choisir un autre dossier.
Les chemins sont relatifs au repertoire courant.

Une relance ignore les PNG deja telecharges et les exports PNG/JSON complets,
mais reconstruit les exports manquants. La limite compte aussi les fichiers
deja presents. Aucune suppression automatique n'est effectuee. Les requetes
sont espacees et les erreurs reseau temporaires sont retentees ; une erreur
persistante arrete la commande, qui peut etre relancee. La route de recherche
Lospec est interne au site et peut evoluer. L'extraction partage le traitement
existant : elle peut fusionner des couleurs proches et changer leur ordre.

G?n?rer une palette (PNG et JSON) :

```sh
python main.py --generate-palette -c "#336699" -L 0.08 -a 0.02 -b 0.02 -p 5 -o palettes/demo.png
```

Le mode par d?faut est `analogous`. `--mode complementary` choisit une ligne
al?atoire en OKlab ? luminosit? constante et ignore les pas `-L`, `-a`, `-b`.
Sans couleur, la couleur de d?part est al?atoire ; sans pas, les pas valent z?ro.

Extraire une palette depuis une image :

```sh
python main.py --extract-palette --input-image seaside_serenity.png -o palettes/extracted.png
```

Les chemins relatifs d?extraction partent de `inputs/palettes/`. Le nombre de
couleurs est d?termin? par l?image, sans taille cible. Cette commande remplace
l?ancien script `palette_extraction.py`.

Augmenter chaque couleur d?une palette :

```sh
python main.py --palette-augmentation --palette palettes/demo.json -f 4 -o palettes/augmented.png
```

Le facteur multiplie le nombre de couleurs. Les pas omis sont tir?s au hasard ;
`-L`, `-a`, `-b` permettent de les fixer.

Recolorer une image :

```sh
python main.py --map --input-image lenna.png --palette palettes/demo.json --image-mapping oklab-clusters -o outputs/lenna.png
```

Les chemins relatifs de recoloration partent de `inputs/images/`. M?thodes :
`grayscaled` (d?faut, niveaux de gris) et `oklab-clusters` (groupes de couleurs).
L?affectation des couleurs est al?atoire : relancer peut changer le r?sultat.
Les chemins absolus sont accept?s pour les deux types d?image source.

Toutes les options :

```sh
python main.py --help
```

## Organisation et donn?es

```text
app.py             Application Flask et point d?entr?e web
main.py            Point d?entr?e CLI unique
frontend/          templates/ HTML et static/ JS/CSS
src/               Palettes, OKlab, extraction, mapping, cache, JSON et contrat API
tests/             Tests pytest
scripts/           V?rification de l?interface
inputs/images/     Images ? recolorer (non versionn?es)
inputs/palettes/    Images ? analyser (non versionn?es)
palettes/          Palettes PNG + JSON sauvegard?es
outputs/           Images recolor?es sauvegard?es
assets/            Exemples versionn?s
deploy/            Configuration WSGI, systemd et d?pendances de production
```

Le web stocke par d?faut ses donn?es ? la racine du projet. Les aper?us restent
dans `.cache/web-drafts/` jusqu?? suppression manuelle ; **Save** les ajoute ?
la biblioth?que persistante. Les uploads deviennent des PNG RGB dans
`inputs/images/`. Limites web : 16 Mio par requ?te et 4 millions de pixels.

Le CLI r?sout ses chemins depuis le r?pertoire courant. Le cache de mapping
(`.cache/*.npy`) d?pend du nom d?image, de la m?thode et de la taille de palette,
sans v?rifier le contenu : supprimer les fichiers concern?s si l?image change.
Les JSON restent compatibles entre CLI et web ; ils contiennent les couleurs
finales, y compris les doublons ?ventuels.

## Tests

```sh
python -m pip install pytest
python -m pytest -q
```

Le workflow `.github/workflows/ci-cd.yml` lance pytest sur Ubuntu avec Python
3.12 pour les pushes sur `main`, les pull requests vers `main` et les lancements
manuels depuis GitHub Actions. Il utilise les images temporaires des tests :
aucun fichier local ni secret requis. Aucun déploiement automatique pour le moment.

## D?ploiement

Pour le VPS Linux existant, suivre [deploy/README.md](deploy/README.md) :
installation, service systemd et reverse proxy Nginx. Le point d?entr?e est
`deploy.wsgi:application`, mont? sous `/color-palette-changer`, avec Gunicorn
sur `127.0.0.1:8001`. Les donn?es persistantes sont dans
`/var/lib/color-palette-changer` ; le compte `ubuntu` doit pouvoir y ?crire.

D?ployer aussi `src/` et `frontend/`. Installer `deploy/requirements.lock`,
ex?cuter les tests puis red?marrer `color-palette-changer`. Adapter les chemins
du service pour un autre serveur. La biblioth?que publique n?a pas
d?authentification : les visiteurs peuvent sauvegarder et supprimer des palettes.
