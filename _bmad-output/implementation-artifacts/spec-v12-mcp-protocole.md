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

Aucun : les deux reports de la première livraison (fiche RAG, libellé du journal) sont corrigés en revue.

## Vérifications

- E2E `mcp_protocole` (nouveau, par de vrais clics), `mcp_fenetres`, `mcp_lab`, `mcp_lab_page`, `mcp_sans_coupure` : 168 réussies, 0 en échec.
- E2E `mcp_lazy`, `mcp_full`, `mcp_attach` : 109 réussies, 0 en échec.
- Captures regardées : clair en projection, sombre, 390 px, « Les échanges » en stateless (avant le changement du titre de phase).

## Revue

### Passe 1 (2027-01-01, SHA revu abb85547, CI verte)

- Important, medium, second avis, corrigé : « poignée de main » restait dans la fiche RAG (`rag_sheets.yaml`, fr ; en et de disaient déjà « handshake »).
- Important, medium, second avis, corrigé : libellé périmé dans `docs/guide.md`.
- Important, medium, second avis, corrigé : « chargement paresseux MCP » et « verzögertes Laden (MCP) » dans « Non repris par le cas ».
- Important, medium, second avis, corrigé : glossaire aligné, « Lazy loading (chargement à la demande) », en et de compris ; l'ancien mot reste dans la définition (fr, de), donc trouvable.
- Important, medium, second avis, corrigé : le journal disait « handshake terminé » même en stateless ou après un échec ; il dit « tentative de connexion terminée », en trois langues, avec un test.
- Nit, low, revue, corrigé : titre replié de la fiche de la brique MCP (« documentation complète ou à la demande »), terme anglais d'abord.
- Nit, low, revue, corrigé : en allemand, à 1366 × 768, le volet « Se connecter » défilait de 10 px (message de connexion fermée affiché) ; texte gris raccourci, contrôle ajouté à l'E2E (en et de, 1366 px, projection sombre, 390 px).
- Nit, low, second avis, rejeté : hauteur des cartes à 390 px, captures relues en de : rien de coupé ni de superposé.
- Complexité : 0 constat.
