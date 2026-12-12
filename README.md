# SmartRoute CM — Aide à la planification des tournées de livraison

> **Avertissement (données fictives)** : Toutes les données de ce projet (points routiers inspirés de Douala, temps de trajet, niveaux de congestion, coûts en FCFA, immatriculations, numéros de téléphone et comptes utilisateurs) sont **entièrement fictives et simulées** à des fins pédagogiques. Elles ne doivent jamais être présentées comme des mesures réelles de la circulation au Cameroun.

## 1. Présentation

**SmartRoute CM** (Projet 4 — CDWFS Projets Django) est une application web d'aide à la planification des tournées de livraison urbaine adaptée au contexte d'un réseau routier simplifié : routes dégradées, tronçons fermés, congestion différenciée selon le type de véhicule (`moto` vs `véhicule léger`).

### Architecture imposée (3 couches)

```text
Vue.js 3 + Vite (navigateur)  <── HTTP/JSON (JWT) ──>  API Django REST Framework  <── ORM ──>  PostgreSQL (ou repli SQLite)
```

- Aucun accès direct à la base de données depuis le navigateur.
- Toutes les règles métier, permissions par rôle (`Administrateur`, `Gestionnaire`, `Livreur`) et calculs Dijkstra sont exécutés côté serveur.

### Découpage en 5 modules (équipe)

| Membre | Branche | Module Django (`backend/apps/`) | Responsabilités principales |
| :--- | :--- | :--- | :--- |
| **Yannis** (Lead Tech) | `feat/yannis-dijkstra` | `itineraires` | Architecture dépôt, `/api/health/`, `ponderation.py`, Dijkstra multi-critères, comparaisons, tests T1/T2 |
| **Sandra** | `feat/sandra-auth` | `accounts` | Authentification JWT, gestion comptes/rôles, sécurité, test T3 |
| **Serena** | `feat/serena-reseau` | `reseau` | Points & tronçons routiers, contraintes, fermeture/réouverture, fixtures 3 scénarios, tests T4/T5/T6 |
| **Daphné** | `feat/daphne-flotte` | `flotte` | Véhicules, livreurs, points de livraison, colis, contrôle capacité, test T7 |
| **Mary** | `feat/mary-tournees` | `tournees` | Tournées, étapes ordonnées, vue livreur mobile, test T8 |

---

## 2. Prérequis

- **Python** `3.12+` (testé avec Python 3.14)
- **Node.js** `20+` et **npm**
- **PostgreSQL** `15+` (recommandé en production/soutenance) — ou SQLite intégré pour le développement local rapide (`DB_ENGINE=sqlite`).
- **Git**

---

## 3. Installation et lancement (nouveau poste en moins de 30 min)

### 3.1 Cloner et configurer l'environnement

```bash
git clone https://github.com/Davesilver-1950/projet_Django.git
cd projet_Django
cp .env.example .env
```

Adaptez `.env` avec vos identifiants PostgreSQL (`DB_ENGINE=postgresql` par défaut dans `.env.example`).

#### Initialisation de la base PostgreSQL

Créez la base et l'utilisateur dans PostgreSQL (`psql -U postgres`) :

```sql
CREATE USER smartroute_user WITH PASSWORD 'mot_de_passe_fictif_local' CREATEDB;
CREATE DATABASE smartroute_cm OWNER smartroute_user;
```

Le droit `CREATEDB` est nécessaire à `python manage.py test`, qui crée une base de test temporaire (poste de développement local uniquement).

Si l'utilisateur existe déjà (ou si son mot de passe est refusé), mettez-le à jour :

```sql
ALTER USER smartroute_user WITH PASSWORD 'mot_de_passe_fictif_local' CREATEDB;
```

Le mot de passe doit être identique à `POSTGRES_PASSWORD` dans `.env`.

