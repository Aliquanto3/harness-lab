---
title: 'L4 : sous-agent sur un autre modèle (tiroir, avertissement, Orchestration)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

L'écran de L3 : choisir le modèle du sous-agent dans le tiroir de la brique, confirmer l'avertissement cloud, lire dans Orchestration, Contexte LLM et le schéma quel modèle a travaillé et ce qui est parti. Fiche L4 de `spec-harness-lab-v2-agents`, réalignement compris. Un seul code serveur, demandé par l'orchestrateur : la raison `back_to_same` nomme le modèle mis de côté et dit qu'il reviendra.

## Comportement

| Point | Règle |
|---|---|
| Sélecteur | `static/targets.js` (`renderTargetPicker`, `confirmCloudTarget`), réutilisable par L6 et M2 : le menu de `model-menu.js` paramétré (préfixe d'ids, mots, lignes listées). Les indisponibles restent listés, grisés, raison écrite, atteints par les flèches ; le bouton fermé entre deux tours par `setUnavailable` |
| Choix | `POST subagent_model {confirmed: false}` ; sur 409 `unconfirmed`, l'avertissement cloud, dont le point « ce qui part » est celui du sous-agent (texte de la tâche compris) ; « Utiliser ce modèle » renvoie `confirmed: true`. Autres refus : `detail` écrit sous le sélecteur. Rien n'est tenu côté page : la cible, les raisons et `note_text` viennent de la brique |
| Cible en défaut | `note_text`, puis « la délégation échoue et le sous-agent n'envoie rien » |
| Ligne | Rien si « même modèle » ; sinon le nom, et « Sort du poste » si cloud |
| Chargement | `model_load_*` de `brick = subagent` : nommés « Sous-agent » dans la barre du haut (« Arrêter » reste), ignorés par la page LLM |
| Orchestration (`static/subagent-where.js`) | Modèle du sous-agent ; s'il diffère, tokens restés ou partis, par fournisseur. Les appels du sous-agent et la phrase sous le schéma suivent son modèle |
| Contexte LLM, schéma | Modèle du sous-agent nommé ; son nom sous son robot, dessiné là où ce modèle tourne (poste, ou son propre fournisseur) |

## Écart

La fiche cite `setUnavailable` pour les options ; le réalignement demande le clavier du menu de modèle, où une ligne grisée porte `aria-disabled` et sa raison. `setUnavailable` sert au bouton.

## Contrats serveur de L3, réglés en revue

- `AppSession._last_load` écarte déjà le chargement du sous-agent (L3, `test_the_llm_page_keeps_the_main_models_load`) : rien à faire.
- `_note_load_outcome` ne retient plus le refus `no_tools` propre au sous-agent.

## Tests

E2E `subagent_model` (nouveau), `subagent` réaligné, `model_switch` et `model_menu` rejoués ; `tests/test_subagent_target.py` pour la raison.

## Revue

### Passe 1 (2027-01-02, SHA revu 4c755f2a, CI verte)

- Important · medium · second avis 1 · corrigé : le chargement du sous-agent effaçait l'issue du modèle principal dans la barre du haut. Les deux sont gardées à part et affichées à la suite. E2E : chargement du modèle principal arrêté, puis modèle local du sous-agent rechargé.
- Important · medium · second avis 2 · corrigé : « La tâche est partie » n'est dit que si le modèle a répondu ; sans réponse, « la tâche a pu partir quand même » ; sans appel commencé (clé retirée, plafond de dépense, compté dans `calls`), « il n'a rien envoyé ». « Rien n'est parti vers X » était faux quand l'agent principal est chez le même fournisseur. Un test par cas, dans les deux sens.
- Important · medium · revue · corrigé : le schéma dessinait le robot du sous-agent à côté de celui du modèle principal, donc en zone Réseau pour un modèle local, et chez le mauvais fournisseur pour un autre modèle cloud. Chaque robot est où son modèle tourne. E2E : zone, fournisseur, aucun recouvrement de plus à 1600 et 1280 px.
- Nit · low · contrat L3 · corrigé : un refus `no_tools` du sous-agent ne s'affiche plus comme un échec sur la page Modèles. Un test.
- Nit · low · contrat L3 · rejeté : `_last_load` exclut déjà le sous-agent, avec son test.
- Nit · low · second avis 3 · corrigé : sous-agent local arrêté, la phrase dit ce qui n'est pas envoyé (ce qu'il a lu), plus « aucun résultat ».
- Nit · low · second avis 4 · corrigé : modèle ou avertissement absent de la liste, le message est sous le sélecteur ; la liste est relue d'abord. E2E.
- Nit · low · second avis 5 · corrigé : un second clic pendant la demande n'envoie rien. E2E.
- Nit · low · second avis 6 · corrigé en partie : jamais de chemin (nom du fichier) ; un modèle Ollama absent de la liste perdait la fin de son nom (« qwen2.5:3b » devenait « qwen2 »). Un test.
- Nit · low · second avis 7 · rejeté : le menu prend son identifiant en paramètre ; la valeur par défaut `model-menu` est vérifiée, et l'E2E `model_menu` joue la fermeture.
- Nit · low · second avis 8 · corrigé : la page LLM doit afficher un chargement, inchangé après celui du sous-agent.
- Nit · low · revue · corrigé : l'E2E du sous-agent local réussissait sur une délégation en échec (contexte dépassé, le faux serveur compte un token par octet). Il lit un fichier court et exige `completed`.
- Nit · low · revue · corrigé : la réponse au dernier choix restait sous le sélecteur après un changement du modèle principal.
- Pre-existing · medium · revue de J10, demandé par l'orchestrateur · corrigé ici : avec un embedding cloud, la ligne de la brique RAG ne disait pas « Sort du poste », tiroir fermé. Signal : `index_notes`, non vide pour un embedding cloud seulement, relance comprise. E2E : cloud, brique éteinte, relance, embedding local.
- Pre-existing · low · revue · noté : à 1280 px, la colonne Skills du schéma dépasse la frontière du poste, avec ou sans cette story ; à 390 px, le schéma est illisible.
- Vérifié sans défaut : principal × sous-agent (local, cloud, même fournisseur), rien avant « Utiliser ce modèle », focus, choix mis de côté, page rechargée, menu du modèle principal, 390 px et 1280 × 720 clair, 1366 et 390 px sombre. Anglais et allemand : textes vérifiés par les tests, écran non joué.
- Complexité : 0 constat.
- Proposé pour REVIEW.md : « Élément du schéma dont le modèle ou l'hébergement change : il est dessiné dans la zone où il tourne (poste ou réseau) et chez son fournisseur. »
