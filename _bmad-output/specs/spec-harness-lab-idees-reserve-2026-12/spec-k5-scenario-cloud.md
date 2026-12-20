---
title: K5 - Scénario qui demande un modèle cloud
status: review
lot: K
story: K5
date: 2026-12-21
---

# K5 - Scénario qui demande un modèle cloud

Story : entrée `K5` de `stories.yaml` ; contrat « scénario qui demande un modèle cloud » de `SPEC.md`.

## Revue

### Passe 1 (2026-12-21, SHA revu c2d91fd3, CI absente)
- Important · medium · second avis · corrigé : le test du critère « disparaît après le chargement d'un modèle cloud avec prix » posait `session._cloud` à la main ; il passe désormais par `switch_model` (`_install_cloud`, puis la relecture `refresh` de fin de chargement) avec un adaptateur cloud factice, sans réseau : `groq` (avec prix) vide l'entrée, `gemma` (sans prix) la fait revenir.
- Important · low · revue · corrigé : le titre de l'encadré disait « Brique(s) du scénario indisponible(s) avec ce modèle » au-dessus de « Un modèle cloud avec prix », qui n'est pas une brique ; titre neutre « Indisponible(s) dans ce scénario avec ce modèle : » (fr, en, de), front inchangé.
- Nit · low · second avis · corrigé : « (offre gratuite) » retiré de la raison d'un modèle cloud sans prix déclaré (fr, en, de) ; elle dit seulement qu'il ne déclare pas de prix.
- Nit · low · second avis · corrigé : « Vous pouvez lire la consigne, puis passer au scénario suivant » retiré des raisons : K6 le met dans sa consigne (critère de K6) ; chaque raison finit par l'action qui la lève (« Pour le suivre, chargez un modèle cloud [avec prix]. »).
- Nit · low · second avis · corrigé : assertions par préfixe remplacées par l'entrée complète attendue (fr, en, de) ; l'assertion triviale sur le défaut du champ remplacée par une validation `cloud` acceptée, `gpu` refusée.
- Nit · low · second avis · corrigé : `self._cloud` lu deux fois hors verrou (même schéma que `_caps`, sans défaut observé) ; lu une fois, sous `_lock`.
- Écarté · info · second avis : aucun scénario ne déclare encore `model_need` (c'est K6) ; référence `app.js` décalée (`renderScenarioUnavailable` est vers la ligne 4311), sans effet.

### Passe 2 (2026-12-21, SHA revu 76b9f53a, CI absente)

- Important, high, coordinateur : le rebase sur 12314c1b a été commité avec des marqueurs de conflit dans `tests/test_scenarios.py` ; corrigé (QWEN3_TEMPLATE de N6 et tests K5 gardés), 526fb99d.
- Correctifs de la passe 1 vérifiés : test par `switch_model` et `_install_cloud` réels (adaptateur factice, sans réseau) ; `_cloud` lu sous `_lock` sans interblocage (`_emit_scenario` n'est jamais appelé verrou tenu) ; textes fr, en, de complets sans « offre gratuite » ; ancien titre de l'encadré cité nulle part dans tests, tools, docs, front (seuls des guides historiques de `_bmad-output`) : rien à corriger.
