# Workflow Amélioré - Atlantem SAV Classifier v2

## Vue d'ensemble

Ce système amélioré implémente le workflow complet demandé:

1. **Sélection d'une réclamation** → L'utilisateur sélectionne une réclamation par son ID
2. **Lancement de l'analyse IA** → Clic sur "Lancer l'analyse IA"
3. **Analyse des images** → Si des fichiers images sont attachés, un modèle d'analyse d'image génère des descriptions détaillées
4. **Chargement des documents de référence** → Les documents PDF de garantie sont chargés pour contexte
5. **Classification et réponse** → Un modèle IA génère:
   - La classification (4 champs)
   - Des scores de confiance
   - Une réponse à envoyer au client
6. **Affichage des résultats** → Tout est affiché sur le côté droit de la page

## Architecture

### Composants principaux

1. **`EnhancedSAVClassifier`** (`src/enhanced_classifier.py`)
   - Orchestre le workflow complet
   - Utilise `ImageAnalyzer` pour l'analyse d'images
   - Utilise `load_reference_documents` pour charger les PDFs
   - Appelle Bedrock avec un prompt enrichi

2. **`ImageAnalyzer`** (`src/image_analyzer.py`)
   - Analyse les images jointes
   - Génère des descriptions détaillées
   - Utilise AWS Bedrock (Claude)

3. **`pdf_loader`** (`src/pdf_loader.py`)
   - Extrait le texte des documents PDF de référence
   - Charge les garanties et documents techniques

4. **Interface Streamlit** (`app.py`)
   - Interface utilisateur mise à jour
   - Mode "Standard" vs "Amélioré"
   - Affichage des descriptions d'images
   - Affichage des scores de confiance
   - Affichage de la réponse client

## Workflow détaillé

### Étape 1: Sélection et préparation
```
Utilisateur → Sélectionne une réclamation → Données chargées
```

### Étape 2: Analyse des images (si présentes)
```
Images jointes → ImageAnalyzer → Descriptions détaillées
```

### Étape 3: Chargement des références
```
PDFs de garantie → pdf_loader → Texte de référence
```

### Étape 4: Classification améliorée
```
[Données réclamation + Descriptions images + Références] 
  → EnhancedSAVClassifier 
  → [Classification + Scores + Réponse client]
```

### Étape 5: Affichage
```
Résultats → Interface Streamlit → Visualisation complète
```

## Format de réponse IA

Le modèle IA retourne un JSON structuré:

```json
{
  "classification": {
    "type_litige": "Fonctionnement",
    "responsabilite": "Fabrication", 
    "solution": "Envoi Pieces",
    "precision_produit": "Moteur"
  },
  "confidence_scores": {
    "type_litige": 0.85,
    "responsabilite": 0.90,
    "solution": 0.75,
    "precision_produit": 0.95
  },
  "client_response": "Cher client, suite à l'analyse de votre réclamation..."
}
```

## Valeurs autorisées

### Type de litige
- `Fonctionnement`, `Produit Abimé`, `Manque`, `Non Conformité`, `Esthétique`, `Doublon`, `Prix`

### Responsabilité
- `Fournisseur`, `Fabrication`, `Client`, `Transport`, `Hors Garantie`, `Saisie`

### Solution
- `Envoi Pieces`, `Envoi Vitrage`, `Refabrication`, `Intervention SAV`

### Précision produit
- `Crémone/Serrure`, `Vitrage`, `Acc Quincaillerie`, `Moteur`

## Installation et exécution

### Prérequis
```bash
# Variables d'environnement (.env)
MODEL_ID=us.anthropic.claude-sonnet-4-6
AWS_REGION=eu-west-1
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
```

### Lancement
```bash
# Activer l'environnement virtuel
# Installer les dépendances
pip install -e .

# Lancer l'application
streamlit run app.py
```

### Test du workflow
```bash
python test_enhanced_workflow.py
```

## Structure des données

### Répertoire `data/`
```
data/
├── attachments/          # Images et PDFs joints
│   ├── *.jpg
│   ├── *.jpeg  
│   └── *.pdf
├── referentiel/         # Documents de référence
│   ├── garanties 2009 pdf.pdf
│   ├── GARANTIES CHARUEL 2023.V3.pdf
│   └── GARANTIES PORTAIL CLOTURE CLAUSTRA.V3.pdf
├── week11/              # Données semaine 11
└── week13/              # Données semaine 13
```

## Interface utilisateur

### Colonne gauche
- Détails de la réclamation
- Images et documents joints
- Description et souhait client

### Colonne droite
- **Mode d'analyse**: Standard vs Amélioré
- **Bouton "Lancer l'analyse IA"**
- **Résultats**:
  - Analyse des images (expandable)
  - Classification avec scores de confiance
  - Réponse à envoyer au client
  - Bouton "Copier la réponse"

## Avantages du système amélioré

1. **Analyse d'images** → Compréhension visuelle des problèmes
2. **Documents de référence** → Contexte des garanties
3. **Scores de confiance** → Transparence sur la fiabilité
4. **Réponse client prête** → Gain de temps pour le SAV
5. **Interface intuitive** → Tout en un seul écran

## Prochaines améliorations possibles

1. **Support multi-langues** → Réponses en plusieurs langues
2. **Historique des analyses** → Suivi des décisions
3. **Intégration CRM** → Envoi direct de la réponse
4. **Apprentissage continu** → Amélioration basée sur les retours
5. **Analytics** → Statistiques sur les types de réclamations