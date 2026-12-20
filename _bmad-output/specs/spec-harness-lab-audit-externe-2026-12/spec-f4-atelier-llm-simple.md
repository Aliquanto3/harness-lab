---
title: F4 - Atelier LLM plus simple
status: review
lot: F
story: F4
date: 2026-12-20
---

# F4 - Atelier LLM plus simple (L-01, L-02)

Story de `stories.yaml` (F4), sans fiche à part. Critères retenus : une réponse courte (deux ou trois phrases) à chaque « question que vous vous posez » (L-01) ; titres des étapes en français (Entrée, Transformation, Sortie) ; mode « essentiel » avec la température seule ; accord « 1 autre candidat » (L-02).

## Revue

### Passe 1 (2026-12-20, SHA revu e2dc9daa, CI absente : branche non poussée avant la revue, CI sur PR)
Base à jour (origin/main = d196d3ea, C5) : aucun rebase nécessaire.
- Important · high · second avis 1 et revue (décision de l'orchestrateur) · corrigé : la bascule « Essentiel / Complet » était un `tablist` (`role="tab"`, `tabIndex` -1 sur l'onglet non choisi) sans flèches clavier : « Complet » restait inatteignable au clavier. Remplacée par un groupe de deux boutons-bascule `aria-pressed` (gabarit `.llm-button-secondary` de C5), tous deux atteints par Tab ; état pressé ajouté au gabarit commun de `pages.css` (fond doux, liseré primaire, jamais d'aplat bleu). E2E `llm_screen` : Tab puis Entrée sur « Complet ».
- Important · medium · second avis 3 · corrigé : même cause (sémantique d'onglet pour une bascule qui ne change pas de panneau), traité avec le constat 1.
- Important · medium · second avis 2 · corrigé : en Essentiel, top-k, top-p et min-p cachés agissaient encore (envoyés à la génération, au pas et à l'exemple), et le Tirage pouvait écrire « écarté (top-p) » pour un réglage invisible. Écart à la décision : les valeurs par défaut du harnais (top-k 20, top-p 0,8) ne sont pas neutres et écartent des candidats (vérifié : `dropped_by` nomme top-p avec `DEFAULT_SAMPLING`) ; en Essentiel, ces trois réglages partent donc à leur valeur neutre (top-k 0, top-p 1, min-p 0, `SAMPLING_NEUTRAL` de `llm.js`), et les valeurs choisies en Complet reviennent au retour. Note de l'écran réécrite (fr, en, de). Tests : `test_essential_mode_hides_no_setting_that_acts` (lit la constante de `llm.js`, 150 distributions aléatoires, aucun écarté) et E2E `llm_loop` (Essentiel : aucun écarté ; Complet : top-p 0,6 revient et écarte).
- Nit · low · second avis 4 · corrigé : « La probabilité du modèle reste la même » devient « Le modèle calcule les mêmes scores ; la température change la façon d'en tirer les chances » (fr, en, de).
- Nit · low · second avis 5 · corrigé : « À température 0, la réponse ne change pas » nuancé (modèle local ; un fournisseur cloud ne le garantit pas).
- Nit · low · second avis 6 · corrigé : test renommé `test_stage_titles_are_written_in_the_page_language` ; l'assertion affaiblie de `test_the_three_stages_texts_are_valid` refuse de nouveau « INPUT ».
- Nit · low · second avis 7 · corrigé : l'E2E « Essentiel par défaut » efface `harness_lab.llm.view` et recharge avant l'assertion.
- Important · medium · revue (E2E `llm_loop`) · corrigé : la story n'avait pas réaligné l'E2E sur le nouveau texte (« dont 1 ajouté par l'OUTPUT » attendu, « par la Sortie » affiché), et la bascule placée au-dessus des réglages faisait déborder l'étape Sortie à 1366 × 768 (792 px, contre 760 sur main). La bascule passe sur la ligne du titre « Tirage », la note vide est masquée : 768 px, sous la limite (marge nulle, à surveiller si la partie Tirage grandit encore).
- Pre-existing · low · revue (E2E `llm_loop`) · reporté : « cloud A, exemple : chaque étape tient dans l'écran à 1366 × 768 » échoue déjà sur main (Sortie à 783 px) ; 791 px avec la ligne de titre de F4. À traiter avec la mise en page de l'étape Sortie (exemple cloud et sa note).
- Complexité : 0 constat (listes de questions et de réglages de taille fixe).
