---
title: K6 - Scénario « La facture »
status: review
lot: K
story: K6
date: 2027-01-02
---

# K6 - Scénario « La facture »

Story : entrée `K6` de `stories.yaml` ; textes français validés par Anaël le 2027-01-02 (décisions 7 et 8).

## Fait

- Scénario `invoice`, module « Cache » avant `cache_claude`, `model_need: cloud_priced`, mémoire courte et prompt système seuls ; surcouches en et de ; parcours guidé de huit étapes, toutes facultatives.

## À savoir

- Phrases corrigées par Anaël le 2027-01-02 (« Oui, corrige ») : la consigne envoie à Orchestration, premier tour déplié, pour comparer les tokens lus, puis à « Dépense » pour le total. Elle remplace le critère « Détail par appel » de la fiche (ce lien ne fait que recharger l'écran Harnais) ; l'exception de lexique n'a plus lieu d'être.
- Déplier le tour suffit : la ligne « Appelle le modèle » dit déjà « N lus ». L'E2E `facture` lit ce chiffre après ce seul clic, coût estimé (« ≈ ») et usage renvoyé par le fournisseur.
- Toutes les étapes étant facultatives, le bouton du guide est « Scénario suivant » dès la première, comme pour `cache_claude` : l'apprenant envoie les prompts par les puces, pas par « Faire cette étape ».

## Revue

### Passe 1 (2027-01-02, SHA revu 48825ac1, CI en cours au moment de la revue)

- Important, medium, orchestrateur, corrigé : l'E2E, `docs/guide.md` et les notes formateur (fr, en, de) citaient la ligne « Lu » de l'appel déplié ; ils suivent le chemin de la consigne (« N lus » sur la ligne de l'appel).
- Important, medium, reviewer, corrigé : les étapes 2 à 5 désignaient « Envoyer », champ vide, au lieu du prompt à cliquer ; elles désignent les puces 1 à 4, comme les autres scénarios. L'E2E le vérifie.
- Second avis 1, libellés allemands, déjà corrigé : « Orchestrierung », « Ausgaben » et « Ausgabenobergrenze » sont ceux de `ui.yaml`.
- Pre-existing, low, second avis 2, rejeté : les sous-options d'outils du scénario précédent restent si l'apprenant rallume Outils ; c'est le comportement de tout scénario sans `tools`, et la brique est éteinte au lancement.
- Second avis 3, rejeté : sans clé, un modèle cloud ne se charge pas ; l'encadré (modèle local) et l'étape 1 disent quoi faire. Clé refusée pendant un tour : la raison s'affiche dans la conversation, « Scénario suivant » reste offert et l'étape reste à refaire. Ajouté à l'E2E.
- Nit, low, reviewer, reporté à la recette : « Scénario suivant » est le bouton principal dès l'étape 1, même avec un modèle cloud avec prix (règle générale des étapes facultatives).
- Complexité : aucun constat.
