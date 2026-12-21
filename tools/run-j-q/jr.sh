#!/usr/bin/env bash
# Journal du run J à Q : jr.sh [-s id:statut]... "story · étape · résultat · commit" ...
# Ajoute chaque ligne (heure prise par date), met à jour sprint-status, commit et push la branche d'état.
set -e
cd /c/Users/Utilisateur/Documents/GitHub/hl3-etat
F=_bmad-output/implementation-artifacts
while [ "$1" = "-s" ]; do
  id="${2%%:*}"; st="${2##*:}"
  sed -i -E "s/^(  ${id}-[a-z0-9-]+): [a-z-]+/\1: ${st}/" $F/sprint-status.yaml
  shift 2
done
D=$(date '+%Y-%m-%d %H:%M')
for l in "$@"; do printf -- "- %s · %s\n" "$D" "$l" >> $F/run-autonome.md; done
sed -i "s/^last_updated: .*/last_updated: $D/" $F/sprint-status.yaml
git commit -qam "chore(run): ${1%% ·*}" 2>/dev/null && git push -q 2>&1 | grep -v "^$" || true
