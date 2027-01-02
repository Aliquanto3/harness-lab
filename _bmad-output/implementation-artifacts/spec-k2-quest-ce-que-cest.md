---
title: 'K2 : « Qu''est-ce que c''est ? » sur les libellés techniques'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

Story : `_bmad-output/specs/spec-harness-lab-idees-reserve-2026-12/stories.yaml`, K2. Liste des 12 libellés validée par Anaël le 2027-01-02.

## Ce qui change

| Point | Choix |
|---|---|
| Liste | `content/glossary_labels.yaml` (clé `data-i18n` → terme), sans texte, servie par `/api/glossary` (`labels`) |
| « ? » | `.label-help`, 18 px (cible 32 px), caractère dessiné en CSS ; nom `common.glossary.what` |
| Placement | à côté d'un titre (`.label-help-row`), dans un `th` ou une `legend` (nom de l'hôte redit par `aria-label`) |
| En-tête de volet | écart et marge latérale réduits à 4 px quand il porte un « ? » : aucune hauteur de plus |

## Reports

- Jauge, bilan « Dépense », pages RAG et LLM : hors liste (acceptés par Anaël).
- Volets étroits déjà débordants sur `main` (390 px, projection « 4 volets ») : le « ? » ajoute au plus 8 px ; le débordement d'origine reste.

## Revue

### Passe 1 (2027-01-02, SHA revu 1a2a0d51, CI verte)

| Constat | Étiquette | Source | Suite |
|---|---|---|---|
| `load_labels()` hors du `try` : liste absente ou invalide, 500 et plus de glossaire | Important, medium | second avis 1 | corrigé : termes servis, `labels` vide, avertissement journalisé ; test paramétré (absent, YAML cassé, mauvaise forme) |
| Glossaire arrivé après « Aller au contenu » ou une carte de Sécurité : le titre déplacé perd le focus (rendu à `body`) | Important, medium | revue | corrigé (`glossary.js`) ; E2E avec réponse retenue, en échec sans le correctif |
| Volet Orchestration étroit (390 px ; 600 et 800 px aussi en allemand) : la cible du « ? » couvre 82 % du bouton ⛶ | Important, medium | revue | corrigé (`.pane-actions` au-dessus) ; E2E à 390 px dans les trois langues, en échec sans le correctif |
| « ? » 8 px trop haut à côté de « Contrôles actifs », entre deux lignes d'un titre long | Nit, low | revue | corrigé : aligné sur la ligne du titre |
| Un test K2 passe sans le code (présence des clés dans les pages) | Nit, low | second avis 6 | corrigé : lit `load_labels()` |
| `get_by_role("cell")` sur un `th` | rejeté | second avis 2 | Playwright 1.56 le classe « cell », Edge l'expose en « columnheader » ; sans l'`aria-label`, le compte tombe à 0 : le contrôle échoue bien |
| Libellés d'un bloc inséré après coup | Nit, low | second avis 3 | rejeté : aucun cas, les douze libellés sont dans le HTML |
| « ? » posés après la réponse de l'API | Nit, low | second avis 4 | accepté : le titre d'un volet bouge de 8 px une fois ; la perte de focus, elle, est corrigée |
| Titre long qui pousse le « ? » hors du volet | Pre-existing, low | second avis 5 | reporté : à 390 px, les volets de 38 px coupent déjà titre et boutons sur `main` ; le « ? » reste atteint au clavier |

Complexité : 0 constat. « Filtre journal sans résultat » (`security_page`, vu une fois en échec) : non reproduit ; K2 n'écrit rien dans le journal de sécurité et ne touche pas cet onglet.

Proposé pour REVIEW.md : « Élément déplacé ou enveloppé par un script après une réponse : le focus qu'il portait est gardé (E2E avec la réponse retenue) ; une cible élargie (`::before`) ne couvre aucun bouton voisin à 390 px. »
