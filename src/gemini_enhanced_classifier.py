"""
gemini_enhanced_classifier.py — Enhanced classification system with image analysis and document reference using Gemini.

Workflow:
1. Analyze images with Gemini to get descriptions
2. Load reference documents (PDFs) for context
3. Pass everything to Gemini to generate:
   - Classification (4 fields)
   - Response to send to client
   - Confidence scores
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import google.genai as genai

from src.data_loader import Claim
from src.image_loader import Attachment, resolve_attachments
from src.pdf_loader import load_reference_documents

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Enhanced Result
# ---------------------------------------------------------------------------

@dataclass
class EnhancedClassificationResult:
    """Enhanced result with image analysis and client response."""
    claim_id: str
    # Classification fields
    type_litige: str = "Indéterminé"
    responsabilite: str = "Indéterminé"
    solution: str = "Indéterminé"
    precision_produit: str = "Indéterminé"
    # Image analysis results
    image_descriptions: list[str] = None
    # Client response
    client_response: str = ""
    # Confidence scores
    confidence_scores: dict[str, float] = None
    # Errors
    error: str | None = None
    
    def __post_init__(self):
        if self.image_descriptions is None:
            self.image_descriptions = []
        if self.confidence_scores is None:
            self.confidence_scores = {}


# ---------------------------------------------------------------------------
# Enhanced Gemini Classifier
# ---------------------------------------------------------------------------

class EnhancedGeminiSAVClassifier:
    """Enhanced classifier with image analysis and document reference using Gemini."""
    
    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash", referentiel_dir: Optional[Path] = None) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.client = genai.Client(api_key=api_key)
        
        # Charger les documents de référence si disponible
        self.reference_documents = {}
        if referentiel_dir and referentiel_dir.exists():
            self.reference_documents = load_reference_documents(referentiel_dir)
            logger.info("Documents de référence chargés : %d", len(self.reference_documents))
        
        logger.info("EnhancedGeminiSAVClassifier initialisé — modèle : %s", model_name)
    
    def classify(self, claim: Claim, attachments: list[Attachment]) -> EnhancedClassificationResult:
        """
        Enhanced classification workflow:
        1. Analyze images if present
        2. Load reference documents
        3. Generate classification and client response
        """
        result = EnhancedClassificationResult(claim_id=claim.id)
        
        try:
            # Step 1: Analyze images
            image_attachments = [att for att in attachments if att.mime_type == "image/jpeg"]
            if image_attachments:
                logger.info("Analyse de %d images pour la réclamation %s", len(image_attachments), claim.id)
                result.image_descriptions = self._analyze_images(image_attachments)
            
            # Step 2: Prepare reference documents context
            reference_context = self._prepare_reference_context()
            
            # Step 3: Call enhanced Gemini API
            raw_json = self._call_enhanced_gemini(claim, attachments, result.image_descriptions, reference_context)
            
            # Step 4: Parse response
            return self._parse_enhanced_response(claim.id, raw_json, result)
            
        except Exception as exc:
            logger.error("Erreur lors de l'analyse améliorée pour %s : %s", claim.id, exc)
            result.error = f"Erreur lors de l'analyse améliorée : {exc}"
            return result
    
    def _analyze_images(self, attachments: list[Attachment]) -> list[str]:
        """Analyze images and return descriptions."""
        descriptions = []
        
        for att in attachments:
            if att.mime_type == "image/jpeg":
                try:
                    # Charger l'image
                    import PIL.Image
                    import io
                    img_data = io.BytesIO(att.raw_bytes)
                    img = PIL.Image.open(img_data)
                    
                    # Prompt pour l'analyse d'image
                    image_prompt = """Analyse cette image de réclamation SAV pour une entreprise de menuiserie industrielle.
Décris :
1. Le type de produit visible (fenêtre, porte, portail, clôture, etc.)
2. Les défauts ou problèmes visibles
3. L'état général du produit
4. Tout élément pertinent pour comprendre la réclamation

