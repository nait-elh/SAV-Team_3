# Atlantem SAV Classifier v2

Système d'analyse IA pour les réclamations SAV de menuiserie industrielle.

## 🚀 Fonctionnalités principales

### Workflow amélioré
1. **Sélection de réclamation** → Choix par ID client
2. **Analyse d'images** → Description automatique des images jointes
3. **Référence aux documents** → Utilisation des garanties PDF
4. **Classification IA** → 4 champs avec scores de confiance
5. **Réponse client** → Texte prêt à envoyer

### Modes d'analyse
- **Standard** → Classification basique
- **Amélioré** → Analyse complète avec images et réponse client

## 📋 Installation

### Prérequis
- Python 3.13+
- AWS Bedrock accès (Claude Sonnet 4-6)
- Variables d'environnement AWS configurées

### Configuration
```bash
# Copier le fichier d'environnement
cp .env.example .env

# Éditer .env avec vos credentials AWS
MODEL_ID=us.anthropic.claude-sonnet-4-6
AWS_REGION=eu-west-1
AWS_ACCESS_KEY_ID=votre_access_key
AWS_SECRET_ACCESS_KEY=votre_secret_key
```

### Installation des dépendances
```bash
pip install -e .
```

## 🖥️ Utilisation

### Application Streamlit
```bash
streamlit run app.py
```

### Interface
1. **Colonne gauche** → Détails de la réclamation
2. **Colonne droite** → Analyse IA
   - Sélectionner le mode "Amélioré"
   - Cliquer sur "🚀 Lancer l'analyse IA"
   - Consulter les résultats:
     - Analyse des images
     - Classification avec scores
     - Réponse pour le client

### Test du workflow
```bash
python test_enhanced_workflow.py
```

## 🏗️ Structure du projet

```
atlantem-sav-classifier-v2/
├── app.py                    # Interface Streamlit
├── main.py                   # Pipeline batch
├── src/
│   ├── classifier.py         # Classifieur standard
│   ├── enhanced_classifier.py # Classifieur amélioré
│   ├── image_analyzer.py     # Analyse d'images
│   ├── pdf_loader.py         # Chargement PDF
│   ├── data_loader.py        # Chargement données
│   ├── image_loader.py       # Chargement images
│   └── __init__.py
├── data/
│   ├── attachments/          # Images jointes
│   ├── referentiel/         # Documents de référence
│   ├── week11/              # Données semaine 11
│   └── week13/              # Données semaine 13
├── logs/                    # Journaux d'exécution
├── output/                  # Résultats CSV
└── requirements.txt         # Dépendances
```

## 🔧 Composants techniques

### EnhancedSAVClassifier
Orchestre le workflow complet:
- Analyse d'images via `ImageAnalyzer`
- Chargement des documents via `pdf_loader`
- Classification via AWS Bedrock
- Génération de réponse client

### ImageAnalyzer
Utilise AWS Bedrock pour:
- Décrire les images de réclamations
- Identifier les défauts visuels
- Analyser l'état des produits

### Prompt système
Le prompt guide le modèle pour:
- Classifier selon 4 critères
- Générer des scores de confiance
- Rédiger une réponse professionnelle
- Référencer les garanties applicables

## 📊 Format de sortie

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
  "client_response": "Texte de réponse..."
}
```

## 🎯 Valeurs autorisées

### Type de litige
- `Fonctionnement`, `Produit Abimé`, `Manque`, `Non Conformité`, `Esthétique`, `Doublon`, `Prix`

### Responsabilité  
- `Fournisseur`, `Fabrication`, `Client`, `Transport`, `Hors Garantie`, `Saisie`

### Solution
- `Envoi Pieces`, `Envoi Vitrage`, `Refabrication`, `Intervention SAV`

### Précision produit
- `Crémone/Serrure`, `Vitrage`, `Acc Quincaillerie`, `Moteur`

## 📈 Avantages

1. **Gain de temps** → Réponse client générée automatiquement
2. **Consistance** → Classification standardisée
3. **Transparence** → Scores de confiance visibles
4. **Contexte riche** → Images + documents de référence
5. **Interface intuitive** → Tout en un seul écran

## 🔄 Workflow complet

```
[Utilisateur sélectionne réclamation]
        ↓
[Clique "Lancer l'analyse IA"]
        ↓
[Analyse des images jointes]
        ↓  
[Chargement documents référence]
        ↓
[Classification IA améliorée]
        ↓
[Affichage résultats complets]
        ↓  
[Copy-paste réponse client]
```

## 📝 Documentation supplémentaire

- [Workflow amélioré](ENHANCED_WORKFLOW.md) → Détails techniques
- [Test du workflow](test_enhanced_workflow.py) → Exemple d'exécution

## 🤝 Contribution

1. Fork le projet
2. Créer une branche feature
3. Commit les changements
4. Push vers la branche
5. Ouvrir une Pull Request

## 📄 Licence

Propriétaire - Atlantem