*(Optionnel)* Pour un test rapide sans PostgreSQL local, passez `DB_ENGINE=sqlite` dans `.env`. Sans fichier `.env` (ou sans variable `DB_ENGINE`), Django utilise SQLite.

### 3.2 Back-end Django

```bash
cd backend
python -m venv .venv
```

Activer l'environnement virtuel :
- **Windows (PowerShell)** : `.\.venv\Scripts\Activate.ps1`
- **Linux / macOS** : `source .venv/bin/activate`

Installer les dépendances, appliquer les migrations, charger le jeu de démonstration fictif et lancer le serveur :

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_itineraires
python manage.py runserver
```

Comptes fictifs créés par `seed_demo_itineraires` (usage local uniquement) :
- **Gestionnaire** : `gestionnaire_demo` / `SmartRouteGest2026!`
- **Administrateur** : `admin_demo` / `SmartRouteAdmin2026!`
- **Livreur** : `livreur_demo` / `SmartRouteLiv2026!`

Vérification rapide : ouvrir `http://127.0.0.1:8000/api/health/` — doit renvoyer HTTP `200` avec `"status": "ok"` et `"donnees_fictives": true`.

### 3.3 Front-end Vue.js + Vite

Dans un second terminal, depuis la racine du dépôt :

```bash
cd frontend
npm install
npm run dev
```

L'interface est accessible sur `http://localhost:5173`.

---

## 4. Tests automatisés

