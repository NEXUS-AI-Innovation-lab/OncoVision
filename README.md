# OncoVision

**Plateforme générique de collaboration temps réel sur imagerie.**

Plusieurs personnes ouvrent la même image, l'explorent à des zooms différents, et
annotent ensemble : chaque tracé apparaît immédiatement chez les autres, avec la
couleur de son auteur. Le cas d'usage démontré ici est l'**imagerie médicale**
(pathologie numérique : lames de microscope SVS, TIFF, DICOM), mais le cœur du
système ne connaît rien à la médecine — il manipule des images, des salles et des
formes géométriques.

| | |
|---|---|
| **Aujourd'hui** | Imagerie 2D : lames entières, 13 niveaux de zoom, annotation collaborative, segmentation de noyaux par IA |
| **Horizon** | Imagerie 3D (piles d'images, volumes). L'architecture est découpée pour que ce soit une évolution et non une réécriture |

> Ce dépôt est pensé pour être **repris** : par un autre projet qui veut
> l'intégrer (voir [Intégration](#intégration-dans-un-autre-projet)), ou par les
> promotions suivantes qui porteront la 3D.

---

## Architecture

```
                    ┌──────────────────────┐
                    │   app  (React 19)    │   Interface : visionneuse,
                    │   SPA + bibliothèque │   outils de tracé, salles
                    └──────────┬───────────┘
                               │  REST + WebSocket
                    ┌──────────▼───────────┐
                    │   rest  (FastAPI)    │   Tuilage des images, salles
                    │   API + temps réel   │   collaboratives, diffusion
                    └─────┬──────────┬─────┘
                          │          │
              ┌───────────▼──┐   ┌───▼────────────┐
              │   MongoDB    │   │     MinIO      │
              │  métadonnées │   │  images (S3)   │
              └──────────────┘   └────────────────┘
                          │
                    ┌─────▼────────────────┐
                    │ segmenter (InstanSeg)│   Segmentation IA
                    │ PyTorch              │   des noyaux et cellules
                    └──────────────────────┘
```

| Service | Rôle | Technologie | Port |
|---------|------|-------------|------|
| [`app/`](./app) | Interface et bibliothèque React réutilisable | React 19, TypeScript, Vite | 5173 |
| [`rest/`](./rest) | API REST + WebSockets, tuilage des images | Python, FastAPI | 8000 |
| [`segmenter/`](./segmenter) | Segmentation IA (noyaux, cellules) | Python, InstanSeg, PyTorch | 7000 |
| `mongodb` | Métadonnées des images et des salles | MongoDB 8 | 27017 |
| `minio` | Stockage des images, compatible S3 | MinIO | 9000 / 9001 |

Deux pages détaillent l'architecture : [`archs/simple.html`](./archs/simple.html)
(vue fonctionnelle) et [`archs/tech.html`](./archs/tech.html) (vue technique).

---

## Démarrage rapide

### Prérequis

- Docker et Docker Compose v2
- Git

### Lancement

```bash
git clone https://github.com/NEXUS-AI-Innovation-lab/OncoVision.git
cd OncoVision

# Copier et éditer les variables d'environnement
cp .env.example .env

# Lancer la pile complète
docker compose -f compose-local.yml up --build
```

Une fois démarré :

| | |
|---|---|
| Interface | http://localhost:5173 |
| API REST | http://localhost:8000 |
| Documentation de l'API | http://localhost:8000/docs — voir ci-dessous |
| Console MinIO | http://localhost:9001 |
| Segmenter | http://localhost:7000 |

> **`/docs` répond 404 par défaut.** La documentation interactive n'est servie
> que si `ENVIRONMENT=dev` est présent dans le `.env` ; sinon FastAPI démarre en
> mode production et ne l'expose pas.

Le fichier [`compose-local.override.yml`](./compose-local.override.yml) décale les
ports (8010 et 5174) et ajoute le segmenter : utile quand une autre pile occupe
déjà 5173 ou 8000.

```bash
docker compose -f compose-local.yml -f compose-local.override.yml up --build
```

### Production

```bash
docker compose -f compose-prod.yml up -d
```

---

## Intégration dans un autre projet

OncoVision s'intègre de deux façons, selon ce dont vous avez besoin.

### 1. Comme service Docker, sans récupérer le code source

C'est la voie recommandée. Le dossier [`integration/`](./integration) contient un
paquet autonome — un `docker-compose.yml`, un `.env.example` et un fichier de
configuration — qui lance OncoVision à partir d'images publiées. Vous n'avez ni à
cloner ce dépôt, ni à compiler quoi que ce soit.

```bash
cd integration
cp .env.example .env
docker compose pull && docker compose up -d
```

L'API est alors disponible et documentée sur `http://localhost:8000/docs`.
Voir [`integration/README.md`](./integration/README.md) pour le contrat complet :
routes, format des messages WebSocket et variables d'environnement.

### 2. Comme bibliothèque React, pour encastrer la visionneuse

Le dossier `app/` se construit aussi en bibliothèque. Elle expose la visionneuse,
les outils de tracé et les hooks, à encastrer dans une interface existante :

```tsx
import { RestProvider, RoomViewer } from '@nexus-ai-innovation-lab/oncovision';

<RestProvider url="http://localhost:8000">
  <RoomViewer roomId={roomId} />
</RestProvider>
```

`RestProvider` doit envelopper l'arbre : c'est lui qui partage le contexte REST
entre la visionneuse et les outils.

---

## Structure du projet

```
OncoVision/
├── app/                  # Frontend React (SPA + bibliothèque)
│   ├── src/
│   │   ├── components/
│   │   │   ├── viewers/  # Visionneuse, canevas, outils de tracé
│   │   │   └── room/     # Salles collaboratives
│   │   ├── hooks/        # Hooks (rest, websocket)
│   │   ├── types/        # Types TypeScript
│   │   └── utils/
│   └── public/
├── rest/                 # API Python
│   ├── api/              # Routeurs de base
│   ├── controllers/      # image, draw, room
│   ├── database/         # Connexions MongoDB et S3
│   ├── models/           # Modèles de formes
│   ├── registry/         # Registre d'images
│   └── utils/            # Conversion d'images
├── segmenter/            # Service de segmentation IA
├── integration/          # Paquet d'intégration pour projets tiers
├── archs/                # Pages d'architecture (fonctionnelle, technique)
├── docker/               # Services d'infrastructure seuls
├── compose-local.yml     # Pile complète (développement)
├── compose-prod.yml      # Pile complète (production)
└── .github/workflows/    # Intégration continue
```

---

## Fonctionnalités

- **Visualisation d'images lourdes** : DICOM, SVS (Aperio), TIFF, DeepZoom, avec
  tuilage dynamique — une lame de plusieurs gigaoctets s'ouvre sans la charger
  entièrement.
- **Annotation collaborative temps réel** : crayon, ligne, rectangle, cercle,
  ellipse, polygone. Les tracés transitent par WebSocket et portent la couleur de
  leur auteur.
- **Salles de travail** : plusieurs participants, une ou plusieurs images par
  salle, ajout d'images en cours de session.
- **Segmentation par IA** : détection des noyaux et des cellules via InstanSeg.
- **Mesures** : rayon, aire et périmètre des formes tracées.

---

## Conventions

Les versions des dépendances Python sont **épinglées** dans
`rest/requirements.txt` et `segmenter/requirements.txt`. Ce n'est pas une
précaution théorique : une montée de version automatique de FastAPI avait
supprimé `Query(enum=)` et cassé le segmenter. Ne pas dépingler sans tester.

Les fins de ligne sont normalisées en LF par [`.gitattributes`](./.gitattributes).

---

## Contexte

Projet individuel de SAE, BUT 3 Informatique — IUT de Créteil-Vitry, UPEC.
