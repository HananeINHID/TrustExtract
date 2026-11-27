# TrustExtract — Mission 2

60 textes synthétiques pseudonymisés, rédigés séparément pour le benchmark Cloud AI. Chaque fichier contient un tableau JSON de 10 objets. Les niveaux de difficulté sont des choix éditoriaux, non calibrés empiriquement. Les documents sont des extraits textuels, pas des PDF.

## Installation
Copier les six fichiers JSON et le manifeste dans `cloud-ai/datasets/evaluation/` après inspection du chargeur existant. Adapter le format si nécessaire sans modifier les textes silencieusement.

## Requête V1
Construire explicitement une requête à partir des cinq champs autorisés : `schema_version` = `"1.0"`, `document_id` = `sample_id`, `document_type`, `language`, `anonymized_text`. Ne jamais envoyer `difficulty`, `dataset_version` ni la future vérité terrain.

## Limites
Aucune vérité terrain n'est incluse : mission 3 à réaliser avant toute inférence. Les champs métier exacts du dépôt et les fixtures historiques ne sont pas disponibles ici : vérifier la compatibilité et l'absence de chevauchement avec les données de développement. Les 22 catégories constituent le vocabulaire autorisé, pas une exigence de couverture exhaustive. Aucun appel Gemini effectué. Ce jeu ne mesure ni la détection NER ni la confidentialité de bout en bout.

Le manifeste contient les SHA-256 des six fichiers. Recalculer et versionner les empreintes si une adaptation est nécessaire.
