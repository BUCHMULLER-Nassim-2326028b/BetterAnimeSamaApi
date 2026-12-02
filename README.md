# AnimeSamaApi v2 — Documentation technique

Fork de [TMCooper/AnimeSamaApi](https://github.com/TMCooper/AnimeSamaApi). API HTTP JSON non officielle, écrite en Python avec Flask. Cette documentation décrit le code du ZIP v2, non une API officielle ni un service dont la disponibilité est garantie. Utiliser uniquement des contenus pour lesquels vous disposez des droits nécessaires.

## Sommaire

- [Démarrage et configuration](#démarrage-et-configuration)
- [Architecture](#architecture)
- [Contrat HTTP](#contrat-http)
- [Répertoire des routes](#répertoire-des-routes)
- [Catalogue v2](#catalogue-v2)
- [Filtres dynamiques](#filtres-dynamiques)
- [Routes historiques](#routes-historiques)
- [Intégration client et IA](#intégration-client-et-ia)
- [Déploiement Alwaysdata](#déploiement-alwaysdata)
- [Cache et erreurs](#cache-et-erreurs)
- [Tests et limites](#tests-et-limites)
- [Crédits et licence](#crédits-et-licence)

## Démarrage et configuration

Python 3.11 ou 3.12 conseillé (compatibilité exacte des dépendances à vérifier sur la plateforme ; le fichier requirements contient Flask 3.1.2 et plusieurs dépendances épinglées). Depuis la racine :

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Sous Windows PowerShell, activer avec `.venv\Scripts\Activate.ps1`. Adresse locale par défaut : `http://127.0.0.1:5000`. Le lancement direct désactive debug et reloader. `Api.launch()` appelé directement conserve ses propres valeurs par défaut (debug et reloader activés).

| Variable d'environnement | Défaut | Rôle |
|---|---|---|
| `IP` | `127.0.0.1` | Adresse d'écoute de main.py |
| `PORT` | `5000` | Port de main.py |
| `ANIMESAMA_BASE_URL` | Non définie | URL source explicitement configurée par l'administrateur ; sinon découverte différée |

Le domaine découvert est conservé dans une variable globale du processus. Le serveur WSGI utilise `wsgi:application` (objet `Yui.app`). Aucun contrôle Git interactif au démarrage.

## Architecture

```text
main.py                 lancement HTTP
wsgi.py                 callable WSGI application
src/api.py              routes historiques + enregistrement Blueprint /api
src/backend.py          Cardinal : index local, recherche, métadonnées
src/catalogue.py        Blueprint v2, filtres, pagination, cache mémoire
src/utils/config.py     configuration historique
src/utils/utils.py      utilitaires et découverte de domaine
src/utils/resolvers.py  traitement historique des lecteurs
src/data/json/AnimeInfo.json  index généré à l'exécution
tests/test_catalogue.py tests unitaires
```

Le catalogue v2 ne dépend pas de l'index JSON historique. Il transmet les filtres à la source puis extrait les cartes HTML. Les routes historiques peuvent créer ou actualiser l'index local. Ne pas confondre l'index disque avec le cache mémoire v2.

## Contrat HTTP

Toutes les routes décrites sont GET, sensibles à la casse. Les paramètres sont dans la query string, pas dans un corps JSON. Encoder les accents, espaces et caractères spéciaux avec la bibliothèque HTTP du client. Les listes sont représentées par des clés répétées (`genre=Action&genre=Romance`), non par une chaîne séparée par virgules. Aucun jeton d'API ni authentification n'est implémenté dans Flask. Aucun contrat CORS explicite. Les réponses historiques ne partagent pas toutes la même enveloppe : elles peuvent être un objet, une liste ou une chaîne JSON. Les exemples ci-dessous sont illustratifs, pas des réponses live.

## Répertoire des routes

| Route | Paramètres principaux | Réponse |
|---|---|---|
| `/` | q obligatoire | objet test |
| `/config` | aucun | IP, PORT |
| `/api/status` | aucun | objet état Flask |
| `/api/getAnimeSamaURL` | aucun | objet url |
| `/api/catalogue` | filtres ci-dessous | page JSON |
| `/api/filters` | aucun | options et limites |
| `/api/new` | filtres catalogue | page, tri ajout par défaut |
| `/api/recent` | filtres catalogue | page, tri recent par défaut |
| `/api/top` | filtres catalogue | page, tri note par défaut |
| `/api/movies` | filtres catalogue | page, type Film imposé |
| `/api/series` | filtres catalogue | page, type Anime imposé |
| `/api/getAllAnime` | r | chaîne ou code source numérique |
| `/api/loadBaseAnimeData` | aucun | liste ou chaîne |
| `/api/getSerchAnime` | q, l | liste |
| `/api/getInfoAnime` | q ou n | liste de panneaux |
| `/api/getSpecificAnime` | q ou n, s, v | objet |
| `/api/getAnimeLink` | n ou q, s, v | liste historique |
| `/api/getScanHashmap` | n ou q | objet |
| `/api/getScanLink` | n ou q, c | objet |

## Catalogue v2

### GET /api/catalogue

| Paramètre | Type | Défaut / contraintes | Paramètre source |
|---|---|---|---|
| search | string | absent | search |
| type | string répétable | absent | type[] |
| language | string répétable | absent | langue[] |
| genre | string répétable | absent | genre[] |
| status | string répétable | absent | current[] |
| year_min | integer | 1900–2099 | annee_min |
| year_max | integer | 1900–2099 | annee_max |
| episodes_min | integer | >= 0 | episodes_min |
| episodes_max | integer | >= 0 | episodes_max |
| chapters_min | integer | >= 0 | chapitres_min |
| chapters_max | integer | >= 0 | chapitres_max |
| score_min | float fini | 0–10 | note_min |
| sort | string | pertinence | tri |
| page | integer | 1, >= 1 | page |

Toutes les bornes numériques sont facultatives. Minimum supérieur au maximum : HTTP 400. Les quatre paramètres de liste acceptent aussi leurs noms natifs avec crochets ; si les deux formes sont présentes, la forme publique prévaut. Les autres paramètres natifs ne sont pas des alias publics. Les valeurs de listes ne sont pas validées localement : utiliser `/api/filters`. Les paramètres inconnus sont ignorés. La logique AND/OR exacte est décidée par la source et n'a pas été vérifiée. Le serveur ajoute les quatre valeurs `listes_src[]` historiques ; les listes personnelles ne sont pas exposées comme fonctionnalité utilisateur.

### Tris

| Valeur | Signification |
|---|---|
| pertinence | Pertinence |
| titre | Titre A → Z |
| ajout | Derniers ajouts sur le site |
| recent | Sorties les plus récentes |
| ancien | Sorties les plus anciennes |
| episodes | Nombre d'épisodes |
| chapitres | Nombre de chapitres |
| note | Meilleures notes AniList |

Les libellés sont ceux observés dans le formulaire. Le tri `ajout` ne constitue pas un flux garanti des derniers épisodes ; `recent` est distinct de la date d'ajout. Les valeurs de notes et dates ne sont pas renvoyées dans les cartes observées.

### Réponse paginée

```json
{
  "page": 1,
  "per_page": 48,
  "total": 1,
  "total_pages": 1,
  "has_next": false,
  "results": [
    {
      "id": "exemple",
      "title": "Exemple",
      "url": "https://example.org/catalogue/exemple/",
      "image": "https://example.org/cover.jpg",
      "cover": "https://example.org/cover.jpg",
      "link": "https://example.org/catalogue/exemple",
      "lien": "https://example.org/catalogue/exemple",
      "thumbnail": "https://example.org/thumb.webp",
      "types": ["Anime", "Film"],
      "languages": ["VOSTFR", "VF"],
      "media_types": ["series", "movie"]
    }
  ]
}
```

| Champ | Type / interprétation |
|---|---|
| page | entier demandé |
| per_page | entier, hypothèse fixe 48 |
| total | entier fourni par la source |
| total_pages | ceil(total / per_page), zéro si total zéro |
| has_next | page < total_pages |
| results | tableau de cartes, éventuellement vide |
| id | dernier segment de data-url, pas un ID AniList |
| title | titre brut de data-nom |
| url | URL de la carte |
| link, lien | alias de url sans slash final |
| image, cover | même valeur data-img, éventuellement null |
| thumbnail | src de la miniature, éventuellement null |
| types | badges source dédupliqués |
| languages | alt des drapeaux, dédupliqués |
| media_types | series si Anime, movie si Film ; les deux possibles ; sinon tableau vide |

Le parseur ignore les cartes sans titre ou chemin. Le nombre de cartes peut donc être inférieur au total annoncé. Ne pas utiliser `results.length` pour déterminer la fin de pagination. La taille 48 reste à confirmer en production. Une page au-delà du total n'est pas rejetée localement. Les genres, synopsis, année, note, statut et nombre d'épisodes ne font pas partie de cette réponse : ils ne doivent pas être inventés côté client.

### Routes raccourcis

| Route | Tri par défaut | Type forcé |
|---|---|---|
| /api/new | ajout | aucun |
| /api/recent | recent | aucun |
| /api/top | note | aucun |
| /api/movies | pertinence | Film |
| /api/series | pertinence | Anime |

Même enveloppe et mêmes paramètres que catalogue. Un `sort` explicite remplace le tri par défaut ; un `type` explicite ne remplace pas le type forcé de movies/series. Une œuvre mixte peut apparaître dans les deux sections. Le catalogue ne garantit pas une entrée distincte par film associé.

### Exemples de navigation

```text
/api/catalogue?type=Anime&sort=ajout
/api/catalogue?type=Film&sort=recent
/api/catalogue?type=Anime&language=VF&score_min=8&sort=note
/api/catalogue?genre=Action&genre=Romance&year_min=2020&year_max=2026
/api/catalogue?type=Anime&status=En+cours&episodes_min=20&episodes_max=30
/api/catalogue?search=Exemple&page=2
/api/movies?sort=note
/api/series?sort=titre
```

## Filtres dynamiques

### GET /api/filters

Aucun paramètre. Extrait les champs du formulaire HTML initial. Exemple abrégé :

```json
{
  "types": ["Anime", "Scans", "Webtoon", "Film", "Autres"],
  "languages": ["VOSTFR", "VF", "VASTFR", "VCN"],
  "statuses": ["En cours", "Terminé"],
  "genres": ["Action", "Romance"],
  "sorts": [{"label": "Pertinence", "value": "pertinence"}],
  "limits": {
    "year_min": {"min": 1900.0, "max": 2099.0},
    "year_max": {"min": 1900.0, "max": 2099.0},
    "episodes_min": {"min": 0.0, "max": null},
    "episodes_max": {"min": 0.0, "max": null},
    "chapters_min": {"min": 0.0, "max": null},
    "chapters_max": {"min": 0.0, "max": null},
    "score_min": {"min": 0.0, "max": 10.0}
  }
}
```

Les genres et tris de cet exemple sont volontairement abrégés. `limits` est indexé par nom de paramètre public ; un champ absent du formulaire peut être absent de l'objet. `null` signifie pas de borne HTML. Les types et tris doivent être non vides, sinon HTTP 502. La validation des tris reste codée en dur côté serveur : un nouveau tri découvert dynamiquement nécessite une mise à jour de SORTS.

### Genres observés lors de l'analyse du formulaire

Action, Adolescence, Aliens / Extra-terrestres, Amitié, Amour, Apocalypse, Art, Arts martiaux, Assassinat, Autre monde, Aventure, Combats, Comédie, Crime, Cyberpunk, Danse, Démons, Détective, Donghua, Dragon, Drame, Ecchi, Ecole, Elfe, Enquête, Famille, Fantastique, Fantasy, Fantômes, Futur, Gastronomie, Ghibli, Guerre, Harcèlement, Harem, Harem inversé, Histoire, Historique, Homosexualité, Horreur, Isekai, Jeunesse, Jeux, Jeux vidéo, Josei, Journalisme, Kaï, LGBT+, Mafia, Magical girl, Magie, Maladie, Mariage, Mature, Mechas, Médiéval, Militaire, Monde virtuel, Monstres, Musique, Mystère, Nekketsu, Ninjas, Nostalgie, Paranormal, Philosophie, Pirates, Police, Politique, Post-apocalyptique, Pouvoirs psychiques, Préhistoire, Prison, Psychologique, Quotidien, Religion, Réincarnation / Transmigration, Romance, Samouraïs, School Life, Science-Fantasy, Science-fiction, Scientifique, Seinen, Shôjo, Shôjo-Ai, Shônen, Shônen-Ai, Slice of Life, Société, Sport, Super pouvoirs, Super-héros, Surnaturel, Survie, Survival game, Technologies, Thriller, Tournois, Travail, Vampires, Vengeance, Voyage, Voyage temporel, Webcomic, Yakuza, Yaoi, Yokai, Yuri.

Cette liste est un instantané fourni pendant l'analyse ; privilégier le endpoint dynamique.

## Routes historiques

### GET /?q=test

`q` obligatoire non vide après trim. Réponse exacte : `{"Bonjours":"Je suis une api...","Valeur q ":"test","Cardinal value":"Cardinal.test()"}`. Attention à l'espace final de la clé `Valeur q `. Sans q : HTTP 400.

### GET /config

`{"IP":"127.0.0.1","PORT":5000}` par défaut. Sous WSGI, ces valeurs ne représentent pas nécessairement l'adresse publique.

### GET /api/status

`{"API Status":"Online"}`. Vérifie uniquement Flask, pas la disponibilité de la source.

### GET /api/getAnimeSamaURL

Objet `{"url":"https://example.org"}` (pas un tableau). Peut contenir null si découverte infructueuse.

### GET /api/getAllAnime

`r=True` force la reconstruction de l'index local ; respecter la casse. Peut prendre longtemps. Réponse de succès : chaîne JSON `"Recuperation achever"`. Un index existant peut donner un message demandant un reset. Une erreur source peut être retournée comme chaîne ou entier JSON sans statut HTTP d'erreur correspondant. Ne pas appeler à chaque démarrage du client.

### GET /api/loadBaseAnimeData

Aucun paramètre. Retourne l'index ; peut déclencher une reconstruction si absent, vide ou domaine divergent. Exemple :

```json
[{"title":"Exemple","link":"https://example.org/catalogue/exemple","cover":"https://example.org/cover.jpg","types":["Anime"],"languages":["VF"],"alt_titles":["Titre alternatif"]}]
```

Les trois derniers champs peuvent être absents (ancien cache ou parseur de secours). Peut renvoyer une chaîne d'erreur ou une liste vide.

### GET /api/getSerchAnime

Orthographe historique `Serch`, pas `Search`. `q` obligatoire, `l` entier facultatif (défaut 5 ; invalide revient à 5 ; pas de validation de positivité). Recherche floue locale RapidFuzz et recherche distante si nécessaire. Exemple : `/api/getSerchAnime?q=Exemple&l=5`.

```json
[{"title":"Exemple","alt_titles":[],"lien":"https://example.org/catalogue/exemple","cover":"https://example.org/cover.jpg","types":["Anime"],"languages":["VF"],"score":98.0}]
```

`score` est une similarité de recherche, pas une note AniList. Les résultats issus du fallback distant peuvent ne pas avoir `types` ni `languages`. Aucun résultat : `[]`.

### GET /api/getInfoAnime

`q` ou `n` obligatoire (q prioritaire). Recherche le meilleur résultat par titre ; ne garantit pas une correspondance exacte par ID. Renvoie une liste de panneaux associés à l'œuvre, avec synopsis et titres alternatifs si trouvés.

```json
[
  {"base_url":"https://example.org/catalogue/exemple","title":"Exemple","alt_titles":[],"cover":"https://example.org/cover.jpg","synopsis":"Synopsis illustratif.","Saison":"Saison 1","type":"series","url":"https://example.org/catalogue/exemple/saison1/"},
  {"base_url":"https://example.org/catalogue/exemple","title":"Exemple","alt_titles":[],"cover":"https://example.org/cover.jpg","synopsis":"Synopsis illustratif.","Saison":"Film spécial","type":"movie","url":"https://example.org/catalogue/exemple/film/"}
]
```

| Panneau source | type |
|---|---|
| panneauAnime | series |
| panneauFilm | movie |
| panneauScan | manga |
| panneauVisual | visual |

`Saison` est un libellé historique, même pour les films. `title` désigne l'œuvre parente, pas nécessairement le titre du film. Le synopsis et la couverture sont ceux de l'œuvre parente. Aucun résultat : `[]`. Le parseur reconnaît les appels JavaScript à deux arguments chaînes ; un changement de structure peut donner une liste vide.

### GET /api/getSpecificAnime

`q` ou `n` obligatoire (q prioritaire), `s` facultatif (sélecteur de saison/panneau), `v` facultatif. Retourne un objet de même forme qu'un panneau de getInfoAnime. Sans s, le code choisit un panneau par défaut via match_season ; sans v, l'URL est conservée telle quelle. Si v est fourni, vf/dub/french/fr sont normalisés vers vf, toute autre valeur vers vostfr. Pas de prise en charge garantie de VASTFR ou VCN ici. Aucun résultat : `{}`.

### GET /api/getAnimeLink

Route historique de lecture, à réserver aux contenus autorisés. `n` ou `q` obligatoire (n prioritaire), `s` et `v` facultatifs. Retourne une liste d'objets `{ "episode": 1, "url": "…" }` ; numérotation à partir de 1 dans le code v2. L'URL n'est pas garantie d'être un fichier direct ; un embed peut être retourné. Aucun résultat : `[]`. Ne pas considérer cette route comme un service de diffusion garanti.

### GET /api/getScanHashmap

`n` ou `q` obligatoire (n prioritaire). Métadonnées historiques des chapitres : `{"title":"Exemple","max_chapter":2,"1":25,"2":21}`. Les clés numériques sont des chaînes JSON et les valeurs des nombres d'images. Échec : `{}`. Les chapitres fractionnaires peuvent être mal représentés.

### GET /api/getScanLink

Route historique pour les contenus autorisés. `n` ou `q` obligatoire (n prioritaire), `c` facultatif (chapitre ou all ; omission équivaut à all). Réponse : objet dont les clés sont `Chapitre 1`, etc., et les valeurs des tableaux d'URL. Échec : `{}`. Les deux routes scans utilisent encore un domaine codé en dur dans le backend, indépendamment de la configuration de la source.

## Intégration client et IA

### Exemple Python (catalogue)

```python
import requests
BASE = 'http://127.0.0.1:5000'
params = [('type', 'Anime'), ('genre', 'Action'), ('genre', 'Romance'), ('sort', 'note'), ('page', 1)]
r = requests.get(BASE + '/api/catalogue', params=params, timeout=30)
r.raise_for_status()
data = r.json()
for item in data['results']:
    print(item['title'], item['media_types'])
```

### Exemple JavaScript / TypeScript (catalogue)

```javascript
const BASE = 'http://127.0.0.1:5000';
async function catalogue({ page = 1, types = ['Anime'], genres = [], sort = 'ajout' } = {}) {
  const params = new URLSearchParams({ page: String(page), sort });
  types.forEach(t => params.append('type', t));
  genres.forEach(g => params.append('genre', g));
  const response = await fetch(`${BASE}/api/catalogue?${params}`);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
```

Pour un client navigateur sur un autre domaine, prévoir une configuration CORS explicite côté serveur ou un proxy de même origine. Pour une application Android, préférer HTTPS en production ; localhost désigne l'appareil lui-même.

### Types TypeScript des nouvelles réponses

```typescript
interface CatalogueItem {
  id: string;
  title: string;
  url: string;
  link: string;
  lien: string;
  image: string | null;
  cover: string | null;
  thumbnail: string | null;
  types: string[];
  languages: string[];
  media_types: ('series' | 'movie')[];
}
interface CataloguePage {
  page: number;
  per_page: number;
  total: number;
  total_pages: number;
  has_next: boolean;
  results: CatalogueItem[];
}
interface FilterOptions {
  types: string[];
  languages: string[];
  genres: string[];
  statuses: string[];
  sorts: { label: string; value: string }[];
  limits: Record<string, { min: number | null; max: number | null }>;
}
interface AnimePanel {
  base_url: string;
  title: string;
  alt_titles: string[];
  cover: string | null;
  synopsis: string;
  Saison: string;
  type: 'series' | 'movie' | 'manga' | 'visual';
  url: string;
}
```

### Consignes à transmettre à une IA qui développe le client

1. Utiliser `/api/catalogue` pour la navigation paginée et `/api/filters` pour construire les contrôles. Ne pas télécharger tout l'index pour filtrer localement.
2. Utiliser `media_types` pour classer les œuvres et `type` pour classer les panneaux ; ne jamais déduire le type de `Saison` seul. Une œuvre mixte peut figurer dans deux catégories. Un tableau vide signifie type vidéo non reconnu, pas série par défaut.
3. Utiliser `id` comme clé de carte dans une page ; pour des panneaux distincts, utiliser leur URL comme clé. Ne pas supposer qu'un slug est accepté par les routes historiques qui recherchent un titre.
4. Ne pas inventer les genres, notes, années, dates ou nombres d'épisodes absents des cartes. Les filtres appliqués ne sont pas des métadonnées individuelles.
5. Réinitialiser la page à 1 lorsque les filtres changent. Charger la suite seulement si `has_next`. Dédupliquer les cartes par id si nécessaire. Prévoir annulation des requêtes obsolètes et temporisation de la recherche.
6. Traiter séparément les états chargement, liste vide, erreur 400, erreur 502 et erreur réseau. Ne pas interpréter une erreur comme un catalogue vide.
7. Les routes historiques ont des formes de réponse différentes et peuvent retourner des erreurs avec HTTP 200. Vérifier le type JSON avant de lire les champs.
8. Les nouveautés (`recent`) et ajouts (`ajout`) sont des tris d'œuvres ; aucun flux de derniers épisodes, planning ou tendances n'est implémenté.
9. Ne pas supposer que les routes de détail prennent un ID, ni que les langues des cartes sont disponibles pour tous les panneaux.
10. Ne pas modifier le contrat historique sans versionnement ; ajouter des champs facultatifs plutôt que renommer `Saison`, `lien` ou `getSerchAnime`.

### Migration v1 → v2

Les chemins historiques sont conservés. Le nouveau catalogue possède une enveloppe paginée, contrairement à l'index historique. Rafraîchir l'index une fois avec `/api/getAllAnime?r=True` si les anciennes entrées ne contiennent pas les nouveaux badges. Adapter les modèles client pour accepter les champs facultatifs. La classification des panneaux est désormais explicite. Les anciens clients qui ignorent les champs supplémentaires devraient continuer à fonctionner, mais la compatibilité n'a pas été testée de bout en bout.

## Déploiement Alwaysdata

1. Copier le dépôt complet dans un répertoire du compte, puis installer les dépendances dans un environnement virtuel compatible.
2. Configurer un site Python WSGI avec le fichier absolu `wsgi.py` et le callable `application`. Le répertoire du projet doit être importable et `src/data/json/` doit être accessible en écriture pour les routes historiques.
3. Si le site est configuré en processus HTTP plutôt que WSGI, utiliser l'adresse et le port attribués par l'hébergeur, via IP et PORT, puis `python main.py`. Ne pas supposer que 5000 est le port attribué.
4. Redémarrer le site après changement de configuration ou de code. Vérifier `/api/status` avant `/api/filters` et `/api/catalogue`.
5. En cas de « Connection to upstream failed », consulter les journaux de démarrage : interpréteur, dépendances, imports, chemin WSGI, port et adresse d'écoute. Si status fonctionne mais catalogue échoue, examiner plutôt la connexion sortante et la réponse source.

Le panneau Alwaysdata et le déploiement réel n'ont pas été vérifiés dans cette préparation. Le serveur Flask de développement n'est pas recommandé comme serveur public de production ; préférer WSGI. Ajouter authentification ou limitation de débit si le service est exposé publiquement.

## Cache et erreurs

| Cache | Durée | Portée |
|---|---|---|
| Catalogue v2 | 300 secondes | mémoire du processus, clé domaine + paramètres |
| Filtres | 3600 secondes | mémoire du processus, clé domaine + filters |
| Index historique | jusqu'à actualisation | fichier src/data/json/AnimeInfo.json |

Le cache mémoire est commun aux routes v2, borné à 256 entrées, éviction de la moins récemment utilisée. Les appels réseau ne sont pas verrouillés pendant leur exécution : plusieurs requêtes concurrentes peuvent charger la même clé. Pas de cache partagé entre workers ni d'invalidation publique. Timeout HTTP v2 : 15 secondes par requête source, pas une garantie de durée totale.

| HTTP | Cas |
|---|---|
| 200 | succès HTTP ; vérifier le contenu des routes historiques |
| 400 | paramètre obligatoire absent, page invalide, tri inconnu, bornes invalides |
| 404 | route inexistante |
| 502 | erreur source ou réponse catalogue invalide ; formulaire indisponible |
| 500 | exception non interceptée, notamment certaines erreurs de parsing historique |

Exemples v2 : `{"error":"invalid sort"}`, `{"error":"page must be positive"}`, `{"error":"minimum exceeds maximum"}`, `{"error":"Catalogue unavailable"}`, `{"error":"Filters unavailable"}`, `{"error":"Filter form unavailable"}`. Les erreurs de conversion Python peuvent également être exposées dans `error`. Les routes historiques utilisent notamment `{"error":"Paramètre 'q' manquant"}`.

## Tests et limites

```bash
python -m unittest discover -s tests
python -m compileall main.py wsgi.py src tests
```

Les quatre tests fournis couvrent les badges mixtes et langues, les paramètres répétés et score décimal, les bornes inversées, et l'extraction d'un filtre. Ils ne constituent pas des tests d'intégration. Dans la préparation initiale du ZIP, les tests fonctionnels n'ont pas pu être exécutés faute de dépendances ; cette documentation ne prétend pas les avoir validés.

Checklist de recette : status 200 ; filters non vide ; catalogue avec page 1 puis 2 ; film et série ; genres répétés ; note minimale ; tri invalide 400 ; bornes inversées 400 ; source indisponible 502 ; ancien index ; panneau film correctement typé. Vérifier aussi les tailles de pages réelles et les valeurs de filtres.

Limitations connues : source externe changeante, formulaire éventuellement injecté en JS, pagination supposée 48, absence de métadonnées individuelles riches dans les cartes, pas de garantie sur la logique des filtres multiples, pas de taux limite, pas de CORS configuré, pas d'OpenAPI généré, pas de derniers épisodes ni de planning ni de tendances. Les routes historiques peuvent être lentes ou retourner des formes d'erreur non uniformes. Le domaine détecté n'est pas automatiquement réévalué à chaque requête.

### Roadmap (non implémentée)

- Tests d'intégration avec fixtures HTML et tests de contrat Flask.
- Métadonnées détaillées et identifiants stables, validation des filtres dynamiques.
- Flux distinct de dernières mises à jour, planning et tendances après analyse de sources autorisées.
- Cache partagé, protection de l'API, documentation OpenAPI, gestion uniforme des erreurs.

## Crédits et licence

Projet original : [TMCooper/AnimeSamaApi](https://github.com/TMCooper/AnimeSamaApi). Le fork conserve le fichier LICENSE original (GNU GPL v3 ; consulter le texte exact pour les obligations de redistribution). Anime-Sama et AniList sont des services tiers, sans affiliation officielle revendiquée. Respecter les conditions d'utilisation et les droits des titulaires de contenus.
