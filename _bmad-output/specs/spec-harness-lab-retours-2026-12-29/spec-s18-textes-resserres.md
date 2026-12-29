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

Mots en français, lien compris : Hooks 192 → 87, Garde-fous 210 → 74, Compression 198 → 89.

## Ce qui quitte l'écran, et où le lire

| Information | Place dans la documentation |
|---|---|
| Points fixes du tour (réception, avant le modèle, avant et après un outil, fin) | `docs/guide.md`, « Brique Hooks », premier paragraphe |
| Code « déterministe » ; laisse passer, modifie, bloque, demande un humain ; affiché dans Orchestration | idem |
| Sens de DLP ; refus même quand le modèle demande | « Brique Hooks », point H1 |
| Injection de contexte : date et règles de la mission avant chaque message, pas une attaque | « Brique Hooks », point H3 |
| Validation humaine : suspend le tour ; human in the loop | « Brique Hooks », point H5 |
| Comparaison outil / hook, deux architectures, deux coûts en tokens | « Brique Hooks », dernier paragraphe |
| Contrôle en entrée puis en sortie, modèles spécialisés | `docs/securite.md`, « Garde-fous », « Comment ils travaillent » |
| Exemples « [TÉLÉPHONE] », « [E-MAIL] » ; le verdict dit ce qui a été masqué ; un tour rejoué passe aussi | idem |
| Noms des trois modèles, ONNX, sans torch, spaCy, motifs NIR, SIRET, plaque | « Garde-fous », « Les modèles » |
| Prompt Guard téléchargé avec votre jeton après acceptation | « Les modèles » (l'écran garde jeton et licence) |
| Sous 1,5 Go ; chargés à la première utilisation, déchargeables ; aucun contenu dangereux réel redistribué | « Garde-fous », « Chargement » et « Mémoire » |
| Headroom sans modèle d'apprentissage ; JSON et journaux, lignes qui comptent ; gain souvent nul sur le RAG, montré par l'étape | `docs/guide.md`, « Compression du contexte (Headroom) », « Ce qu'elle sait réduire » |
| Premier token plus rapide, plus de place dans la fenêtre | même section, « Gain » |
| « Retrieve more », outil de récupération non fourni | « Coût » |
| Processus du harnais ; définition de la télémétrie | « Données » |
| Un texte lu n'est jamais réécrit | « Historique » |

Restent à l'écran : licence Llama 4 Community et jeton Hugging Face, mention « Built with Llama » (`guardrails.injection.built_with`), liste de ce que les garde-fous ne contrôlent pas, « avec Headroom, rien ne quitte le poste » (la variante « Résumé » envoie le texte au modèle cloud : sa note, inchangée, le dit) et « hors ligne », requête montrée avant l'envoi, installation (S13, inchangée).

## Ajout de précision

- Le détail des Garde-fous cite désormais les ressources MCP jointes parmi ce qui est contrôlé, comme `docs/securite.md` et la page Sécurité.

## Limites

- La documentation n'existe qu'en français ; les libellés anglais et allemand le disent.
- Le lien vise `main` sur GitHub : les nouvelles ancres n'y sont qu'après la fusion, et il faut un accès réseau.
