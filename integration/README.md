# OncoVision — paquet d'intégration

Ce dossier permet de lancer OncoVision comme **service externe**, sans récupérer
le code source ni rien compiler. C'est la voie recommandée pour un projet tiers
qui veut offrir de la visualisation et de l'annotation collaborative d'images.

## Démarrage

```bash
cp .env.example .env     # puis changez au moins les deux mots de passe
docker compose pull
docker compose up -d
```

Vérification :

```bash
curl http://localhost:8000/viewer/images
```

Une liste vide (`[]`) est la bonne réponse sur une installation neuve.
L'interface de démonstration est sur <http://localhost:5173>.

**La documentation interactive est désactivée par défaut.** `/docs`, `/redoc`
et `/openapi.json` ne sont servis que si `ENVIRONMENT=dev` ; sinon ils
répondent 404. Mettez `ENVIRONMENT=dev` dans votre `.env` pour les activer, et
retirez-le en production.

Pour inclure la segmentation IA — image lourde, plusieurs gigaoctets :

```bash
docker compose --profile segmenter up -d
```

## Ce que vous obtenez

| Service | Rôle | Port par défaut |
|---------|------|-----------------|
| `rest` | API REST + WebSocket, tuilage des images | 8000 |
| `web` | Interface de démonstration | 5173 |
| `mongodb` | Métadonnées des images et des salles | interne |
| `minio` | Stockage des images, compatible S3 | 9000 / 9001 |
| `segmenter` | Segmentation IA (profil `segmenter`) | 7000 |

Tous les ports se règlent dans le `.env`. Les données persistent dans deux
volumes Docker nommés, `oncovision_images` et `oncovision_metadata`.

---

## Contrat d'API

### Images

| Méthode | Route | Rôle |
|---------|-------|------|
| `GET` | `/viewer/images` | Liste les images disponibles |
| `POST` | `/viewer/images/upload` | Envoie une image (`multipart/form-data`) |
| `GET` | `/viewer/images/{imageId}/info` | Dimensions, niveaux de zoom, métadonnées |
| `GET` | `/viewer/images/{imageId}.dzi` | Descripteur DeepZoom |
| `GET` | `/viewer/images/{imageId}/preview` | Aperçu de l'image entière |
| `GET` | `/viewer/images/{imageId}/level/{level}.webp` | L'image à un niveau de zoom donné |
| `GET` | `/viewer/images/{imageId}/tile/{level}/{tx}_{ty}.webp` | Une tuile précise |

> Le préfixe est bien `/viewer` et non `/image` : le contrôleur s'appelle
> `viewer` dans le code. C'est contre-intuitif, et c'est la première erreur
> que fait toute intégration.

Formats acceptés : **SVS** (Aperio), **TIFF**, **DICOM**. Une lame de plusieurs
gigaoctets n'est jamais chargée entièrement : elle est découpée en tuiles servies
à la demande selon le niveau de zoom.

### Salles collaboratives

| Méthode | Route | Rôle |
|---------|-------|------|
| `GET` | `/room/rooms` | Liste les salles ouvertes |
| `POST` | `/room/rooms` | Crée une salle — corps : `{ "name": "...", "imageIds": ["..."] }` |
| `GET` | `/room/rooms/{roomId}` | État d'une salle : images, formes, auteurs connus |
| `PATCH` | `/room/rooms/{roomId}/images` | Ajoute une image en cours de session — corps : `{ "imageId": "..." }` |

Les corps de requête et de réponse sont en **camelCase**.

### Temps réel

Un seul point d'entrée WebSocket : **`/draw/join_draw`**.

Chaque message porte un champ `type`.

**Du client vers le serveur**

| `type` | Champs | Effet |
|--------|--------|-------|
| `handshake` | `roomId`, `authorId` *(optionnel)*, `authorName` | Rejoint la salle. Sans `authorId`, le serveur en attribue un et tire une couleur |
| `shape_action` | `roomId`, `action`, `source` (`action` \| `undo` \| `redo`) | Crée, modifie ou supprime des formes |
| `leave` | `roomId` | Quitte la salle proprement |

**Du serveur vers le client**

| `type` | Champs | Signification |
|--------|--------|---------------|
| `handshaked` | `roomId`, `authorId`, `color`, `shapes`, `pastActions`, `futureActions` | Réponse au `handshake` : votre identité, votre couleur, et l'état complet de la salle |
| `propagate_shape_action` | `roomId`, `action` | Un **autre** participant a agi. L'émetteur ne reçoit jamais sa propre action en retour |

Si la salle n'existe pas, le serveur ferme la connexion avec le code **4004**
et le motif `Room not found`.

Formes disponibles : crayon libre, ligne, rectangle, cercle, ellipse, polygone.
Chaque forme porte la couleur de son auteur.

> **À savoir avant d'intégrer.** Quand un participant envoie `leave`, ses formes
> sont supprimées de la salle pour tout le monde. Si votre cas d'usage demande
> que les annotations survivent au départ de leur auteur, ne faites pas envoyer
> `leave` par votre client : laissez simplement la connexion se fermer.

---

## Configuration

[`config/oncovision.json`](./config/oncovision.json) décrit le service sous une
forme lisible par un orchestrateur : adresses, capacités, formats acceptés.
Adaptez-y `gatewayUrl` et `publicBaseUrl` si vous placez OncoVision derrière un
reverse proxy.

Attention à `API_URL` dans le `.env` : c'est l'adresse à laquelle le **navigateur**
joint l'API, pas l'adresse interne au réseau Docker. Derrière un proxy, mettez-y
l'adresse publique.

---

## Encastrer la visionneuse plutôt que l'interface entière

Si vous voulez la visionneuse dans votre propre interface au lieu de l'interface
de démonstration, OncoVision se publie aussi en bibliothèque React :

```tsx
import { RestProvider, RoomViewer } from '@nexus-ai-innovation-lab/oncovision';

<RestProvider url="http://localhost:8000">
  <RoomViewer roomId={roomId} />
</RestProvider>
```

`RestProvider` doit envelopper l'arbre : c'est lui qui partage le contexte REST
entre la visionneuse et les outils de tracé.
