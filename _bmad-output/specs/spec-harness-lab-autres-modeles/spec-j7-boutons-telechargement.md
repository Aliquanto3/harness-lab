# J7 : boutons de téléchargement alignés sur l'onglet « Autres modèles »

Story J7 de `stories.yaml` (même dossier) ; contrats partagés dans `SPEC.md` (D4, AM-7).
Branche `feat/j7-boutons-telechargement-alignes`.

## Revue

### Passe 1 (2026-12-21, SHA revu 5bfae659, CI absente)

Branche rebasée sur `origin/main` (203aea1d, 8 commits d'écart : Q14, K11, K7, K3, K4, Q13, P6, Q7) ;
un conflit simple dans `rag.css` (règles K11 et J7 gardées toutes deux). 2 commits avant et après,
aucun abandonné. Branche jamais poussée : pas de run de CI pour ce SHA, jugée sur les tests locaux.

- **Important**, medium, second avis n° 1 : un téléchargement d'un autre modèle lancé depuis
  l'onglet affichait sur la carte RAG la progression et « Arrêter » (qui aurait arrêté le
  téléchargement de l'onglet), sans « Télécharger » grisé avec sa raison, contrairement au critère.
  Corrigé : `session_state` porte `download_target` (champ facultatif ajouté à
  `SessionStatePayload`) ; la carte RAG garde « Arrêter » pour son propre modèle (ou celui de la
  sous-option Reranking) et montre sinon « Télécharger » grisé avec la progression comme raison.
- **Important**, medium, second avis n° 2 : l'échec ou l'arrêt du téléchargement de la toxicité
  (événement sous `brick` guardrails, `component` guardrails.toxicity) n'était dit nulle part sur la
  carte Garde-fous. Corrigé : `store.toxicityNotice`, ligne rouge (échec) ou neutre (arrêt) au-dessus
  de « Télécharger », effacée au téléchargement suivant ; test de l'événement d'échec ajouté.
- **Important**, medium, revue : la carte Garde-fous ne passait jamais en `loading` pendant le
  téléchargement de la toxicité (aucun `bricks_changed` au départ, seulement à la fin) ; le test
  de l'implémenteur forçait `session.state` pour le simuler. Corrigé : `download_model` émet les
  cartes au départ d'une cible `guardrail:<id>` ; test remplacé par un vrai téléchargement sur un
  Hub simulé (`httpx.MockTransport`) qui échoue sans le correctif.
- **Important**, medium, second avis n° 3 : nom accessible « Voir {model} dans Autres modèles » ne
  contenant pas le texte visible (WCAG 2.5.3). Corrigé : « Voir dans Autres modèles : {model} »
  (fr, en, de). Le libellé de la brique (« RAG ») reste le nom donné : il désigne le modèle de la
  brique, sans ambiguïté sur la carte.
- **Important**, medium, second avis n° 8 : clause E2E `"?cible=" not in …replace(…)` toujours
  vraie. Corrigé : vérifie que la carte visée a le focus.
- **Important**, medium, second avis n° 9 : partiellement retenu. `label_text` de la toxicité
  désormais vérifié en dur (« Télécharger (139 Mo) ») ; la cible postée est celle de la carte, et
  le clic suit `guardrail:<id>` jusqu'au bout dans le nouveau test. Un E2E du clic toxicité est
  impossible sur la pile E2E (extra `guardrails` absent : la carte montre l'installation de
  l'extra) : reporté, à rejouer par Anaël avec l'extra (ouvrir le Harnais, carte Garde-fous,
  « Télécharger (139 Mo) » sur Toxicité, vérifier progression, « Arrêter » et le lien).
  security_page, rag_rerank et rag_lab ne citent aucun texte touché : rejoués, pas de réalignement.
- **Nit**, low, second avis n° 4 : `drawCard` réécrivait `className` et effaçait `is-aimed` au
  premier redessin. Corrigé (`card.aimed` gardé).
- **Nit**, low, second avis n° 6 : le lien disparaissait de la carte RAG pendant son
  téléchargement. Corrigé (lien gardé à côté de « Arrêter ») ; contrôle E2E ajouté dans `rag`.
- **Nit**, low, second avis n° 5 : `?cible=` inconnu, carte absente : l'onglet s'ouvre normalement
  sans repère. Rejeté : les liens ne viennent que de cibles déclarées ; ouvrir l'onglet est le bon
  repli.
- **Nit**, low, second avis n° 7 : « Télécharger » de la toxicité grisé par `aria-disabled` seul.
  Rejeté : `reasons.js` (D1) avale en capture le clic sur tout `[data-d1][aria-disabled="true"]` ;
  aucun POST ne part.
- **Nit**, low, second avis n° 10 : test qui écrivait `state` et `_downloading_target`. Corrigé
  (voir le troisième constat). `_guardrails_missing = None` reste, motif déjà employé par les tests
  J2 et story 13 pour simuler l'extra installé.
- **Nit**, low, revue : `GuardrailCard` ne déclarait pas `download` ni `download_target`.
  Corrigé (champs facultatifs, contrat élargi sans renommage).
- Complexité : 0 constat (aucune structure qui grossit parcourue à chaque événement).

Tests après correctifs : ciblés (`test_guardrails_install`, `test_other_models`, `test_web_app`,
`test_ui_texts`, `test_i18n`, `test_backend_messages`, `test_text_accuracy`, `test_guardrail_models`,
`test_rag_download`, garde-fous textes) 6965 passés ; contrôle rapide vert. E2E sous verrou :
`rag` seul, `other_models diagnostic security_page` (86/0) et `c1_tous_scenarios` (650/0) verts ;
`rag` joué après `other_models` dans la même pile échoue, défaut connu sur main, non imputable à J7.
Captures restaurées. Le passage de la carte RAG à « Télécharger » grisé pendant le téléchargement
d'un autre modèle n'a pas d'E2E (la pile n'en sert qu'un) : à rejouer par Anaël (onglet « Autres
modèles », lancer un autre modèle, ouvrir le Harnais, vérifier le bouton grisé et la progression).

### Passe 2 (2026-12-21, SHA revu 28e4c2f5, CI absente)

Rebase sur origin/main sans conflit (3 commits de la story conservés, aucun marqueur). Relecture
ciblée des correctifs de passe 1 : `download_target` facultatif dans l'état de séance, carte RAG
grisée pendant le téléchargement d'un autre modèle (« Arrêter » gardé pour le sien et le Reranking),
échec ou arrêt de la toxicité dits sur la carte Garde-fous, état `loading` émis au départ, nom
accessible « Voir dans Autres modèles : {model} » (fr, en, de), E2E du focus de la carte visée,
téléchargement sur Hub simulé (`test_net_guard` vert).
- Aucun constat nouveau.

Tests : lot ciblé demandé 6770 passés ; contrôle rapide vert ; E2E sous verrou `rag` (57/0) et
`other_models diagnostic security_page` (86/0) verts ; captures restaurées. `c1_tous_scenarios` non
rejoué (aucun conflit dans app.js ni other-models.js).
