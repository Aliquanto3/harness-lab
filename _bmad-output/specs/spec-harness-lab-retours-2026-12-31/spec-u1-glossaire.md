---
title: "U1. Glossaire"
status: review
---

# U1. Glossaire

Demande : section U1 de `SPEC.md` et « Décisions de travail » (titres bilingues).

## Fait

- `content/glossary.yaml` et surcouches en, de : mêmes clés, sauf `demo` retirée et `top_p`, `min_p` ajoutées (71 entrées).
- Titres de la liste du SPEC. Règle appliquée aussi à `harness`, `reranking`, `guardrail`, `prompt_injection`, `replay` et `benchmark` ; « Fenêtre de contexte » inchangée.
- Anciens mots gardés pour la recherche : « démo » et « plongement » dans les définitions, les autres dans les titres.
- Citation `[[g:demo]]` retirée du scénario `eval_fail` (trois langues).
- `docs/modeles.md`, `tests/test_glossary.py` et E2E `glossary` et recherche du guide alignés.

## Reports

- Les libellés des cartes de la carte du harnais (`ui.yaml`, « guide », « capteur calculé ») restent en minuscules : ce ne sont pas des titres du glossaire (voir U13).

## Revue

### Passe 1 (2026-12-31, SHA revu 301a164c, CI verte)

- Nit, low (revue) : en anglais, chercher « LLM judge » (ancien titre, mot des textes de l'application) ne trouvait plus le terme. Corrigé : le mot est dans la définition.
- Nit, low (second avis 6) : le test des anciens mots ne couvrait que six mots français et ignorait les accents de `fold` (`glossary.js`). Corrigé : noms d'avant U1 dans les trois langues, même normalisation ; il échoue sans le correctif ci-dessus. L'E2E `glossary` passe par la vraie recherche.
- Nit, low (second avis 1) : « capacité » en minuscule après « Guide », « Capteur calculé » et « Capteur déduit » dans la légende de la carte. Reporté à U13, qui refait la carte ; la légende reste juste et lisible.
- Nit, low (second avis 2) : libellé de contrôle E2E de la carte en minuscules. Rejeté : le contrôle porte sur les clés, pas sur ce libellé.
- Nit, low (second avis 3) : « Top-p » et « Min-p » ne sont cités par aucun texte. Rejeté : la seule phrase candidate (`sampling.intro_text` de `llm_lab.yaml`) n'est affichée par aucune page ; un lien n'y servirait à rien.
- Nit, low (second avis 4) : « Harness », « Reranking », « Prompt-Injection » sans parenthèse en allemand. Rejeté : l'allemand de l'application n'emploie que ces mots, la règle ne demande deux noms que s'ils servent.
- Nit, low (second avis 5) : « Top-k » en cinq phrases. Rejeté : courtes, et le SPEC demande de distinguer les deux cas.
- Pre-existing, low : `sampling.intro_text` (trois langues) n'est affiché nulle part, donc son lien « top-k » non plus.
- Pre-existing, medium : à 390 px, la barre du haut passe sur trois lignes et couvre l'en-tête du glossaire (titre et « Fermer ») ; Échap le ferme. Cause : `top` de `.glossary-panel` calculé sur une barre d'une ligne (`pages.css`).
- Complexité : 0 constat. Écrans vus en français et en allemand, clair, sombre et projection, à 1600 et 390 px : fenêtre du glossaire et légende de la carte sans débordement. Les infobulles montrent la définition, pas le titre.
