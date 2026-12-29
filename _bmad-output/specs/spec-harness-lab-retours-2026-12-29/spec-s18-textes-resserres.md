---
title: S18 - Textes resserrés de Hooks, Garde-fous et Compression
status: review
lot: S
story: S18
date: 2026-12-29
---

# S18 - Textes resserrés de Hooks, Garde-fous et Compression

Story : entrée `S18` de `stories.yaml`.

## Fait

- Chaque explication (fr, en, de) : une phrase, trois points, une expérience « À essayer », puis le lien vers la documentation.
- Lien : syntaxe `[[doc:page.md#ancre|texte]]`, rendue par `glossary.js` (lien `github.com`, nouvel onglet, annoncé dans le texte). `app.js` n'est pas touché. La boîte « Une question ? » ignore ce lien.
- `content/permissions.yaml` et les textes de `guardrailsParts` (ui.yaml) ne changent pas : ce sont des règles sans texte visible, et des boutons et champs.

Mots en français, lien compris : Hooks 192 → 90, Garde-fous 210 → 84, Compression 198 → 89.

## Ce qui quitte l'écran, et où le lire

| Information | Place dans la documentation |
|---|---|
| Points fixes du tour (réception, avant le modèle, avant et après un outil, fin) | `docs/guide.md`, « Brique Hooks », premier paragraphe |
| Code « déterministe » ; laisse passer, modifie, bloque, demande un humain ; affiché dans Orchestration | idem |
| Sens de DLP | « Brique Hooks », point H1 |
| Injection de contexte : date et règles de la mission avant chaque message, pas une attaque | « Brique Hooks », point H3 |
| Validation humaine : human in the loop | « Brique Hooks », point H5 |
| Comparaison outil / hook, deux architectures, deux coûts en tokens | « Brique Hooks », dernier paragraphe |
| Contrôle en entrée puis en sortie, modèles spécialisés | `docs/securite.md`, « Garde-fous », « Comment ils travaillent » |
| Exemples « [TÉLÉPHONE] », « [E-MAIL] » ; le verdict dit ce qui a été masqué ; un tour rejoué passe aussi | idem |
| Noms des trois modèles, ONNX, sans torch, spaCy, motifs NIR, SIRET, plaque | « Garde-fous », « Les modèles » |
| Sous 1,5 Go ; chargés à la première utilisation, déchargeables ; aucun contenu dangereux réel redistribué | « Garde-fous », « Chargement » et « Mémoire » |
| Headroom sans modèle d'apprentissage ; JSON et journaux, lignes qui comptent ; gain souvent nul sur le RAG, montré par l'étape | `docs/guide.md`, « Compression du contexte (Headroom) », « Ce qu'elle sait réduire » |
| Premier token plus rapide, plus de place dans la fenêtre | même section, « Gain » |
| « Retrieve more », outil de récupération non fourni | « Coût » |
| Processus du harnais ; définition de la télémétrie | « Données » |
| Un texte lu n'est jamais réécrit | « Historique » |

Restent à l'écran : Prompt Guard téléchargé depuis Hugging Face avec votre jeton et la licence Llama 4 Community, mention « Built with Llama » (`guardrails.injection.built_with`), liste de ce que les garde-fous ne contrôlent pas, « avec Headroom, rien ne quitte le poste » (la variante « Résumé » envoie le texte au modèle cloud : sa note, inchangée, le dit) et « hors ligne », requête montrée avant l'envoi, installation (S13, inchangée).

## Ajout de précision

- Le détail des Garde-fous cite désormais les ressources MCP jointes parmi ce qui est contrôlé, comme `docs/securite.md` et la page Sécurité.

## Limites

- La documentation n'existe qu'en français ; les libellés anglais et allemand le disent.
- Le lien vise `main` sur GitHub : les nouvelles ancres n'y sont qu'après la fusion, et il faut un accès réseau.

## Revue

### Passe 1 (2026-12-29, SHA revu 982ee358, CI en cours)

La CI tournait encore sur ce SHA ; l'orchestrateur suit celle du SHA corrigé. Branche à jour de `origin/main`.

- Important, medium (second avis) : Garde-fous ne disait plus que Prompt Guard 2 est téléchargé depuis Hugging Face avec le jeton. Le formulaire demande le jeton et la licence sans nommer le téléchargement, et n'apparaît qu'une fois l'extra installé. Corrigé dans les trois langues, avec test.
- Nit, low (second avis) : H5 ne disait plus que le tour est suspendu et que rien ne part sans accord. Corrigé, avec test.
- Nit, low (second avis) : journal d'audit rattaché au garde-fou, « même demandé par le modèle » absent. Corrigé dans les trois langues.
- Nit, low (second avis) : `[[g:…]]` restait brut dans un paragraphe contenant aussi `[[doc:…]]`. Corrigé : un seul parcours pour les deux marqueurs ; contrôle dans l'E2E `glossary`.
- Nit, low (second avis) : `_words` comptait 0 mot pour une citation sans texte. Corrigé : le rendu de `guide_search` est réutilisé, avec test.
- Nit, low (revue) : défaut de boucle de e07f45a6 sans test. Contrôle ajouté à l'E2E `glossary` (nombre de réécritures du paragraphe).
- Nit, low (revue) : première phrase des Garde-fous en style télégraphique (fr, de). Corrigé.
- Sans suite : le marqueur `[[doc:…]]` ne mène qu'à `docs/` du dépôt (adresse fixe, page sans `/` ni `:`), et son texte est posé en `textContent` ; HTML et adresse extérieure essayés dans l'E2E. L'application n'a pas de lecteur de documentation : le nouvel onglet suit ses autres liens externes.
- Complexité : 0 constat.
