---
title: C5 - Finitions et composants communs
status: review
lot: C
story: C5
date: 2026-12-20
---

# C5 - Finitions et composants communs (S-07, Mo-03, H-18, K-13)

Story de `stories.yaml` (C5), sans fiche à part. Critères retenus : boutons de la page Sécurité dans leurs cartes et cartes d'étapes de même hauteur (S-07) ; noms des cartes de Modèles jamais tronqués, grille stable, et CA9 de F12 tenu (16 cartes visibles sans défilement en vue compacte à 1600 × 900) (Mo-03) ; panneau des briques sans défilement horizontal et numéros de volets stables (H-18) ; un gabarit de bouton et un style d'onglets communs, un survol sur les boutons secondaires, styles en ligne de `security.html` et `diagnostic.html` sortis dans des feuilles, tailles de police de `llm.css` en jetons (K-13).

## Revue

### Passe 1 (2026-12-20, SHA revu 8dac9dbb, CI absente : branche non poussée avant la revue, CI sur PR)
Base à jour (origin/main = 96f2b31b) au moment de juger ; rebasée ensuite sur 0498d748 (F5, I15) sans conflit, tests ciblés et E2E `finitions_communes cloud_catalog diagnostic` rejoués (CA9 : 17 cartes visibles sur 17 avec la carte Scaleway).
- Important · medium · revue (décision de l'orchestrateur) · corrigé : CA9 relâché de 16 à 14 cartes dans l'E2E. Mesures à 1600 × 900 : avant la story, 16 cartes visibles, hauteurs 57-59 px, 6 noms coupés par « … » ; après le dev, 14 cartes, la carte à deux pastilles empilées (« Avertissement » et « Pour débuter ») passait à 72 px. Correctif : marge verticale de la carte compacte à 6 px et paire de pastilles serrée (interligne 1,15, écart 1 px) ; résultat : 16 cartes sur 16, hauteurs 53-55 px (66 px pour la carte à deux pastilles), bas de la dernière rangée à 882 px, aucun nom coupé. Seuil de l'E2E rendu à 16.
- Important · medium · second avis 1 et 3 · corrigé : le survol des boutons communs (primaire et secondaire) et des onglets s'appliquait aux boutons inertes (`aria-disabled`, D1), sa spécificité battant la règle `[data-d1][aria-disabled="true"]`. Les survols excluent désormais `:disabled` et `[aria-disabled="true"]`. Survol des secondaires gardé (K-13 : « pas de survol sur les boutons secondaires », MV-36 : « sur tout bouton actif », onglets compris). Test `test_no_hover_on_an_inert_button_or_tab`.
- Nit · low · revue · corrigé : le relief `translateY(-1px)` au survol des boutons de Sécurité (MV-32, cité par K-13) a été retiré ; le survol des secondaires reste, et ne s'applique pas non plus aux boutons inertes.
- Nit · low · second avis 4 · rejeté : `box-sizing: border-box` sur `.call-step` est nécessaire, `width: 100%` et `height: 100%` existaient déjà ; sans lui, les étapes statiques (`div`, en content-box) dépassaient leur case, au contraire des boutons, ce qui rendait les hauteurs inégales (S-07).
- Nit · low · second avis 5 · rejeté : tailles en `calc(jeton × ratio)` à quelques centièmes de pixel de l'ancienne valeur, et la projection les agrandit : voulu.
- Nit · low · second avis 6 · rejeté : `.tabs` globale, documentée dans pages.css, aucun conflit de nom dans les feuilles.
- Nit · low · second avis 7 · corrigé : `test_primary_buttons_are_neutral_and_secondary_ones_outlined` découpe les sélecteurs aux virgules de premier niveau et échoue si une autre feuille que pages.css redessine le fond, la couleur ou la bordure des boutons d'atelier (vérifié en ajoutant une surcharge à llm.css).
- Nit · low · orchestrateur · corrigé : l'E2E `llm_screen` attendait « violet » dans la légende des puces, alors que `content/llm_lab.yaml` dit « bleu, orange » depuis la charte 2.0.0 ; l'attente suit le contenu.
- Pre-existing · low · revue · reporté (I15) : l'E2E `cloud_catalog` CA1 attend six vrais fournisseurs, Scaleway (I15, #242) en fait sept ; échoue aussi sur main, hors de C5. Ajouter « Scaleway » à la liste `six` de `run_e2e.py`.
- Complexité : 0 constat (feuilles de style et tests, aucune structure qui grossit).
- Vérifié : contrôle rapide ; 932 tests ciblés (web, jetons, clavier, textes, langue, i18n, LLM, cartes de modèles, RAG) ; E2E `finitions_communes cloud_catalog llm_screen security_page diagnostic` (145/145) et `projection_pages linked_view` (114/114).

### Passe 2 (2026-12-20, SHA revu 3f5f0ae4, CI verte sur 420a1c86 avant rebase sur main)
- Aucun constat Important. CA9 (carte compacte 6 px, pastilles serrées, seuil 16), survol `:not(:disabled, [aria-disabled="true"])` sur boutons et onglets, test de gabarit (découpage des sélecteurs hors parenthèses, surcharge hors pages.css détectée) et E2E llm_screen « bleu, orange » : conformes, `finitions_communes` passe.
- Pre-existing, corrigé : E2E `cloud_catalog` CA1 attendait 6 vrais fournisseurs et 8 cartes ; Scaleway (I15) en fait 7 et 9. Liste et compte alignés (commit à part).
- Note : un `harness_error` « Modèle incompatible » (llama-cpp-python) est émis par la séance E2E ; sans lien avec C5.
