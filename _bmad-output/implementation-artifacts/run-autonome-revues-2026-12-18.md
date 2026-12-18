# Revues du run autonome du 2026-12-18

## Revue D2

### Passe 1 (2026-12-18, SHA revu 3cb9eedf, CI absente)

Mesures (Edge, `nav.site-nav`, marge = largeur utile moins la somme des contrôles et des espaces ; 1280 px) :

| Cas | Avant ce correctif (3cb9eedf) | Après |
|---|---|---|
| fr, normal, avec Dépense 0,0004 $ | 229 px | n/m |
| fr, projection, avec Dépense | 42 px | 42 px |
| de, normal, Dépense + « Kostenloses Angebot » | 97 px | 189 px |
| de, projection, Dépense + « Kostenloses Angebot » | -116 px (déborde de 120 px) | 41 px |
| de, projection, pastille « Mehrkosten des Cache 0,0004 $ » (simulée) | n/m | -44 px |

/llm, /rag, /diagnostic : pas de mode projection hors de `/` ; en allemand normal, marge 65 px avant, déjà vérifiée par `annex_language`.

- Constat 1 (second avis, medium) : **Important, medium, corrigé.** L'allemand en projection à 1280 px débordait de 120 px (la marge de 38 px calculée était fausse). Correctif : sous 1400 px, gap 4 px, liens à 2 px de padding, boutons de barre à 8 px, et le mot « Anzeige/Affichage » du menu masqué en projection (symbole et code gardés, comme sous 1100 px). Test : `content_language` vérifie désormais la barre commune en allemand, 1280 et 1600 px, normal et projection.
- Constat 2 (seuil 1400 px) : **Nit, low, corrigé.** `max-width: 1400px`, comme `app.css`.
- Constat 3 (gap mort sous 1100 px) : **Nit, low, corrigé.** Le gap et le padding sont retirés de la règle 1100 px, la règle 1400 px les porte pour toutes les largeurs inférieures.
- Constat 4 (anneaux de focus) : **Nit, low, rejeté.** Un seul élément a le focus à la fois ; l'anneau (2 px de décalage + trait) touche la boîte voisine (gap 4 px) sans toucher son texte (2 px de padding interne).
- Reste : **Nit, low, reporté.** Pastille « Mehrkosten des Cache … $ » (surcoût de cache, modèle payant) en allemand projection à 1280 px : déborde d'environ 44 px (simulé, jamais vu en réel). À traiter si ce cas apparaît (pastille tronquée avec infobulle).
