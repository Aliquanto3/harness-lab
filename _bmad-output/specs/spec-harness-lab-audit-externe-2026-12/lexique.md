# Lexique arrêté (story B2, 2026-12-19)

Un nom par objet dans les textes visibles (fr, en, de). À réutiliser par E3, E4, E5. Vérifié par `tests/test_lexique.py` (valeurs des YAML `content/*.yaml` et `content/bricks/`, surcouches comprises, et HTML des six pages).

| Objet | Nom retenu (fr / en / de) | Noms bannis |
|---|---|---|
| Écran principal | « Harnais » (lien) ; titre complet « Atelier Harnais » / « Harness » / « Harness » | « page d'accueil », « home page », « Startseite », « page Conversation » |
| Page RAG | « Atelier RAG » (titre) ; « RAG » (lien) / « RAG workshop » / « RAG-Werkstatt » | « Atelier recherche documentaire », « Document search workshop », « Werkstatt Dokumentensuche » |
| Barre du bas de l'écran Harnais (scénario, jauge, fenêtre, Évaluer l'agent, volets, sélecteur de modèle, Réinitialiser) | « barre du bas » / « bottom bar » / « untere Leiste » (balisée `role="toolbar"`) | « barre du haut », « barre haute », « top bar », « obere Leiste » pour ces commandes |
| Barre du haut (lien « Dépense » et « Journal ») | « barre du haut » / « top bar » / « obere Leiste », seulement pour Dépense et Journal | tout autre usage |
| Limite d'appels au modèle d'un cas ou d'un tour | « plafond d'appels » / « call limit » / « Aufrufobergrenze » | « plafond » seul pour des appels |
| Limite d'argent de la séance | « plafond de dépense » / « spending cap » / « Ausgabenobergrenze » | « plafond de séance », « session cap » |
| Comparer des tours (Harnais) | « Comparer deux tours » / « Compare two turns » / « Zwei Runden vergleichen » | « Comparer » seul (« « Comparer » » dans un texte) |
| Comparer des réglages (Atelier LLM) | « Comparer les réglages » / « Compare settings » / « Einstellungen vergleichen » | idem |
| Comparer des exécutions (onglet RAG) | « Comparer les exécutions » (onglet « 2 Comparer les exécutions ») / « Compare runs » / « Läufe vergleichen » | idem |
| Comparer deux évaluations (Évaluer l'agent) | « Comparer A et B » (inchangé) | |
| Lien vers la page des modèles | « 🛠️ Modèles », infobulle « Modèles : les modèles installés, leurs capacités, le téléchargement et le diagnostic de la machine » | |

Contenus nouveaux : utiliser ces noms ; le test refuse les noms bannis dans les textes visibles.
