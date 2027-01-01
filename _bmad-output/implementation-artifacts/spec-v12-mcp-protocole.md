---
title: 'V12 : MCP, choix du protocole'
type: 'feature'
created: '2027-01-01'
status: 'review'
---

Source : section V12 de `_bmad-output/specs/spec-harness-lab-retours-2027-01-01/SPEC.md` (décision D3).

## Sort de chaque critère

| Critère | Sort |
|---|---|
| « Stateless (2026-07-28) » et « Handshake (avant) » | `g8_revision.*_label_text`, en fr, en (before), de (vorher) |
| Texte gris avant tout clic | `g8_revision.choose_text`, sous les deux boutons |
| Message « prochaine connexion » (U12) gardé | inchangé, vérifié par E2E |
| Autres textes de la page aux mêmes mots | `mcp_lab.yaml`, titres et descriptions de l'atelier dans `ui.yaml` et les pages, guide |
| « Lazy loading (chargement à la demande) » | `mcp.yaml`, `ui.yaml`, `quiz.yaml`, fiche de la brique, en et de |

## Choix

- La phase d'ouverture de « Les échanges » s'intitule « Stateless · serveur » sans handshake (« Handshake · serveur » sinon, y compris après repli) : sans cela, le titre contredisait le choix.
- Pour que le volet « Se connecter » tienne sans défilement à 1366 × 768 (S32) : cartes des serveurs un peu moins hautes, les deux boutons « ? » côte à côte.

## Reports

- `content/rag_sheets.yaml` (page RAG) dit encore « poignée de main ».
- Le libellé du journal `mcp_lab_connect_ended` dit « handshake terminé », quelle que soit la révision.

## Vérifications

- E2E `mcp_protocole` (nouveau, par de vrais clics), `mcp_fenetres`, `mcp_lab`, `mcp_lab_page`, `mcp_sans_coupure` : 168 réussies, 0 en échec.
- E2E `mcp_lazy`, `mcp_full`, `mcp_attach` : 109 réussies, 0 en échec.
- Captures regardées : clair en projection, sombre, 390 px, « Les échanges » en stateless (avant le changement du titre de phase).
