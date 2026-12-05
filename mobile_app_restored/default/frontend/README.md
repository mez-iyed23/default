# Frontend partagé P4 — Design System & Layouts par rôle

Bienvenue dans le frontend commun du projet **P4** (P1 · Authentification / RBAC,
P2 · Présences, P3 · Emploi du temps & M1/M2/M3).
Welcome to the shared P4 frontend: one design system, one role-aware shell, so
the three modules never fork their UI.

> Ce dossier ne contient **aucune règle d'autorisation** : le backend Django
> (P1) reste l'unique source de vérité. Le frontend ne fait qu'afficher
> l'espace correspondant au rôle actif.

---

## 1. Démarrage / Getting started

```bash
cd frontend
npm install
cp .env.example .env.local   # facultatif : valeurs par défaut déjà correctes
npm run dev                  # http://127.0.0.1:5173
npm run build                # build de production dans dist/
npm run preview              # prévisualiser le build
```

Prérequis : **Node.js ≥ 20.19** (Vite 7), npm ou bun/pnpm.

### Variables d'environnement

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000/api/v1` | Base de l'API Django |
| `VITE_AUTH_MODE` | `auto` | `auto` (Token si présent, sinon Session), `token`, `session` |
| `VITE_DEMO_MODE` | `true` | Profil de démonstration local quand P1 n'est pas lancé |
| `VITE_AUTH_ME_PATH` | `/auth/me/` | Profil de l'utilisateur connecté |
| `VITE_AUTH_LOGIN_PATH` | `/auth/login/` | Connexion |
| `VITE_AUTH_LOGOUT_PATH` | `/auth/logout/` | Déconnexion |

`.env.local` est ignoré par Git : aucun secret ne doit être commité.

### Dépendances installées

- **react** / **react-dom** — UI.
- **react-router-dom** — routage client (`BrowserRouter`).
- **lucide-react** — icônes (aucune police d'icônes distante).
- **tailwindcss** + **@tailwindcss/vite** — styles utilitaires (Tailwind v4).
- **vite** + **@vitejs/plugin-react** — serveur de dev et build.

---

## 2. Arborescence / Folder structure

```text
frontend/
├── .env.example
├── index.html
├── package.json
├── vite.config.js
├── README.md
└── src/
    ├── main.jsx                 # montage React
    ├── App.jsx                  # BrowserRouter + routes
    ├── index.css                # Tailwind + jetons (@theme)
    ├── services/
    │   └── api.js               # client fetch centralisé (Token / Session / CSRF)
    ├── context/
    │   └── AuthContext.jsx      # utilisateur, rôles, rôle actif, mode démo
    ├── design_system/
    │   ├── Button.jsx
    │   ├── Card.jsx
    │   ├── DataTable.jsx
    │   ├── Modal.jsx
    │   ├── Alert.jsx
    │   ├── StatusBadge.jsx
    │   └── index.js             # point d'entrée unique
    ├── layouts/
    │   ├── MainLayout.jsx       # coquille responsive (drawer / sidebar fixe)
    │   ├── Navbar.jsx
    │   ├── Sidebar.jsx
    │   ├── RoleSwitcher.jsx
    │   └── navigation.js        # navigation filtrée par rôle
    ├── components/ui/
    │   └── PageHeader.jsx
    └── pages/
        ├── OverviewPage.jsx
        ├── EmploiDuTempsPage.jsx
        ├── ResourcesPage.jsx
        ├── DesignSystemPage.jsx
        ├── NotFoundPage.jsx
        └── attendance/          # M2 : appel, QR, scan, justifications
```

Chaque module (M1, M2, M3) peut poser ses pages dans ce même dossier `src/pages/`
ou créer son sous-dossier ; les composants partagés restent dans
`src/design_system/`.

---

## 3. Client API (`src/services/api.js`)

```js
import { api, ApiError } from "../services/api";

// GET avec query string
const ressources = await api.get("/resources/", { query: { module: 3 } });

// POST JSON
await api.post("/resources/3/epingle/", { est_epingle: true });