Depuis le dossier `backend/` (avec l'environnement virtuel activé) :

```bash
python manage.py test
```

Tests du module `itineraires` (T1, T2, pondération, permissions API, erreur `422 AUCUN_ITINERAIRE`, scénario avant/après, performance 100 nœuds) :

```bash
python manage.py test apps.itineraires
```

Tests du module `reseau` (permissions, validation des poids, T4/T5/T6, scénarios) :

```bash
python manage.py test apps.reseau
```

Documentation technique du moteur d'itinéraires : [`docs/moteur-itineraires.md`](docs/moteur-itineraires.md).

---


## 5. Module Réseau routier (Serena)

Le module `backend/apps/reseau/` gère le graphe routier fictif (points et tronçons). Le moteur d'itinéraires lit ces données directement en base à chaque calcul (sans cache) : fermer un tronçon ou changer sa congestion modifie donc immédiatement le prochain calcul.

### API (`/api/reseau/`)

| Méthode | Route | Rôle |
| :--- | :--- | :--- |
| GET / POST | `/api/reseau/points/` | Lister / créer un point routier |
| GET / PATCH / DELETE | `/api/reseau/points/{id}/` | Détail / modifier / supprimer |
| GET / POST | `/api/reseau/troncons/` | Lister / créer un tronçon |
| GET / PATCH / DELETE | `/api/reseau/troncons/{id}/` | Détail / modifier / supprimer |
| POST | `/api/reseau/troncons/{id}/fermer/` | Fermer un tronçon (exclu des calculs) |
| POST | `/api/reseau/troncons/{id}/rouvrir/` | Rouvrir un tronçon |

Filtres sur la liste des tronçons : `?est_ferme=true|false`, `?congestion=fluide|moderee|forte`, `?etat_route=bon|degrade|tres_degrade|impraticable`, `?point=<id>` (origine ou destination).
Filtres sur les points : `?quartier=`, `?q=` (recherche sur le nom).

Exemple de création d'un tronçon (`POST /api/reseau/troncons/`) :

```json
{
  "origine": 1,
  "destination": 2,
  "distance_km": 2.1,
  "duree_base_min": 6.0,
  "congestion": "moderee",
  "etat_route": "bon",
  "praticable_moto": true,
  "praticable_vehicule_leger": true,
  "double_sens": true
}
```

La réponse contient aussi des champs calculés côté serveur : `libelle`, `origine_nom`, `destination_nom` et `praticable_pour` (praticabilité réelle pour `moto` et `vehicule_leger`, fermeture comprise).

### Permissions

| Rôle | Lecture | Écriture (POST, PATCH, DELETE, fermer, rouvrir) |
| :--- | :--- | :--- |
| Anonyme | 401 | 401 |
| Livreur | oui | 403 |
| Gestionnaire | oui | oui |
| Administrateur | oui | oui |

Les droits sont vérifiés côté serveur (`apps/reseau/permissions.py`). L'affichage du front n'est qu'un confort.

### Règles métier et codes d'erreur

Format uniforme des erreurs : `{"code", "message", "details"}`.

| Situation | HTTP | `code` |
| :--- | :--- | :--- |
| Distance ou durée négative, nulle ou non finie | 400 | `DONNEES_INVALIDES` |
| Origine identique à la destination | 400 | `DONNEES_INVALIDES` |
| Tronçon déjà existant (même origine et même destination) | 400 | `DONNEES_INVALIDES` |
| Nom de point déjà utilisé | 400 | `DONNEES_INVALIDES` |
| Fermer un tronçon déjà fermé | 409 | `TRONCON_DEJA_FERME` |
| Rouvrir un tronçon non fermé | 409 | `TRONCON_DEJA_OUVERT` |
| Supprimer un point utilisé par une livraison, une tournée ou un calcul | 409 | `SUPPRESSION_IMPOSSIBLE` |
| Aucun chemin praticable (calcul d'itinéraire) | 422 | `AUCUN_ITINERAIRE` |

Un tronçon est exclu du calcul s'il est fermé (`est_ferme`), si son état est `impraticable`, ou s'il n'est pas praticable pour le type de véhicule demandé.
La suppression d'un point supprime aussi ses tronçons (`CASCADE`).

### Scénarios fictifs de démonstration

```bash
python manage.py charger_scenario_reseau normal
python manage.py charger_scenario_reseau congestion
python manage.py charger_scenario_reseau route_fermee
```

La commande peut être relancée à tout moment pour changer de scénario (elle met à jour les points et tronçons existants sans les dupliquer). Chaque scénario charge 10 points et 16 tronçons.

Résultats pour Bonanjo → Bonamoussadi en véhicule léger :

| Scénario | Plus court en distance | Plus rapide en temps |
| :--- | :--- | :--- |
| `normal` | 8,6 km (28,2 min) | 10,8 km (25 min) |
| `congestion` | 8,6 km (72,3 min) | 10,8 km (32 min) |
| `route_fermee` (Deido <-> Bonamoussadi fermé) | 10,6 km | 10,8 km |

Scénario de soutenance : charger `normal`, calculer l'itinéraire (8,6 km), fermer le tronçon Deido <-> Bonamoussadi, recalculer (10,6 km, détour par Makepe).

### À savoir pour les autres modules

- Les modèles `PointRoutier` et `TronconRoutier` sont dans `apps/reseau/models.py` (contrat partagé). Daphné (points de livraison) et Mary (tournées) y accèdent par clé étrangère vers `PointRoutier`.
- Lister les points dans une liste déroulante : `GET /api/reseau/points/` (lecture autorisée à tous les rôles connectés).
- Avant de supprimer un point, vérifier qu'il n'est lié à aucun point de livraison ni tournée (sinon 409).
- Écran Vue : `frontend/src/views/ReseauView.vue`, appels API dans `frontend/src/services/reseauService.js`.
- Toutes les données du réseau sont fictives : ne jamais les présenter comme des mesures réelles de la circulation à Douala.




## 6. Workflow Git de l'équipe

- `main` : branche protégée des jalons validés (`v0.1`, `v0.2`, `v1.0`).
- `dev` : branche d'intégration commune.
- `feat/<prenom>-<module>` : branches de fonctionnalités fusionnées dans `dev` via Pull Request relue.
- **Sécurité** : aucun secret (`.env`, mots de passe réels) ni base locale (`db.sqlite3`) ne doit être versionné.
