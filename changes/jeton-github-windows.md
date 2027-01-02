### Technique

- Se déconnecter de GitHub supprime le fichier du jeton même sous Windows quand un autre programme le lit (ou le vide). Si rien n’est possible, le jeton n’est plus repris au démarrage suivant, et l’atelier MCP dit qu’il reste sur le disque et quoi faire. Une écriture refusée ne laisse plus de fichier temporaire contenant le jeton. Une connexion qui n’a pas pu être enregistrée le dit : elle sert jusqu’à la fermeture de HarnessLab.
