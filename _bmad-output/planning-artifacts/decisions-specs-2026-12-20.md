# Décisions à trancher : specs du prochain run (2026-12-20)

**Les 38 décisions ci-dessous sont retenues par Anaël le 2026-12-20, selon la recommandation, sauf la 37, remplacée par docling-rs.** P8 est retirée (décision 23), la carte de chaleur abandonnée (décision 7).

Quatre specs rédigées le 2026-12-20, en vue d'un run autonome qui partira après la fin des lots A à H. Le détail de chaque décision (contexte, options, conséquences) est dans la section « Décisions à trancher » du `SPEC.md` cité. Les stories sont écrites selon la recommandation : répondre seulement aux numéros que l'on change.

| Spec | Lots | Stories |
|---|---|---|
| `_bmad-output/specs/spec-harness-lab-autres-modeles/` | J (onglet « Autres modèles ») | 16 |
| `_bmad-output/specs/spec-harness-lab-idees-reserve-2026-12/` | K (idées de l'audit en réserve) | 14 |
| `_bmad-output/specs/spec-harness-lab-v2-agents/` | L (routage), M (agents qui collaborent), P (Évaluer l'agent, incr. 2) | 25 (P8 retirée) |
| `_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/` | N (format chat en local, LFM3), Q (documents de l'apprenant, RAG avancé, construction par un modèle, OKF, recherche agentique, vision ; cache KV compressé N8) | 27 |

Cadre commun décidé par Anaël le 2026-12-20 : modules de formation à vendre non cadrés ; dictée vocale (I-08) exclue ; verrou du brouillon V2 levé pour ces chantiers ; une fonction peut être cloud seulement (le dire, griser en local avec la raison).

## Lot J : onglet « Autres modèles »

1. Reclassement des résultats en cloud (rouvre D6) : par le LLM cloud actif (≈ 1 500 tokens par tour, libère 740 Mo), pas de fournisseur dédié. **Reco : oui.** Sinon J11 sort du run.
2. Ordre des lots (D8) : garder l'ordre local → cloud → compression, mais écrire l'amendement d'architecture J8 dès la première vague. **Reco : oui.**
3. Compression « par surprise » quand le modèle actif est cloud : grisée avec sa raison, plus un petit modèle de mesure si le banc J13 le juge utilisable. **Reco : oui.**
4. Embedding cloud : dans la brique RAG seulement pour ce run, l'atelier RAG plus tard. **Reco : oui.**

## Lot K : idées en réserve

5. Mode découverte (I-10) : lié au parcours guidé H1, pas un mode séparé. **Reco : oui.**
6. Exemples enregistrés (I-19) : deux stories en dernière vague ; Anaël enregistre les exemples livrés. **Reco : oui** (à reporter si le run doit rester court).
7. Carte de chaleur des risques (I-30) : abandonnée, les chips colorées suffisent. L'animation du trajet existe déjà. **Reco : abandonner.**
8. Scénario « La facture » (I-26) : un vrai modèle cloud bon marché (Haiku 5.5), pas le modèle factice. **Reco : oui.**
9. « Trouve la faille » : remplacer l'écriture sur GitHub (jeton requis) par un refus d'envoi du mémo H5 ; GitHub devient facultatif. **Reco : oui.**
10. « Deux fois à température 0 » : disponible aussi en local (réponses identiques = référence). **Reco : oui.**
11. « Ce qui se clique » : une section dans l'aide-mémoire des raccourcis, pas une légende par page. **Reco : oui.**
12. Carte du harnais qui se remplit : pilotée par les modules faits (H2). **Reco : oui.**
13. « Brique mystère » : dans les scénarios hors programme, sous un titre « Défi ». **Reco : oui.**
14. Rejeu pas à pas dans Comparer (I-25) : garder. **Reco : garder.**

## Lots L, M, P : agents et choix du modèle

15. Recette de l'incrément 1 d'« Évaluer l'agent » : la faire avant le run (≈ 1 h sur le PC cible) ; sinon seule P9 l'attend. **Reco : avant le run.**
16. Ordre : lots entrelacés par vagues, socle L d'abord, M en dernier. **Reco : oui.**
17. Équipe d'agents : une brique dans le Harnais, pas de septième page. **Reco : oui.**
18. Équipe en local : réduite à 2 agents et 2 tours ; jusqu'à 3 agents en cloud. **Reco : oui.**
19. Images : compréhension d'image seulement, cloud seulement, après l'essai L8 ; retirable (− 3 stories). **Reco : garder.**
20. Dépense cloud des bancs pendant le run : plafond de 2 $, chaque appel journalisé. **Reco : oui.**
21. Permissions : des règles seulement, modifiables pendant la séance, non enregistrées ; pas de « modes ». **Reco : oui.**
22. Compaction par paliers : oui ; retrait des anciens résultats d'outils seulement sur option cochée. **Reco : oui.**
23. Retirer P8 (carte du module), couverte par K7. **Reco : retirer.**
24. Vrai transport A2A (M4) : décider après l'essai M0 (ajoute une dépendance). **Reco : décider après M0.**
25. Routage : une brique de plus, éteinte par défaut. **Reco : oui.**
26. Nouveaux scénarios L et M hors décompte du programme ; le module « Sous-agent » devient « Planifier et déléguer » (60 min). **Reco : oui.**
27. N2 (format chat) passe avant L2 (choix du modèle à chaque appel) : même région du code. **Reco : oui.**

## Lots N, Q : modèles servis et données

28. Garder la voie chat locale (N1 à N4) dans ce run, derrière le lot Q ; le serveur partagé en aura besoin. **Reco : garder.**
29. Voie par défaut d'un modèle servi : le texte brut reste le défaut, le format chat est un choix. **Reco : oui.**
30. Formats des documents de l'apprenant : texte, Markdown, Word (bibliothèque standard), PDF par pypdf (nouvelle dépendance). **Reco : accepter pypdf.**
31. Envoi de ses documents au cloud : autorisé par fournisseur, pour la séance seulement, jamais mémorisé. **Reco : oui.**
32. Documents de l'apprenant dans l'atelier RAG puis dans le Harnais. **Reco : les deux.**
33. HyDE dans la conversation du Harnais (il existe déjà dans l'atelier). **Reco : oui.**
34. Mise à jour de llama-cpp-python pour LFM3 en direct : seulement si l'essai N0 réussit sans dégrader le modèle par défaut, avec accord d'Anaël. **Reco : oui.**

## Ajouts RAG au lot Q (2026-12-20, retenues)

Numérotées 8 à 11 dans `spec-harness-lab-v2-modeles-donnees/SPEC.md`.

35. Le modèle choisit aussi les concepts du wiki (Q12), réglable ; la règle fixe reste le défaut pour le corpus Exemplia. **Reco : oui.**
36. OKF en export seulement (Q13) : l'import ferait entrer une archive zip non fiable. **Reco : export seulement.**
37. ~~pypdfium2~~ **Remplacée : docling-rs** (MIT, sans torch, modèles ONNX de moins de 1 Go) lit les documents, en module facultatif à version figée, sous réserve de l'essai Q0 sur le PC cible. Elle remplace aussi pypdf (décision 30) et apporte les tableaux et la lecture des PDF scannés en local. Repli si l'essai échoue : pypdf, bibliothèque standard pour Word, pypdfium2. `docling` et `docling-slim` sont écartés (torch ; `onnxruntime-gpu` en conflit sous Windows).
38. Images de pages (Q17) : la vision transcrit les pages à l'import, puis les 1 à 3 pages trouvées partent en images avec la question. **Reco : oui.**

39. OCRia-nano (LlamaIndex, ~60 Mo de modèles ONNX, via LiteParse sous Apache-2.0) **ajouté à l'essai Q0 comme comparaison** avec docling-rs (retenu le 2026-12-20). Licence des poids non libre en usage commercial au-delà de 2 M$ de chiffre d'affaires : jamais par défaut, jamais téléchargé d'office. S'il est gardé après l'essai, ce sera une option que l'utilisateur installe lui-même, licence affichée et acceptée (comme Llama Prompt Guard). Story à écrire seulement si l'écart de mémoire est net ; cas d'une formation interne à faire valider par le juridique.

## Réalignement (2027-01-02, retenues)

40. « Trouve la faille » (K10, décision 11 de sa spec) : gardée, en trois défis sans guide sous la liste de scénarios de la page Sécurité.
41. « Mes documents » (Q1, décision 13 de sa spec) : commencer par le texte, le Markdown et le Word, sans attendre la mesure des PDF. Les PDF deviennent la story Q18, après Q0.

## Constats du cadrage à reporter ailleurs

- PRD § 7.2 : HyDE et Corrective RAG existent déjà dans l'atelier RAG (V1.2) ; ce qui reste V2 est Self-RAG, HyDE dans le Harnais et les documents de l'apprenant.
- Specs Q1 et Q3 (documents non fiables, envoi au cloud) : story à risque, spec à faire relire avant le code.
- Dette notée pour le lot I : compteur de dépense cloud unique pour tout le processus (`cloud_base.py:535`) ; K13 écrit dans `data_dir()`, à réserver au rôle formateur.
- Écart actuel (v2.5.0) : la reconstruction d'une structure de l'atelier RAG par un modèle cloud envoie la copie de travail sans demander d'accord (`session/app_session.py`, `_rag_lab_rebuild_blocked` ne vérifie que la présence d'un modèle). Corpus fictif, mais modifiable dans « Construire ». Fermé par Q9.
