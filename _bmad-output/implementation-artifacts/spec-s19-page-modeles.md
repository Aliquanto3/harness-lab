---
title: 'S19 : page Modèles, grands onglets et tiroir des LLM'
type: 'feature'
created: '2026-12-29'
status: 'review'
route: ''
review_loop_iteration: 0
context: ['_bmad-output/specs/spec-harness-lab-retours-2026-12-29/SPEC.md']
---

## Intent

Rendre visibles les deux types de modèles, sortir le détail des cartes et donner une seule carte à un même fichier (`stories.yaml`, S19).

## Cas où le regroupement échouait

Relevés sur un poste de 19 modèles Ollama, puis écrits en tests avant tout changement (`test_model_cards.py`).

- `_same_file` groupe bien le blob d'Ollama et le modèle qu'Ollama en sert : c'est le nom qui était faux (« Source », `2B_dequant_qat_it_hf`, un condensat).
- Une copie du fichier (dossier des modèles, Hugging Face, LM Studio) restait à part quand l'en-tête n'a pas `general.basename`, ce qui est fréquent, ou quand Ollama seul nomme la quantification (`Q1_0`) ou répond « unknown ».
- Un lien physique : `realpath` ne le reconnaît pas.

## Réalisation

- `models/catalog.py` : règles `_same_file`, `_same_inode` et `_same_content` (SHA-256 du fichier entier, voir la revue). Deux fichiers de même en-tête aux poids différents restent séparés. `_card_name` : nom d'Ollama si toutes les sources sont à lui, sinon nom de l'en-tête s'il est lisible, sinon Ollama, sinon le fichier. `default_value` et `default_reason_text` : HarnessLab s'il lit le fichier, sinon le serveur, avec la raison.
- `diagnostic.html` : une carte ouvre `detail-drawer.js`. Le détail affiché est corrigé en place (`detailItem`), jamais redessiné : clé en cours de saisie, menu ouvert et chemin déplié tiennent. `#models-activity` dit le choix ou le test en cours, puis son issue, tiroir fermé.
- Onglets dans `.page-head`, contrôles et « Aller au Harnais » sur une ligne : les 16 cartes de CA9 tiennent toujours à 1600 x 900.
- Le calcul du repère de poids, qui n'était qu'en infobulle, est dans le résumé et dans le détail.

## Points d'accroche

- S20 : `openDetail` depuis `other-models.js` ; le tiroir se ferme au changement d'onglet (événement `models-tab`). La clé : `POST /api/intentions/set_provider_key` avec `provider: "openrouter"`.
- S21 : `#g3-price-alerts`, inchangé, dans `.page-head`, rempli par `paint()` à chaque réponse de `/api/diagnostic` ; ses lignes sont recréées à chaque passage, un champ de saisie devra donc passer par `patchList`.

## Vérification

- Tests : `test_model_cards.py`, `test_model_catalog.py`, `test_starter_model.py`, `test_web_app.py`, `test_ui_texts.py`.
- E2E : `diagnostic_accueil`, `diagnostic`, `model_catalog`, `cloud_catalog`, `local_server`, `model_switch`, `context_window`, `other_models`, `finitions_communes`, `themes`, `projection_pages`, `clavier_lecteur`, `annex_language`.
- Déjà en échec sur `main` : `model_catalog` (groupe « Réseau · Qwen » absent de la liste attendue) et `finitions_communes` (panneau des briques en projection).

## Reports

- `other_models`, contrôle J4 « téléchargement échoué » : un échec sur quatre passages, cause non cherchée.

## Revue

### Passe 1 (2026-12-29, SHA revu 32e108a1, CI en cours)

Branche à jour de `origin/main`. La CI n'était pas finie au moment de juger ; l'orchestrateur la suit.