// Upload multipart (Content-Type laissé au navigateur)
const form = new FormData();
form.append("titre", "TD 2");
form.append("fichier", file);
await api.post("/resources/upload/", form);
```

- **Token DRF** : `api.setToken("…")` (ou `localStorage["p4.auth.token"]`),
  puis chaque requête envoie `Authorization: Token <token>`.
- **Session** : `credentials: "include"` est toujours activé ; sur toute requête
  mutante le client lit le cookie `csrftoken` et ajoute `X-CSRFToken`.
- `ApiError` expose `status`, `data` (corps décodé) et `url` ; les erreurs de
  validation DRF (`{"champ": ["…"]}`) restent lisibles.
- Un `401` efface le jeton stocké.

Aucun mot de passe ni secret n'est conservé dans le stockage local.

---

## 4. `AuthContext` & `RoleSwitcher`

### Contrat

```js
const {
  user,              // { matricule, full_name, email, roles: ["A1", …] }
  roles,             // rôles réellement accordés (P1 / UserRole)
  activeRole,        // "A1" | "A2" | "A3" | "N1" | "N2" | "N3"
  switchActiveRole,  // (role) => boolean — false si le rôle n'est pas accordé
  hasRole,           // (role) => boolean
  isDemo,            // true en aperçu local
  isAuthenticated,
  isLoading,
  login,             // ({ matricule, password }) => profil
  logout,            // () => void
  refreshUser,       // recharge /auth/me/
} = useAuth();
```

Règles :

1. `switchActiveRole` **n'accorde aucun droit** : il change seulement l'espace
   affiché, et uniquement parmi `user.roles`. Un rôle absent renvoie `false`.
2. Le rôle actif est mémorisé (`localStorage["p4.activeRole"]`) et revalidé à
   chaque connexion ; s'il n'est plus accordé, on retombe sur le premier rôle.
3. Les réponses P1 acceptées : `roles: ["A1"]`, `roles: [{ role: "A1" }]` ou
   `role_assignments: [{ role: "A1" }]`.
4. Toute autorisation réelle vient du backend : une page masquée côté client
   doit aussi être protégée par l'API (403).

### Mode aperçu de démonstration

Sans serveur P1, `VITE_DEMO_MODE=true` (défaut) charge un profil local avec tous
les rôles, ce qui permet de tester les six espaces :

| Rôle | Libellé | Espaces visibles |
| --- | --- | --- |
| `A1` | Étudiant | Emploi du temps, scan QR, justifications, ressources |
| `A2` | Enseignant | Emploi du temps, appel, QR, ressources |
| `A3` | Administration | Emploi du temps uniquement (ressources masquées) |
| `N1` | Chef de département | Emploi du temps, validation des justifications, ressources |
| `N2` | Doyen | Emploi du temps, ressources |
| `N3` | Scolarité | Emploi du temps, ressources |

Le `RoleSwitcher` (barre supérieure) affiche un badge « Aperçu démo » et rappelle
que les droits restent vérifiés côté serveur.

### Navigation (`src/layouts/navigation.js`)

| Module | Route | Rôles |
| --- | --- | --- |
| M1 | `/emploi-du-temps` | tous |
| M2 | `/attendance/qr/scan` | `A1` |
| M2 | `/attendance/justifications` | `A1` |
| M2 | `/attendance` | `A2` |
| M2 | `/attendance/qr` | `A2` |
| M2 | `/attendance/justifications/review` | `N1` |
| M3 | `/resources` | `A1`, `A2`, `N1`, `N2`, `N3` (**jamais `A3`**) |

---

## 5. Design system — exemples d'utilisation

Tout s'importe depuis `src/design_system/index.js` :

```jsx
import {
  Alert, Button, Card, DataTable, Modal, StatusBadge,
} from "../design_system";
```

### `StatusBadge`

```jsx
<StatusBadge status="Présent" />        // émeraude
<StatusBadge status="En attente" />     // ambre
<StatusBadge status="Non justifié" />   // rose
<StatusBadge status="Libre" tone="neutral" />
<StatusBadge status="Publié" label="Sans pastille" withDot={false} size="sm" />
```

Correspondances officielles (`statusTone(status)` les expose) :

| Tonalité | Statuts |
| --- | --- |
| `success` (émeraude) | Présent, Justifié, Accepté, Publié, Résolu |
| `warning` (ambre) | Pending, En attente, Programmé |
| `danger` (rose) | Absent, Non justifié, Rejeté |
| `neutral` (ardoise) | tout autre libellé |

### `Button`

```jsx
<Button>Enregistrer</Button>
<Button variant="secondary" size="sm">Annuler</Button>
<Button variant="danger" onClick={supprimer}>Supprimer</Button>
<Button variant="ghost" leftIcon={<Plus />}>Ajouter</Button>
<Button loading>Soumission…</Button>
```

Variantes : `primary` · `secondary` · `danger` · `ghost` — tailles : `sm` · `md` · `lg`.
`loading` désactive le bouton et annonce « Chargement… » aux lecteurs d'écran.

### `Card`

```jsx
<Card
  title="Ressources du module"
  subtitle="3 ressources publiées"
  actions={<Button size="sm">Déposer</Button>}
  footer={<span className="text-xs">Dernière mise à jour : hier</span>}
>
  Contenu libre
</Card>
```

### `DataTable`

```jsx
<DataTable
  rows={ressources}
  rowKey={(r) => r.id}
  columns={[
    { key: "titre", header: "Titre" },
    { key: "statut", header: "Statut", render: (r) => <StatusBadge status={r.statut} /> },
    { key: "actions", header: "", align: "right", render: () => <Button size="sm">Ouvrir</Button> },
  ]}
  emptyMessage="Aucune ressource pour ce module."
  caption="Liste des ressources"
/>
```

Le tableau défile horizontalement dès **360 px** : jamais de colonnes écrasées.

### `Modal`

```jsx
<Modal
  open={ouvert}
  onClose={() => setOuvert(false)}
  title="Confirmer la suppression"
  footer={<Button variant="danger" onClick={confirmer}>Supprimer</Button>}
>
  Cette action est définitive.
</Modal>
```

Fermeture par **Échap**, clic sur l'arrière-plan ou bouton ; le défilement de la
page est verrouillé pendant l'ouverture ; `aria-modal` et titre relié par
`aria-labelledby`.

### `Alert`

```jsx
<Alert tone="info">Information neutre.</Alert>
<Alert tone="success" title="Publié">La ressource est visible.</Alert>
<Alert tone="warning" title="Programmé">Invisible avant le 10/12.</Alert>
<Alert tone="error" title="Refusé" onDismiss={fermer}>Accès non autorisé.</Alert>
```

---

## 6. Responsive

- Mobile-first : testé à partir de **360 px** de largeur.
- `< 1024 px` : barre supérieure + tiroir de navigation (fermeture au clic sur
  un lien, sur l'arrière-plan ou via le bouton).
- `≥ 1024 px` : barre latérale fixe de 288 px, contenu centré (max 1280 px).
- Modales : feuille en bas d'écran sur mobile, boîte centrée sur desktop.
- `prefers-reduced-motion` : animations neutralisées.

---

## 7. Vérification / Checks

```bash
npm run build     # doit produire dist/ sans erreur ni avertissement bloquant
```

Le build n'appelle aucune API : le mode démo permet de parcourir l'interface
hors ligne.