Sois précis et factuel."""
                    
                    # Appeler Gemini avec l'image
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=[image_prompt, img]
                    )
                    descriptions.append(response.text)
                    logger.info("Image analysée : %s", att.filename)
                    
                except Exception as exc:
                    logger.error("Erreur lors de l'analyse de l'image %s : %s", att.filename, exc)
                    descriptions.append(f"Erreur d'analyse pour {att.filename}")
        
        return descriptions
    
    def _prepare_reference_context(self) -> str:
        """Prepare reference documents context for the prompt."""
        if not self.reference_documents:
            return "Aucun document de référence disponible."
        
        context_parts = ["DOCUMENTS DE RÉFÉRENCE (GARANTIES):"]
        for doc_name, content in self.reference_documents.items():
            # Truncate long documents to keep prompt manageable
            truncated_content = content[:5000] + "..." if len(content) > 5000 else content
            context_parts.append(f"\n--- {doc_name} ---\n{truncated_content}")
        
        return "\n".join(context_parts)
    
    def _call_enhanced_gemini(self, claim: Claim, attachments: list[Attachment], 
                              image_descriptions: list[str], reference_context: str) -> str:
        """Call Gemini with enhanced prompt including image analysis and reference documents."""
        
        # Construire le prompt complet
        prompt = f"""{reference_context}

RÉCLAMATION CLIENT:
ID: {claim.id}
Client: {claim.code_client}
Type de produit: {claim.type_produit}
Numéro de commande: {claim.num_commande}
Repères concernés: {claim.reperes}
Description du problème: {claim.description}
Souhait du client: {claim.souhait}

ANALYSE DES IMAGES:
"""
        
        # Ajouter les descriptions d'images
        if image_descriptions:
            for i, desc in enumerate(image_descriptions, 1):
                prompt += f"Image {i}: {desc}\n"
        else:
            prompt += "Aucune image analysée.\n"
        
        # Ajouter le prompt système
        prompt += """
INSTRUCTIONS:
Tu es un expert SAV en menuiserie industrielle pour Atlantem.
Tu dois fournir:
1. Une classification selon 4 critères (utilise les valeurs autorisées)
2. Une réponse à envoyer au client (professionnelle, claire, basée sur les garanties)
3. Des scores de confiance pour chaque classification

Format de réponse attendu (JSON exact):
{
  "classification": {
    "type_litige": "...",
    "responsabilite": "...", 
    "solution": "...",
    "precision_produit": "..."
  },
  "confidence_scores": {
    "type_litige": 0.0-1.0,
    "responsabilite": 0.0-1.0,
    "solution": 0.0-1.0,
    "precision_produit": 0.0-1.0
  },
  "client_response": "Texte de la réponse à envoyer au client..."
}

Valeurs autorisées pour la classification:
- type_litige: Fonctionnement | Produit Abimé | Manque | Non Conformité | Esthétique | Doublon | Prix
- responsabilite: Fournisseur | Fabrication | Client | Transport | Hors Garantie | Saisie
- solution: Envoi Pieces | Envoi Vitrage | Refabrication | Intervention SAV
- precision_produit: Crémone/Serrure | Vitrage | Acc Quincaillerie | Moteur

Pour la réponse client:
- Sois professionnel et empathique
- Mentionne les garanties applicables si pertinent
- Propose des solutions concrètes
- Indique les prochaines étapes
"""
        
        # Préparer le contenu avec images si disponibles
        contents = [prompt]
        for att in attachments:
            if att.mime_type == "image/jpeg":
                import PIL.Image
                import io
                img_data = io.BytesIO(att.raw_bytes)
                img = PIL.Image.open(img_data)
                contents.append(img)
        
        # Appeler Gemini
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=contents
        )
        
        return response.text
    
    def _parse_enhanced_response(self, claim_id: str, raw: str, 
                                 result: EnhancedClassificationResult) -> EnhancedClassificationResult:
        """Parse the enhanced JSON response from Gemini."""
        
        # Clean the response
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            start = 1
            end = len(lines)
            if lines[-1].strip() == "```":
                end -= 1
            cleaned = "\n".join(lines[start:end]).strip()
        
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("JSON invalide pour %s : %s | Réponse : %s", claim_id, exc, raw[:200])
            result.error = f"JSON invalide : {exc}"
            return result
        
        # Extract classification
        classification = data.get("classification", {})
        if classification:
            result.type_litige = str(classification.get("type_litige", "Indéterminé")).strip()
            result.responsabilite = str(classification.get("responsabilite", "Indéterminé")).strip()
            result.solution = str(classification.get("solution", "Indéterminé")).strip()
            result.precision_produit = str(classification.get("precision_produit", "Indéterminé")).strip()
        
        # Extract confidence scores
        confidence_scores = data.get("confidence_scores", {})
        if confidence_scores:
            result.confidence_scores = {
                "type_litige": float(confidence_scores.get("type_litige", 0.0)),
                "responsabilite": float(confidence_scores.get("responsabilite", 0.0)),
                "solution": float(confidence_scores.get("solution", 0.0)),
                "precision_produit": float(confidence_scores.get("precision_produit", 0.0)),
            }
        
        # Extract client response
        result.client_response = str(data.get("client_response", "")).strip()
        
        return result