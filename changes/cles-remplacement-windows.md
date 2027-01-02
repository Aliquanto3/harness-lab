### Technique

- Sous Windows, enregistrer ou effacer une clé d’API, le jeton Hugging Face ou un réglage n’échoue plus quand le fichier est lu au même moment : nouveaux essais pendant environ 1 s, sans bloquer la lecture des réglages. Après un échec, le fichier temporaire est supprimé, ou vidé s’il est lui-même ouvert ailleurs.
