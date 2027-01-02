---
title: 'Q1 : Mes documents, import, lecture bornée et espace de l''apprenant (back)'
type: 'feature'
created: '2027-01-02'
status: 'review'
---

Fiche : Q1 de `_bmad-output/specs/spec-harness-lab-v2-modeles-donnees/stories.yaml`. Décisions d'Anaël du 2027-01-02, points 5 et 6.

## Choix

| Sujet | Choix |
|---|---|
| Fichier d'origine | envoyé au processus enfant par son entrée standard : jamais écrit, même dans un fichier temporaire |
| Enfant | `rag/_doc_extract.py`, lancé par son chemin avec `-I -S` : bibliothèque standard seule, environnement vide (sauf `SYSTEMROOT`), sortie d'erreur jetée (elle citerait le document) |
| Interpréteur | celui de base, pas le lanceur du venv, dont l'enfant échapperait aux bornes sous Windows |
| Mémoire (256 Mo) | Windows : objet Job posé avant l'envoi du document ; Linux : `RLIMIT_AS` ; partout, le parent mesure l'enfant toutes les 50 ms et le tue au-delà (seule borne sur macOS) |
| DOCX | taille réelle comptée (50 Mo de XML au plus), 2 000 fichiers au plus dans l'archive, toute DTD refusée, seul le corps du document est lu |
| Stockage | un JSON par document, temporaire puis `os.replace` ; un reste d'écriture coupée part à l'affichage de la liste, à l'import ou à l'effacement suivant |
| `sha256` | du texte extrait : rien ne reste du fichier d'origine, pas même son empreinte |
| `suspect_chunks` | `null` tant que Q5 ne l'a pas compté |
| Effacement pendant une lecture | l'import en cours est refusé à sa fin, rien ne réapparaît |
| Titre | nom sans chemin ni caractère invisible ; un nom réservé de Windows reçoit « _ » devant |
| Réponses HTTP | 409 avec la raison ; 413 si la requête seule dépasse la borne ; 404 pour un identifiant inconnu ou invalide |

## Reports

- En-têtes, pieds de page et notes d'un fichier Word : non lus.
- Le texte masqué d'un fichier Word est extrait comme le reste (Q5 signalera les passages suspects).
- Écran et documentation de l'apprenant (guide, page Sécurité) : Q2. PDF : Q18.
- L'index que Q4 rangera dans `user_docs_dir(owner)` devra être purgé par `erase_doc` ; `erase_all` l'efface déjà.

## Revue

### Passe 1 (2027-01-02, SHA revu ad4e8c36, CI verte sur 344eecdb, avant la fusion de P1)

- Important, medium, revue : un `.tmp` tenu par un antivirus gardait le texte d'un import annoncé « pas enregistré », bloquait les imports suivants avec un mauvais conseil (« vérifiez l'espace libre »), et survivait à l'effacement des documents un par un. Corrigé : balayage à la liste, à l'import et à l'effacement, sans jamais bloquer.
- Important, medium, revue : `DELETE /api/user_docs/` (identifiant vide) était redirigé vers « tout effacer ». Corrigé : 404.
- Important, low, revue (complexité) : expression régulière quadratique sur une longue suite de blancs (290 000 espaces : arrêt à 30 s). Corrigé, linéaire.
- Important, low, revue : un dossier impossible à lister manquait au rapport d'effacement, qui disait donc « rien ne reste ». Corrigé : il est dans `remaining`, avec un « / » final.
- Important, medium, second avis 2 : délai et mort de l'enfant prouvés seulement par des doublures. Corrigé : le vrai enfant est arrêté au délai sur un vrai Word, et tué en pleine lecture. La mémoire l'était déjà (7 millions de paragraphes imbriqués). Doublures gardées pour ce que le vrai enfant ne fait pas : réponse absurde, objet Job refusé, mémoire réservée sans être touchée.
- Rejeté, second avis 1 : `_owner_id` a une seule affectation, et les quatre routes passent par elle ; la séparation est au lot I.
- Rejeté, second avis 3 : si l'objet Job échoue, le dépassement tient à 50 ms d'allocation d'un document borné (5 Mo, 50 Mo de XML), et un avertissement est écrit.
- Nit, low, reporté : Ctrl+C pendant une lecture attend sa fin (30 s au plus, moins d'une seconde pour un document normal), par lecture du code. Application tuée : l'enfant meurt avec elle (vérifié sous Windows) ; sous Linux et macOS, `RLIMIT_CPU` le borne.
- Nit, low, reporté à Q2 : le nom d'un document effacé reste dans le Journal jusqu'au redémarrage : en mémoire seulement, ni dans les logs, ni dans l'export OTLP (par tour, contexte `main`), ni dans le CSV de la page Sécurité. C'est le contrat de la SPEC ; l'écran doit le dire.
