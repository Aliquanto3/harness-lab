# Lexique arrêté (story B2, 2026-12-19)

Un nom par objet dans les textes visibles (fr, en, de). À réutiliser par E3, E4, E5. Vérifié par `tests/test_lexique.py` (valeurs de tous les YAML `content/**/*.yaml`, surcouches comprises, hors corpus fictifs `corpus`, `demo_files` et `mcp_snapshots` ; HTML des six pages, textes de repli compris).

| Objet | Nom retenu (fr / en / de) | Noms bannis |
|---|---|---|
| Écran principal | « Harnais » (lien) ; titre complet « Atelier Harnais » / « Harness » / « Harness » | « page d'accueil », « home page », « Startseite », « page Conversation » |
| Page RAG | « Atelier RAG » (titre) ; « RAG » (lien) / « RAG workshop » / « RAG-Werkstatt » | « Atelier recherche documentaire », « Document search workshop », « Werkstatt Dokumentensuche » |
| Barre du bas de l'écran Harnais (scénario, jauge, fenêtre, Évaluer l'agent, volets, sélecteur de modèle, Réinitialiser) | « barre du bas » / « bottom bar » / « untere Leiste » (balisée `role="toolbar"` depuis D3, nom accessible « Barre du bas : … », flèches gauche et droite entre ses boutons) | « barre du haut », « barre haute », « top bar », « obere Leiste » pour ces commandes |
| Barre du haut (lien « Dépense » et « Activité ») | « barre du haut » / « top bar » / « obere Leiste », seulement pour « Dépense » et « Activité » (cités entre guillemets) | tout autre usage |
| Limite d'appels au modèle d'un cas ou d'un tour | « plafond d'appels » / « call limit » / « Aufrufobergrenze » | « plafond » seul pour des appels |
| Limite d'argent de la séance | « plafond de dépense » / « spending cap » / « Ausgabenobergrenze » | « plafond de séance », « plafond de (la) session », « session cap », « session's cap », « Sitzungslimit », « Obergrenze der Sitzung » sans « Ausgaben » |
| Comparer des tours (Harnais) | « Comparer deux tours » / « Compare two turns » / « Zwei Runden vergleichen » (bouton et titre) | « Comparer » seul (« « Comparer » » dans un texte, ou bouton « Comparer » dans le HTML) |
| Comparer des réglages (Atelier LLM) | depuis S6 : étape 4 « Génération », « Réglage A » et « Réglage B » / « Settings A », « Settings B » / « Einstellung A », « Einstellung B », bouton « Générer » / « Generate » / « Generieren » | idem, et « Comparer deux réglages » |
| Comparer des exécutions (onglet RAG) | « Comparer les exécutions » (onglet « 2 Comparer les exécutions », titre du panneau) / « Compare runs » / « Läufe vergleichen » | idem, et « Comparer deux exécutions » |
| Comparer deux évaluations (Évaluer l'agent) | « Comparer A et B » (inchangé) | |
| Lien vers la page des modèles | « 🛠️ Modèles », infobulle « Modèles : les modèles installés, leurs capacités, le téléchargement et le diagnostic de la machine » | |

Contenus nouveaux : utiliser ces noms ; le test refuse les noms bannis dans les textes visibles.

Clés des textes neufs de B2 : `common.b2_ui.*` (`toolbar_label`, `diagnostic_title`, `meta.<page>`) dans `content/ui.yaml` et ses surcouches.

## Journaux (story D4, 2026-12-19)

| Objet | Nom retenu (fr / en / de) | Noms bannis |
|---|---|---|
| Bouton de la barre du haut (refus et blocages, 5 derniers événements) | « Activité » / « Activity » / « Aktivität » ; lien du panneau : « Journal de sécurité (page Sécurité) » (sans « complet » : la page ne liste pas les appels de modèle du panneau) | « Journal » / « Log » / « Protokoll » seuls pour ce bouton |
| Journal d'événements de la séance (Harnais, replié) | « Journal des événements » / « Event log » / « Ereignisprotokoll » | « journal » seul |
| Journal de la page Sécurité (décisions des outils, des garde-fous et des hooks, réponses à H5) | « Journal de sécurité » / « Security journal » / « Sicherheitsprotokoll » | « journal complet », « Journal » seul |
| Fichier écrit par le hook de journalisation | « Journal d'audit » / « Audit log » / « Audit-Protokoll » (inchangé) | |

Depuis S37 (2026-12-29), la carte « Qu'est-ce qui a été bloqué ? » compte aussi les blocages des hooks et les refus donnés à H5.
