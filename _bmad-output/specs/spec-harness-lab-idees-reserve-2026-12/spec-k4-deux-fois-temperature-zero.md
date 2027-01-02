---
title: K4 - « Deux fois à température 0 » dans l'atelier LLM
status: review
lot: K
story: K4
date: 2026-12-21
---

# K4 - « Deux fois à température 0 » dans l'atelier LLM

Story : entrée `K4` de `stories.yaml` ; règle de B4 (HarnessLab ne vérifie pas le fournisseur) rappelée dans `SPEC.md`.

## Revue

### Passe 1 (2026-12-21, SHA revu 32971c2e, CI absente)
- Important · medium · second avis · corrigé : deux réponses sans texte (raisonnement seul, ou réserve de sortie atteinte pendant le raisonnement) donnaient « Identiques mot pour mot ». La séance rend désormais le verdict `no_text` (« Pas de verdict : aucune des deux réponses ne contient de texte à comparer… », fr, en, de) ; une seule réponse vide reste « Différentes à partir du mot 1 ». Test `test_twice_zero_two_answers_without_text_give_no_identical_verdict`.
- Important · medium · second avis · corrigé : un modèle cloud sans prix déclaré envoyait deux appels sans rien annoncer avant le clic. Choix, aligné sur l'existant : l'atelier n'a pas de mécanisme de consentement (la comparaison A/B et « Générer » partent sans annonce) et le plafond de séance (CAP-4, `session_cap_error`) ne compte que les appels avec prix, partout. Pas de nouveau mécanisme : avant le clic, la page dit « Deux appels au fournisseur. Ce modèle ne déclare pas de prix : HarnessLab ne chiffre pas leur coût et le plafond de dépense de la séance ne les compte pas. » (pas « payants » : dans HarnessLab, un modèle sans prix est affiché « 0 $, offre gratuite »). Avec prix, le plafond s'applique bien à chacun des deux appels : test `test_twice_zero_the_session_cap_refuses_b_once_a_reached_it` (A passe et atteint le plafond, B n'est pas envoyé, finit en erreur `max_session_usd`, aucun verdict).
- Important · medium · second avis · corrigé : le verdict s'affichait au-dessus des deux voies ; il est déplacé sous `#compare-lanes` (llm.html), et l'E2E `_lab_twice_zero` vérifie sa position sous les voies.
- Nit · low · second avis · corrigé : les réglages B ignorés sans le dire ; l'intro dit « avec les réglages de l'étape 3 et la température à 0 : les réglages B ci-dessus ne servent pas » (fr, en, de). Elle n'affirme plus non plus de cause à un écart (règle de B4 en cloud) : la cause n'est dite que dans le verdict local.
- Nit · low · second avis · corrigé : « tirages » / « draws » / « Ziehungen » remplacés par « générations » / « réponses » (et équivalents en, de).
- Nit · low · second avis · corrigé : tests ajoutés des verdicts en anglais et en allemand, de la note de coût en/de, et du plafond qui refuse B.
- Nit · low · revue · corrigé : le libellé « Verdict : » portait une espace avant les deux-points codée dans llm.js, fausse en anglais et en allemand ; la ponctuation passe dans le texte (`Verdict :`, `Verdict:`, `Urteil:`).
- Écarté · low · second avis (llm_live) : rien à réaligner, le scénario ne touche ni au bouton ni au verdict ; E2E `llm_live` rejoué.
