# U6. Tout installer dès le début

Source : `_bmad-output/specs/spec-harness-lab-retours-2026-12-31/SPEC.md`, section U6 et décision D2. Risque : écrit dans l'environnement Python et télécharge plusieurs Go. Dépend de U4 (onglet Modèles).

## Existant à réemployer
- `extras.EXTRAS_MB` (six extras, liste fermée), `extras.run_install` (un `uv sync --inexact`, marqueur d'interruption, `InstallStopped`), `load_error`.
- `AppSession.install_extra` / `_run_install_extra` (un extra, état `download`, sans « Arrêter »), `_extra_missing`, `_install_offer`.
- `AppSession.download_all` / `_run_download_all` et `session/download_batch.py` : file des modèles, licences exclues, espace disque, arrêt.
- `DiagnosticSession.first_launch()` : consommé une seule fois par `cli.py`, qui ouvre alors le Diagnostic.

## Comportement
1. **Inventaire** `GET /api/setup` : extras manquants (nom, Mo), modèles à prendre (nom, taille), exclus avec leur raison (licence à accepter, rôle servi par le cloud…), total des extras et des modèles, espace libre. Aucun appel réseau, aucun chargement.
2. **Écran** : s'ouvre au premier lancement s'il manque quelque chose et qu'aucun choix n'a été enregistré. « Tout installer (n Go) » ou « Plus tard » ; la source des téléchargements est dite avant le clic. Il ne bloque pas l'application et ne vole pas le focus d'un tour en cours.
3. **Choix gardé** : clé `setup_seen` dans `settings.json`, écrite par l'applicateur unique au clic sur l'un des deux boutons ou à la fermeture, jamais au simple affichage. Réglages illisibles : l'écran peut revenir, le fichier n'est pas réécrit. Un poste déjà utilisé avant cette version (`diagnostic_shown` présent, `setup_seen` absent) : pas d'écran automatique, un simple accès depuis Modèles.
4. **Accès permanent** : bouton « Tout installer » dans l'onglet Modèles, même écran.
5. **Exécution** `POST /api/intentions/install_all` : un seul travail, état `download` du début à la fin. Extras d'abord, un `uv sync` par extra (un échec n'arrête pas les autres, et l'environnement reste cohérent après chacun) ; `run_install` accepte une liste, `install_extra` garde son comportement. Puis l'inventaire des modèles est **recalculé** (un extra posé en débloque) et la file existante continue.
6. **Progression** : « Composant 2 sur 4 : … » puis « Modèle 3 sur 7 : … », annoncée au lecteur d'écran par étape, pas à chaque pourcentage ; relue après rechargement de la page.
7. **Arrêter** : pendant un extra, l'arrêt prend effet après cet extra (le bouton le dit) ; pendant un modèle, tout de suite, `.part` conservé.
8. **Bilan** : installés, échoués avec leur cause (sortie déjà nettoyée par `safe_output`), exclus, redémarrage nécessaire s'il y a lieu, et « Réessayer » pour ce qui manque encore.

## Règles
- Jamais de requête sans clic. Modèle à licence (`gated`) : jamais dans la file, signalé avec le lien vers sa carte. Aucun jeton lu.
- Pas assez de place pour tout : refus avant le premier octet, avec besoin et espace libre (extras compris).
- Un seul travail à la fois : hors `idle`, refus avec sa raison, comme aujourd'hui.
- Noms d'extras hors de `EXTRAS_MB` : `KeyError` avant tout lancement. Routes protégées par le contrôle d'origine existant.
- Modèle de conversation : l'application ne sait pas le télécharger s'il n'a pas de cible `download_model` ; absent, l'écran le signale et renvoie au moyen existant, sans promettre de l'installer.
- `uv` introuvable ou environnement en lecture seule : échec écrit par extra, les modèles suivent quand même.
- Fermeture de HarnessLab : `InstallStopped`, marqueur gardé, comme `install_extra`.

## Tests
Inventaire (rien ne manque, tout manque, licence exclue, cloud) ; ordre extras puis modèles et recalcul ; échec d'un extra au milieu ; disque plein ; arrêt dans chaque phase ; fermeture ; seconde demande refusée ; `setup_seen` (deux boutons, fermeture, poste ancien, fichier illisible) ; aucune requête avant le clic ; origine refusée. E2E : écran, « Plus tard », progression, bilan avec échec, accès depuis Modèles, 390 px, clavier, trois langues. `uv` et le réseau toujours simulés.
