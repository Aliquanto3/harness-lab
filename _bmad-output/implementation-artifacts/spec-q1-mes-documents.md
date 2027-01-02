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
| Stockage | un JSON par document, temporaire puis `os.replace` ; un reste d'écriture coupée part à l'import suivant |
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
