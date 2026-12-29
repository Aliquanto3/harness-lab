---
title: Z4 - Petits défauts relevés pendant le run
status: review
story: Z4
date: 2026-12-29
---

# Z4 - Petits défauts relevés pendant le run

| Point | Sort |
|---|---|
| Prix de `gpt-6-luna` | écriture du cache 0,125 $ et palier au-delà de 272 000 tokens ; l'adaptateur Responses lit `cache_write_tokens` |
| Réglages illisibles au prix | cause dite (illisible, JSON invalide, écriture refusée), nom du fichier sans son chemin |
| Titre « (0) » | « Aucun prix à revérifier » |
| Clé par variable | carte de l'API de décision : `key_env`, textes existants ; « clé disponible » dans « Tout télécharger » |
| `test_a_second_tool_ends_the_workshop` | non corrigé : non reproduit (cause inconnue) ; la connexion et les messages d'échec sont désormais vérifiés |
| Voile des raccourcis | même voile que les fiches (S31) |
| « die Bank » | « Was gemessen wurde » |
| Avertissement cloud et Atelier LLM | non corrigé : choix de produit |

## Reports

- `test_a_second_tool_ends_the_workshop` : 4 × 30 passages en parallèle et 3 passages parallèles du fichier, tous verts. Au prochain échec, lire l'assertion.
- Avertissement cloud (`content/cloud.yaml`, `warning.sent_text`, et `diagnostic.cloud_help`) : texte montré au choix du modèle, commun à tous les ateliers. L'Atelier LLM n'envoie que le texte saisi (`_run_lab`), et sa page n'a pas d'avertissement à elle. Préciser demande un texte de consentement à décider, ou une note dans `llm.html` (S7, S8, S11).
- Écriture du cache « 12h » de GPT-6 Luna (deux fois plus chère) : tranché le 2026-12-29 par le guide du cache de prompt d'OpenAI : elle ne vaut que sur demande, et HarnessLab n'envoie aucune durée ; 0,125 est donc le bon prix.
