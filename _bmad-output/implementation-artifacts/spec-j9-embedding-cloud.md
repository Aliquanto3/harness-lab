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
| « Rendre actif », « Reconstruire l'index », « Construire l'index » (tiroir) | avertissement cloud, focus sur « Annuler » ; confirmation pour la séance, liée à (modèle, langue, empreinte des extraits envoyés) |
| Construction | lots de `batch_max_inputs`, clé et plafond vérifiés avant chaque lot, `record_spend` ; échec ou arrêt : l'index d'avant reste |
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
- Un id retiré entièrement de la configuration (et non écarté) suit la règle de J5 : retour au
  modèle de `[rag.embedding]`, avec l'avertissement existant.

## Reports

- Scaleway : ses pages répondent 403 à la lecture, aucune entrée déclarée.
- `gemini-embedding-2` : rend un seul vecteur pour plusieurs textes, non déclaré.
- Confirmation chiffrée (extraits, Mo, coût) : J10. Atelier : Q8.
- Défaut antérieur, `config._replace_api_keys` : sous Windows, l'enregistrement d'une clé échoue
  (« Accès refusé ») si une lecture d'`api_keys.json` est en cours, par exemple pendant que la page
  Modèles lit les listes des fournisseurs.
- L'espacement entre appels est compté par entrée, pas par fournisseur : le LLM Mistral et
  `mistral_embed` peuvent partir dans la même seconde.
