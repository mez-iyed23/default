# Kit de démonstration officiel — CDC §7

Ce guide décrit le jeu de données créé par `python manage.py seed_demo` et la
manière de dérouler les **11 étapes du scénario imposé** (`CDC_Hackathon_R2_Pedagogie_Ver2.0.pdf`,
§9) sur le site réel, avec le backend réel.

> Les données ne sont jamais codées en dur dans l'interface : chaque écran lit
> l'API Django. Le mode aperçu du frontend (`VITE_DEMO_MODE`) est **désactivé par
> défaut** pour que la démonstration ne puisse pas afficher de fausses données.

---

## 1. Prérequis

- Python 3.12+ et le virtualenv du dépôt (`.venv`), Node 20+.
- Aucun service externe : SQLite suffit pour la démonstration (PostgreSQL est
  supporté mais n'a pas été rejoué dans le cadre de ce kit).
- Base **dédiée** à la démonstration : le kit refuse de s'installer dans une base
  qui contient déjà un emploi du temps sans son marqueur (`notes = "KIT:…"`).

## 2. Création sûre du jeu de données

Depuis la racine du dépôt, avec une base neuve (fichier à la racine de
`backend/`, jamais la base de travail `db.sqlite3`) :

```bash
cd backend
export DB_ENGINE=sqlite
export DB_NAME=demo_kit.sqlite3

../.venv/Scripts/python.exe manage.py migrate --no-input
../.venv/Scripts/python.exe manage.py seed_demo
```

Sous Linux/macOS : `../.venv/bin/python manage.py migrate --no-input` puis
`../.venv/bin/python manage.py seed_demo`.

La commande est **idempotente** : la relancer ne duplique rien. Elle ne supprime,
ne vide et ne réinitialise jamais aucune donnée. En cas de collision avec un
compte non-démo portant le même matricule, elle s'arrête avec une erreur explicite
sans rien écraser.

Démarrage de l'application :

```bash
# terminal 1 — API
cd backend && DB_ENGINE=sqlite DB_NAME=demo_kit.sqlite3 \
  ../.venv/Scripts/python.exe manage.py runserver 127.0.0.1:8000

# terminal 2 — interface
cd frontend && npm run dev        # http://127.0.0.1:5173
```

`npm run dev` n'active plus aucun repli de démonstration : les erreurs d'API sont
visibles et les données affichées proviennent de la base ci-dessus.

## 3. Comptes de démonstration

Mot de passe de développement commun : **`demo12345`** (comptes de démo
uniquement, jamais à réutiliser en production).

| Matricule | Rôle | Usage dans le scénario |
|---|---|---|
| `N3-RECTORAT` | N3 | Calendrier universitaire, vue globale |
| `N2-FACULTE` | N2 | Attribue les salles (étape 1), valide la publication (étape 4), tableau de bord faculté (étape 11) |
| `N1-DEPARTEMENT` | N1 (GL) | Chef du département Génie logiciel : étapes 2 à 11 |
| `N1-IA-DEPARTEMENT` | N1 (IA) | Second chef : ne voit que son département (étape 4) |
| `A3-LOGISTIQUE` | A3 | Support logistique (lecture seule) |
| `ENS-0042` | A2 | Enseignant des **deux** départements (GL et IA) |
| `ENS-0043` … `ENS-0047` | A2 | Enseignants permanents du département GL |
| `ENS-0050`, `ENS-0051` | A2 | Enseignants permanents du département IA |
| `VAC-0011`, `VAC-0012` | A2 | Vacataires (affectation directe, RG-22) |
| `ETU-2026-014` | A1 | 4 absences en TD (GL301) → préavis à l'étape 7 |
| `ETU-2026-015` | A1 | 5 absences → alerte à l'étape 7, justificatif à l'étape 8 |
| `ETU-2026-021` | A1 | 6 absences → déjà au-delà du seuil |
| `ETU-2026-033` | A1 | 7 absences dans `GL304` (matière non comptée) |
| `ETU-2026-047` | A1 | 6 absences dont 3 en CM (`GL302`) |
| `ETU-2026-099` | A1 | Étudiant endetté (GL3 G2, dette `GL301`) |

Les 6 étudiants nommés savent se connecter ; les autres étudiants du kit (30 par
groupe) existent comme inscrits mais n'ont pas de mot de passe utilisable.

## 4. Contenu du jeu de données

| Objet | Contenu |
|---|---|
| Facultés | 8 (référentiel complet), 2 départements dans `FST` : `GL` et `IA` |
| Spécialités | 2 par département : `GL`, `SI` (GL) ; `IA`, `DS` (IA) |
| Sections / groupes | 2 niveaux (L3, M1) × 3 groupes de 30 étudiants par spécialité = 720 inscrits |
| Matières | `GL301`…`GL306` (dont **`GL304` non comptée**) + `IA301`…`IA303` |
| Enseignants | 8 permanents (dont `ENS-0042` dans les 2 départements) + 2 vacataires |
| Salles | 12 (amphis, TD, labos), dont `SALLE-MNT` en maintenance ; **aucune affectation** (N2 la fait à l'étape 1) |
| Calendrier | 2 jours fériés (12–13/10/2026), vacances (20/12/2026–03/01/2027), Ramadan (08/02–09/03/2027), période EMD (15–27/03/2027) |
| Campagne de vœux | 2 campagnes ouvertes (GL, IA) ; 7 fiches déposées sur 8 permanents ; `ENS-0047` retardataire ; besoin `GL306` TP non couvert |
| EDT | Semaines passées publiées, semaines à venir en brouillon, **5 conflits volontaires** |
| Dettes | 3 étudiants endettés (RG-21), dont `ETU-2026-099` en chevauchement |
| Présences | 26 feuilles : historique de 6 semaines + feuille du jour ouverte + feuille à absence présumée |
| EMD | 2 épreuves publiées sur la période d'examens |
| Ressources | 3 ressources `GL301` (1 épinglée, 1 programmée) |

Les 5 conflits de l'EDT de départ sont **réels** (deux séances se chevauchent ou
violent une contrainte de salle) ; ils ne sont pas stockés comme des indicateurs :

1. **enseignant** : `ENS-0046` a deux TD au même créneau ;
2. **salle** : deux séances dans `S-311` au même créneau ;
3. **groupe** : deux séances du groupe GL3‑G3 au même créneau ;
4. **capacité** : un CM de 90 étudiants dans `AMPHI-D` (20 places) ;
5. **type de salle** : un TP dans une salle de TD (`S-101`).

Les conflits 1 à 3 sont détectés par le rapport de conflits ; les conflits 4 et 5
sont refusés par la validation de salle (RG-07) du service de séances.

## 5. Les 11 étapes du scénario officiel

> Les étapes sont dans l'ordre du CDC §9. « Résultat attendu » décrit ce que
> l'application doit afficher avec les données du kit.

### Étape 1 — Salles et calendrier
**Acteur** : N2 (doyen). **Action** : attribuer les salles aux deux départements
(écran des salles) ; consulter le calendrier du rectorat déjà chargé.
**Attendu** : chaque salle passe au département choisi ; les 4 périodes du
calendrier (fériés, vacances, Ramadan, examens) sont visibles sans ressaisie.
**État** : démontrable.

### Étape 2 — Paramétrage du département
**Acteur** : N1 (GL). **Action** : consulter la grille normale, la matière
décochée (`GL304`), la case CM non cochée, le seuil à 5.
**Attendu** : `GL304` n'alimente pas le seuil ; les absences en CM ne comptent
pas ; le seuil est 5.
**État** : **partiel** — le comptage (matière, CM, seuil) est réel et modifiable
par l'API ; la grille horaire, les pondérations TD/TP et la charge de référence
sont encore des constantes serveur (écart CDC préexistant, hors périmètre de ce
kit) : elles ne peuvent pas être saisies depuis l'interface.

### Étape 3 — Clôture des vœux et affectation
**Acteur** : N1. **Action** : relancer le retardataire (`ENS-0047`), clôturer la
campagne, lancer la proposition, affecter `VAC-0011` sur le besoin `GL306` TP non
couvert, traiter la surcharge de `ENS-0042`, valider.
**Attendu** : 7 fiches sur 8, un besoin non couvert qui devient couvert, au moins
un enseignant en surcharge avant ajustement, charges confirmées et notifiées.
**État** : démontrable.

### Étape 4 — Rapport de conflits et publication
**Acteur** : N1 puis N2. **Action** : ouvrir l'EDT de départ, consulter le
rapport de conflits, résoudre les 5 conflits avec les propositions, constater
l'avertissement de l'étudiant endetté, demander la publication ; N2 valide.
**Attendu** : 5 conflits bloquants listés ; chaque proposition appliquée
disparaît du rapport ; l'avertissement RG-21 nomme `ETU-2026-099` ; l'EDT passe
« publié » et est verrouillé ; `N1-IA-DEPARTEMENT` ne voit pas cet EDT.
**État** : démontrable. La publication suit le circuit existant **N1 demande →
N2 valide** (le CDC l'attribue à N1 ; écart préexistant, hors périmètre).

### Étape 5 — Jours fériés, Ramadan et étudiant endetté
**Acteur** : N1, étudiant endetté. **Action** : vérifier qu'aucune séance datée ne
tombe un jour férié ou pendant les vacances ; vérifier les horaires du Ramadan.
**Attendu** : aucun cours les 12–13/10/2026 ni du 20/12/2026 au 03/01/2027 ; les
séances du 08/02 au 09/03/2027 utilisent la grille Ramadan.
**État** : **partiel** — les deux premiers points sont démontrables ; le choix de
séance par l'étudiant endetté en cas de chevauchement (E‑10) n'existe pas encore
dans l'application (écart préexistant, hors périmètre).

### Étape 6 — Déplacement d'une séance publiée
**Acteur** : N2 (correction motivée d'un EDT publié). **Action** : déplacer une
séance publiée avec un motif.
**Attendu** : seuls les étudiants du groupe et l'enseignant concernés reçoivent
une notification ; le déplacement est tracé.
**État** : démontrable via la correction N2 (une séance publiée est verrouillée
pour N1 : règle préexistante).

### Étape 7 — Appel par QR Code et seuil
**Acteur** : `ENS-0043`, étudiants. **Action** : ouvrir la feuille du jour
(« séance de démonstration » créée à l'heure du seed), démarrer le QR ; faire
scanner `ETU-2026-014` ; refaire scanner le même étudiant ; faire scanner un
étudiant d'un autre groupe ; clôturer.
**Attendu** : 1er scan accepté, 2e refusé (doublon), étudiant hors groupe refusé
(403) ; à la clôture `ETU-2026-014` (4 → 5) reçoit le préavis et `ETU-2026-015`
(5 → 6) déclenche l'alerte au chef ; `GL304` et les absences en CM ne déclenchent
rien.
**État** : démontrable. La feuille est ancrée à l'heure du seed : RG‑09 n'accepte
les scans que dans les 15 minutes suivant le début. **Relancer `seed_demo` juste
avant la démonstration** si plus de 15 minutes se sont écoulées.

### Étape 8 — Justificatif et sortie de liste
**Acteur** : `ETU-2026-015`, N1. **Action** : déposer un justificatif sur une
absence, puis N1 l'accepte.
**Attendu** : le compteur passe de 6 à 5 et l'étudiant sort de la liste
« au-delà du seuil » du tableau de bord.
**État** : démontrable (un justificatif en attente est déjà fourni pour la file N1).

### Étape 9 — Absence d'enseignant présumée
**Acteur** : système, N1. **Action** : sur la séance « absence » du jour, aucun
appel n'est ouvert ; déclencher la détection (`detect_presumed_absences`, tâche
planifiée ou rafraîchissement du tableau de bord N1). N1 confirme l'absence.
**Attendu** : la séance passe « enseignant absent présumé », N1 est notifié, la
confirmation annule la séance et l'affiche comme telle aux étudiants.
**État** : démontrable.

### Étape 10 — EMD et éditions
**Acteur** : N1. **Action** : programmer deux EMD (dont un refusé pour conflit),
publier, puis éditer l'EDT d'une spécialité, le planning des EMD, l'EDT d'un
enseignant, le plan d'occupation d'une salle et le volume horaire d'un enseignant.
**Attendu** : l'EMD en conflit est refusé avec la règle et la ressource ; les PDF
correspondent aux données publiées.
**État** : démontrable pour les EMD et les éditions ; l'édition D‑01 est rendue
comme une liste/PDF selon l'écran existant (écart préexistant).

### Étape 11 — Tableaux de bord
**Acteur** : N1 puis N2. **Action** : ouvrir le tableau de bord du département,
puis celui de la faculté.
**Attendu** : absentéisme, absences enseignants, charges/vœux et occupation des
salles cohérents avec les données ; le doyen compare les départements GL et IA.
**État** : démontrable.

## 6. Prouver que les données viennent du backend

1. Aucune variable `VITE_DEMO_MODE` (ou `VITE_DEMO_MODE=false`) : c'est le défaut.
2. Ouvrir l'onglet **Réseau** : chaque écran appelle `/api/v1/...` et renvoie
   `200` avec les données du kit.
3. Arrêter le serveur Django : les pages affichent une erreur, **jamais** des
   données fictives.
4. Les identifiants affichés (matricules, codes de module, dates) sont ceux
   listés au §4 ; ils sont relisibles via l'API (`/api/v1/modules/`,
   `/api/v1/charges/campaigns/`, `/api/v1/schedule/conflicts/report/`,
   `/api/v1/presences/sessions/`).

## 7. Rejouer le seed sans risque

```bash
cd backend
DB_ENGINE=sqlite DB_NAME=demo_kit.sqlite3 ../.venv/Scripts/python.exe manage.py seed_demo
```

- Aucune duplication (utilisateurs, séances, feuilles, compteurs, campagnes,
  dettes, EMD, alertes).
- Aucune suppression : les données non-démo restent intactes (vérifié par test).
- Pour repartir d'un jeu parfaitement neuf, supprimer **le fichier de
  démonstration** `backend/demo_kit.sqlite3` puis relancer `migrate` + `seed_demo` ;
  ne jamais supprimer `db.sqlite3`.

## 8. Vérifications automatisées

```bash
cd backend
DB_ENGINE=sqlite ../.venv/Scripts/python.exe manage.py test core.tests_demo_kit -v 2
DB_ENGINE=sqlite ../.venv/Scripts/python.exe manage.py test organization
cd ../frontend && npm test
```

`core/tests_demo_kit.py` couvre : structure et calendrier, campagne et vœux,
5 conflits réels + refus capacité/type, dettes et avertissement RG‑21, compteurs
4/5/6/7 et 3 absences CM sur 6, alertes, feuille du jour liée, absence présumée,
EMD, authentification réelle, portée des deux chefs, accès API des données, et
idempotence/non-destructivité.

## 9. Limites connues (hors périmètre de ce kit)

- **N1 ne publie pas lui-même** : la publication passe par N2 (circuit existant).
- **E‑10** (choix de séance de l'étudiant endetté) non implémenté.
- **Paramétrage N1** des grilles horaires, pondérations et charges de référence :
  constantes serveur, non éditables.
- **RG‑09, clause de clôture** avant la fin de séance : non contrôlée.
- Le jeu de données contient **9 matières** (6 au département GL selon le kit + 3
  au département IA) afin que le second chef et le doyen disposent de données
  réelles comparables.
- Les deux séances « du jour » sont ancrées à l'heure du seed et peuvent tomber
  un jour non ouvrable (RG‑01) selon la date de démonstration.
- Le rapport de conflits est limité à **120 jours** par l'API existante.
- **PostgreSQL** n'a pas été rejoué : toute la vérification est faite sous SQLite.
