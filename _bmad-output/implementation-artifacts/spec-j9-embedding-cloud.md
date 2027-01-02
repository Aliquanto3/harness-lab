---
title: 'J9 : embedding cloud pour la brique RAG'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

## Intention

La brique RAG peut vectoriser les extraits et la question chez un fournisseur cloud (AD-40), sans
jamais revenir au local ni envoyer un document réservé.

## Comportement

| Cas | Résultat |
|---|---|
| `[[cloud.embeddings]]` sans prix, fournisseur inconnu ou désactivé, id en double | entrée écartée au chargement, raison dans les contrôles de la page Modèles |
| « Rendre actif », « Reconstruire l'index », « Construire l'index » (tiroir) | avertissement cloud, focus sur « Annuler », à chaque choix et à chaque construction (décision 3 d'Anaël : « toute reconstruction la redemande »). `consent_id` lie la confirmation à ce qui est montré (modèle et sa déclaration, langue, empreinte des extraits) : sinon refus, rien ne part |
| Construction | lots de `batch_max_inputs`, clé et plafond vérifiés avant chaque lot, `record_spend` ; échec ou arrêt : l'index d'avant reste, et le tiroir dit ce que les lots déjà partis ont coûté |
| Fournisseur, adresse, modèle distant ou `passage_prefix` changé sous le même id | index à reconstruire (`IndexMeta.declaration`, vide pour un index local, jamais comparé) |
| Embedding cloud choisi puis écarté, désactivé ou retiré de la configuration | « Recherche indisponible », raison et renvoi à la page Modèles, jusqu'à un autre choix (`active_models.embedding_cloud` garde l'id choisi) |
| « Arrêter » pendant l'espacement avant la question | la question ne part pas, étape « arrêtée » |
| Document dont l'audience n'est pas exactement `all` | `rag/outbound.py::may_leave` refuse avant la mise en lots ; nombre gardé dans l'index, écrit dans le tiroir |
| Clé absente ou refusée (401, 403), plafond atteint, fournisseur désactivé | « Recherche indisponible », raison, aucun appel ; revient seule quand la cause cesse |
| Réseau, 429, 5xx | le tour continue sans extraits, avec la raison ; la question suivante réessaie |
| Atelier RAG | options grisées, « Réservé à la brique RAG dans cette version. » |
| `scripts/build_rag_index.py` | refuse un embedding cloud |

Entrées livrées, relues le 2027-01-02 sur les pages officielles (adresses dans `harness-lab.toml`) :
`mistral_embed`, `gemini_embedding_001`, `text_embedding_3_small`.

## Écarts avec AD-40

- Champ `license` ajouté au schéma de `[[cloud.embeddings]]` : la carte montre la licence ou les
  conditions.
- La carte « Droits d'accès » ne change pas : elle calcule en BM25 sur le corpus en mémoire, sans
  l'index de la brique.
- La règle de J5 (retour au modèle de `[rag.embedding]`, avec l'avertissement existant) ne vaut que
  pour un modèle local retiré de la configuration.
- `consent_id` s'ajoute à `acknowledged` dans `select_other_model` et `build_rag_index`.
- `query_prefix` ne rend pas l'index périmé : il ne change que la question, pas les vecteurs indexés.

## Reports

- Scaleway : ses pages répondent 403 à la lecture, aucune entrée déclarée.
- `gemini-embedding-2` : rend un seul vecteur pour plusieurs textes, non déclaré.
- Confirmation chiffrée (extraits, Mo, coût) : J10. Atelier : Q8.
- Défaut antérieur, `config._replace_api_keys` : sous Windows, l'enregistrement d'une clé échoue
  (« Accès refusé ») si une lecture d'`api_keys.json` est en cours, par exemple pendant que la page
  Modèles lit les listes des fournisseurs.
- L'espacement entre appels est compté par entrée, pas par fournisseur : le LLM Mistral et
  `mistral_embed` peuvent partir dans la même seconde.

## Revue

### Passe 1 (2027-01-02, SHA revu f5592e55, CI rouge, corrigée dans la passe)

Base `origin/main` à jour (0 commit de retard).

- Important · high · second avis 1 · corrigé : un embedding cloud choisi puis retiré de la configuration revenait au modèle local ; l'id choisi est gardé comme cloud, la recherche s'arrête avec sa raison et le renvoi à la page Modèles.
- Important · medium · second avis 2 · corrigé : l'index garde l'empreinte de la déclaration (fournisseur, adresse, modèle, `passage_prefix`) ; les index locaux ne sont pas touchés. `query_prefix` écarté : il ne change pas les vecteurs indexés.
- Important · medium · second avis 3 · corrigé : `consent_id` lie la confirmation au modèle, à la langue et au corpus montrés ; un refus relit l'avertissement.
- Important · medium · second avis 4 · corrigé : le tiroir dit ce qu'une construction arrêtée ou en échec a coûté.
- Important · medium · second avis 5 · corrigé : toute construction redemande l'avertissement, y compris la première après « Rendre actif », dont le bouton dit « Reconstruire l'index ».
- Nit · low · second avis 6 · corrigé : « Arrêter » coupe l'attente d'espacement, la question ne part pas, sans erreur affichée.
- Nit · low · second avis 7 · corrigé : l'avertissement et le tiroir disent qu'un document de thème RH ouvert à tous part.
- Nit · low · revue · corrigé : après un refus de « Reconstruire l'index », la carte gardait l'ancien avertissement ; « Nothing left » (anglais) se lisait « il ne reste rien » ; le guide n'écrivait pas que le total de la séance compte cet embedding.
- Important · medium · CI · corrigé : le texte visible de la brique RAG dépassait 150 mots (`test_structured_text`) ; ce qui part reste visible, le détail est replié.
- Écarté : reranking (local), sous-agent, serveur MCP et Atelier RAG n'utilisent pas l'embedder de la brique ; une évaluation avec la brique RAG envoie ses questions comme un tour, ce que dit l'avertissement. Coût compté une fois par lot. La clé n'apparaît ni dans la trace ni dans les cartes.
- Complexité : 0 constat.
- Reporté : vérification avec une vraie clé (Mistral, Google, OpenAI), par Anaël après la fusion.
