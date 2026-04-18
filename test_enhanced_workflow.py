"""
Test script for the enhanced workflow.
This demonstrates the complete workflow:
1. Load a complaint
2. Analyze images if present
3. Load reference documents
4. Generate classification and client response
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Add src to path
import sys
sys.path.append('.')

from src.data_loader import Claim
from src.image_loader import resolve_attachments
from src.enhanced_classifier import EnhancedSAVClassifier

def test_enhanced_workflow():
    """Test the enhanced workflow with a sample complaint."""
    
    # Configuration
    model_id = os.environ.get("MODEL_ID", "us.anthropic.claude-sonnet-4-6")
    aws_region = os.environ.get("AWS_REGION", "eu-west-1")
    
    # Paths
    data_dir = Path("data")
    attachments_dir = data_dir / "attachments"
    referentiel_dir = data_dir / "referentiel"
    
    # Create a sample complaint (you can replace with actual data)
    sample_claim = Claim(
        id="R20260323001",
        code_client="CLIENT001",
        type_produit="Portail coulissant",
        num_commande="CMD12345",
        reperes="Poteau gauche, moteur",
        description="Le portail ne se ferme pas complètement. Il s'arrête à 10 cm de la fin.",
        souhait="Réparation ou remplacement du moteur",
        numero_ligne="1",
        attachments=["00d2466880f41b570d377a09ae64ac9f.jpg"],  # Sample image
        traite=0
    )
    
    print("=" * 60)
    print("TEST DU WORKFLOW AMÉLIORÉ")
    print("=" * 60)
    print(f"Réclamation: {sample_claim.id}")
    print(f"Client: {sample_claim.code_client}")
    print(f"Produit: {sample_claim.type_produit}")
    print(f"Description: {sample_claim.description}")
    print(f"Souhait: {sample_claim.souhait}")
    print(f"Pièces jointes: {len(sample_claim.attachments)}")
    print("-" * 60)
    
    try:
        # Initialize enhanced classifier
        print("Initialisation du classifieur amélioré...")
        classifier = EnhancedSAVClassifier(model_id, aws_region, referentiel_dir)
        
        # Resolve attachments
        print("Chargement des pièces jointes...")
        attachments = resolve_attachments(sample_claim.attachments, attachments_dir)
        print(f"Pièces jointes chargées: {len(attachments)}")
        
        # Run enhanced classification
        print("Lancement de l'analyse améliorée...")
        result = classifier.classify(sample_claim, attachments)
        
        print("\n" + "=" * 60)
        print("RÉSULTATS DE L'ANALYSE AMÉLIORÉE")
        print("=" * 60)
        
        if result.error:
            print(f"❌ Erreur: {result.error}")
        else:
            print("✅ Analyse réussie!")
            print("\n📊 CLASSIFICATION:")
            print(f"  Type de litige: {result.type_litige}")
            print(f"  Responsabilité: {result.responsabilite}")
            print(f"  Solution: {result.solution}")
            print(f"  Précision produit: {result.precision_produit}")
            
            print("\n📈 SCORES DE CONFIANCE:")
            for field, score in result.confidence_scores.items():
                percent = int(score * 100)
                print(f"  {field}: {percent}%")
            
            print("\n📸 ANALYSE DES IMAGES:")
            if result.image_descriptions:
                for i, desc in enumerate(result.image_descriptions, 1):
                    print(f"  Image {i}: {desc[:100]}...")
            else:
                print("  Aucune image analysée")
            
            print("\n📝 RÉPONSE POUR LE CLIENT:")
            print("-" * 40)
            print(result.client_response[:500] + "..." if len(result.client_response) > 500 else result.client_response)
            print("-" * 40)
            
    except Exception as e:
        print(f"❌ Erreur lors du test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_enhanced_workflow()