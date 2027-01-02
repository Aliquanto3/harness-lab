---
title: 'Jeton GitHub : fichier laissé sur le disque sous Windows'
type: 'bugfix'
created: '2027-01-02'
status: 'review'
---

## Défaut

`mcp/github_auth._save` avalait toute `OSError`. Sous Windows, `unlink` et `os.replace` échouent quand un autre programme lit le fichier : le jeton restait sur disque après la déconnexion et revenait au redémarrage ; à l'écriture, il pouvait rester en clair dans un `.tmp`.

## Correctif

- Écriture : `config._replace_file` (PR 452, inchangé). Un refus garde le jeton en mémoire ; le `.tmp` est supprimé ou vidé.
- Suppression : `unlink` répété par `config._retry_locked` (1,05 s), puis fichier vidé. Si les deux échouent, `state()` et la route donnent `token_file`, l'atelier MCP affiche l'avertissement (fr, en, de) et garde « Se déconnecter ». La mémoire est vidée avant tout accès au disque.
- `.tmp` restés (`github_token.tmp` et ceux de `_replace_file`) : effacés au chargement (18 ms au plus par fichier) et à la déconnexion.
- `_write_lock` ordonne les écritures et les suppressions, jamais pris par la lecture d'un jeton valide ; une écriture en retard ne ramène pas un jeton retiré.

## Tests

`tests/test_mcp_github_token_file.py` : vrai fichier tenu sous Windows, refus simulés ailleurs ; les 11 échouent sur l'ancien code. E2E `github_jeton` (Windows seulement).

## Reports

Autres écritures de même forme : liste dans `spec-cles-remplacement-windows.md`.
Une écriture refusée laisse l'ancien jeton dans le fichier : il est relu au redémarrage.
