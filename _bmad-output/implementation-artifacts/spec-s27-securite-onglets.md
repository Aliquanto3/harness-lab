---
story: S27
title: 'Sécurité : cinq sous-onglets'
type: 'feature'
created: '2026-12-29'
status: review
---

# S27 : la page Sécurité en sous-onglets

Source : S27 de `_bmad-output/specs/spec-harness-lab-retours-2026-12-29/stories.yaml`.

## Rangement (page de la 2.8.0 → onglet)

| Partie | Onglet |
|---|---|
| Bloc « à remplir » et son bouton | `#agent` : une ligne (`#sec-fill`), et le bouton du premier scénario ; plus rien de grisé |
| Cartes-questions, trio létal | `#agent` |
| Chemin d'un message | `#controls` : une étape choisie montre son réglage dans `#sec-step` |
| Matrice, ses filtres, sa légende, « Régler dans MCP » | `#controls`, étape « Règle de l'outil » |
| Contrôles actifs (8 lignes) | `#controls` |
| Journal, filtres, CSV | `#journal` |
| Repères (AI Act, OWASP), 12 limites | `#limits` |
| Titre, légende « Ce qui se clique » | hors onglets, toujours visibles |

Textes retirés : « Rien à montrer pour l'instant » (les cartes montrent leur 0), « Lancer ce scénario » (devenu « Ouvrir dans Harnais ») et deux libellés de lien des étapes. Les phrases passées dans « À faire / À retenir » ne sont plus répétées dessous.

## Décisions

- Adresses : `setTab` écrit `#<onglet>`. `goTo(<id>)` ouvre l'onglet, puis l'étape, avant de défiler. Toute ancre d'une section (`#h-sec-journal`…) ouvre son onglet. Une ancre inconnue laisse l'onglet affiché.
- « Journal de sécurité » du bouton Activité mène à `/security#journal` sur les six pages.
- `scenario_results` gagne `module_number`, `module_text` (rang et titre du module dans `program`) et, par règle, `reason_text` (raison du dernier blocage, celle du journal).
- `held` (`scenario_results`) : un envoi que seule la démonstration a retenu. La ligne dit alors qu'en vrai il serait parti, qu'il y ait eu un blocage ou non. Sans envoi retenu, elle n'en dit rien.
- Résultats relus au retour (`focus`, `pageshow`, `visibilitychange`) ; seule la dernière réponse est affichée.

## Écarts à la maquette

- « À retenir » de l'onglet 1 ajoute « et votre refus » : le scénario 1 est arrêté par H1 et par l'utilisateur.
- « À faire » du journal cite « Bloqué » et « Refusé » : H1 bloque, l'utilisateur refuse.

## Points d'accroche

- S28 : retirer `hidden` de `#sec-tab-rag`, remplir `#sec-panel-rag` ; numéros, flèches et `#rag` suivent. Nom de l'onglet : `security.tabs.rag`. Encadré : `fillTaskBox` dans `setupTabs`. À réaligner : `test_the_rag_tab_waits_hidden_and_the_others_follow_the_addresses`, l'E2E `_security_tabs`.
- S29 : `renderLandmarks` et `renderLimits`, dans `#sec-panel-limits` (`#sec-landmarks`, puis `#sec-limits`).

## Revue

### Passe 1 (2026-12-29, SHA revu 70bc4099, CI rouge sur 0666f777, corrigée dans la passe ; suivie par l'orchestrateur)

- Important, high, second avis, corrigé : la phrase « c'est la démonstration qui l'a retenu » était déduite des règles (aucun `deny`), donc affichée après un blocage par un garde-fou ou H1 sans envoi, et cachée quand un refus et un envoi retenu coexistaient. `scenario_results` donne maintenant `held`, noté par `_hold_network` quand la démonstration seule retient un envoi ; la page n'affiche la phrase que sur ce fait, bloqué ou non par ailleurs.
- Important, medium, reviewer, corrigé : la retenue passait avant les vrais refus. Un outil MCP public que la politique refuse, ou une adresse hors de la liste de `fetch_page`, étaient dits « en vrai, la requête serait partie ». La politique MCP (une ligne `deny`) et le contrôle de l'adresse passent désormais avant la retenue ; rien ne sort davantage.
- Important, medium, CI, corrigé : `test_every_tab_named_by_a_text_is_in_the_bar` ne connaissait que la barre du RAG. Chaque texte est vérifié contre la barre de sa page ; un onglet inconnu ou caché échoue.
- Nit, low, second avis, corrigé : le sous-titre dit « Chaque bouton lance son scénario. » Le libellé de la maquette ne change pas.
- Nit, low, second avis, corrigé : plus de numéro d'onglet dans `docs/securite.md` ; les E2E lisent le numéro dans la barre. S28 n'a plus qu'à ajouter l'onglet 2 à l'ordre attendu de `_security_tabs`.
- Pre-existing, low, noté : en projection, le libellé des lignes à déplier (`.sec-row-head`) garde sa petite taille.
- Pre-existing, low, noté : une adresse refusée par `fetch_page` n'a pas de ligne au journal ; le scénario reste « joué, rien bloqué ».
- Pre-existing, low, noté : `test_public_server_discovery_is_traced_and_weighs_in_the_gauge` échoue sur ce poste (course à la connexion), aussi sans ces correctifs ; il passe en CI.
- Inventaire : chaque partie de la 2.8.0 existe une fois ; quatre textes retirés (`fill.launch`, `fill.nothing`, `path.rule.go`, `path.journal.go`), remplacés par les boutons et les liens d'onglet. Mêmes clés en, de.
- Complexité : 0 constat (`held` : un ensemble d'au plus un élément par scénario).