- **Important, high, orchestrateur et second avis 3, corrigé.** Deux modèles différents pouvaient partager une carte, dont l'unique « Choisir » lançait alors le mauvais. Reproduit : une copie du vrai Granite 350M Q4_K_M avec un seul bloc de 4 Ko changé était réunie à l'original (l'échantillon ne le voit pas) ; deux fichiers d'en-tête complet identique et de poids différents l'étaient aussi (règles 2 et 3 du lot 3, sans lecture du contenu). Désormais, une carte ne réunit que le même fichier : même chemin, lien physique, ou SHA-256 du fichier entier (nom du blob d'Ollama, sinon lecture). L'échantillon ne sert plus qu'à écarter un fichier avant de le lire en entier. Au-delà de 8 Mo, la lecture se fait dans le fil de `warm_headers` ; d'ici là, deux cartes.
- **Décidé par Anaël le 2026-12-29, remplace les règles 2 et 3 du 2026-10-04.** Une carte = le même fichier exact : deux conversions du même modèle dans la même quantification (Hugging Face et Ollama) ont maintenant deux cartes. Elles étaient sûres quand chaque source avait son bouton ; S19 n'en laisse qu'un, et le détail parle du « même fichier ». `EXPERIENCE.md` le note.
- **Important, medium, second avis 1, corrigé.** Les tests remplaçaient `catalog._sample`, module interne : ils travaillent maintenant sur de vrais fichiers (lien physique, bloc de 4 Ko, copie, fichier réécrit, fichier disparu).
- **Nit, low, second avis 2, corrigé.** `_card_name` retombait sur le condensat quand rien ne nomme le fichier : la carte dit alors où il a été trouvé.
- **Nit, low, revue, corrigé.** `docs/modeles.md` décrivait encore « Choisir cette source » et la carte dépliée.
- **Nit, low, revue, corrigé.** `model_catalog`, contrôle J3 de la ligne « modèle spécialisé » : lu avant l'événement `hashchange`, il échouait par moments.
- **Nit, low, second avis 4, rejeté.** Le tiroir couvre « Affichage » ; le sélecteur de thème reste joué dans ce scénario (retour à « système ») et, en sombre, par d'autres.
- **Pre-existing, low, second avis 5, rejeté.** Le champ est vidé avant l'envoi, déjà sur `main` : aucune clé ne reste dans la page (AD-15).
- **Nit, low, revue, accepté.** Fermer le tiroir ou passer au modèle suivant efface une clé non enregistrée : garder un secret hors de son champ serait pire. Un redessin de la page ne l'efface pas. Échap dans le champ ferme aussi le tiroir (contrat de S16), alors qu'il ne repliait pas la carte avant.
- **Nit, low, critère d, rejeté.** Quand Ollama ne donne pas son fichier, le message cite les dossiers cherchés. Ce modèle est non utilisable : il est dans la liste repliée « Modèles non utilisables », sans tiroir, et une raison de blocage reste écrite (SPEC). La capture `44d` le montre dans un tiroir parce que ses données simulées partent de ce modèle.
- Complexité : 0 constat. Le regroupement est linéaire ; seuls les fichiers de même taille et de même échantillon sont lus en entier, une fois par fichier et par date.

**Reporté** : la page ne se redessine pas d'elle-même à la fin d'une lecture ; la copie rejoint sa carte à la lecture suivante de `/api/diagnostic`. À vérifier sur un poste réel avec une copie de plusieurs Go.

**Compléments après contrôle (2026-12-29)**

- **Important, medium, corrigé.** Sous Windows, un GGUF lu pour son empreinte ne pouvait être ni renommé ni supprimé (WinError 32, reproduit). Il est ouvert avec tous les partages (`_open_shared`). Rouvrir par tranches n'aurait pas suffi : le fichier serait resté ouvert presque tout le temps.
- **Nit, low, corrigé.** Deux conversions de même nom et de même quantification se distinguent par leur origine, sinon par le nom du fichier, sinon par un numéro.
- **Nit, low, corrigé.** Une erreur inattendue sur des fichiers de même taille n'arrête plus l'empreinte des autres ; l'attente fixe du contrôle J3 est remplacée par une attente de l'onglet.
- **Vérifié, sans défaut.** Le modèle actif et le choix enregistré sont tenus par source (`kind`, `ref`), jamais par carte : quand une ancienne carte se sépare, seule la carte de cette source est « Actif » ou « choix enregistré ».
- **Nit, low, reporté.** Si deux cartes se réunissent (fin de l'empreinte) pendant que le tiroir montre la seconde, il passe à la carte voisine (contrat de S16 pour un élément disparu).
