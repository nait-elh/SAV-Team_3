"""
enhanced_classifier.py — Enhanced classification system with image analysis and document reference.

Workflow:
1. Analyze images with ImageAnalyzer to get descriptions
2. Load reference documents (PDFs) for context
3. Pass everything to an enhanced classifier that generates:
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

import boto3
from botocore.exceptions import ClientError

from src.data_loader import Claim
from src.image_loader import Attachment, resolve_attachments
from src.image_analyzer import ImageAnalyzer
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
# Enhanced Classifier
# ---------------------------------------------------------------------------

class EnhancedSAVClassifier:
    """Enhanced classifier with image analysis and document reference."""
    
    def __init__(self, model_id: str, aws_region: str, referentiel_dir: Path) -> None:
        self.model_id = model_id
        self.client = boto3.client("bedrock-runtime", region_name=aws_region)
        self.image_analyzer = ImageAnalyzer(model_id, aws_region)
        self.reference_documents = load_reference_documents(referentiel_dir)
        logger.info("EnhancedSAVClassifier initialisé — modèle : %s, région : %s", model_id, aws_region)
        logger.info("Documents de référence chargés : %d", len(self.reference_documents))
    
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
                image_analyses = self.image_analyzer.analyze_images(image_attachments)
                result.image_descriptions = [analysis.description for analysis in image_analyses 
                                            if analysis.description and not analysis.error]
            
            # Step 2: Prepare reference documents context
            reference_context = self._prepare_reference_context()
            
            # Step 3: Call enhanced Bedrock API
            raw_json = self._call_enhanced_bedrock(claim, attachments, result.image_descriptions, reference_context)
            
            # Step 4: Parse response
            return self._parse_enhanced_response(claim.id, raw_json, result)
            
        except Exception as exc:
            logger.error("Erreur lors de l'analyse améliorée pour %s : %s", claim.id, exc)
            result.error = f"Erreur lors de l'analyse améliorée : {exc}"
            return result
    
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
    
    def _call_enhanced_bedrock(self, claim: Claim, attachments: list[Attachment], 
                              image_descriptions: list[str], reference_context: str) -> str:
        """Call Bedrock with enhanced prompt including image analysis and reference documents."""
        
        # Build content with text, images, and reference context
        content: list[dict] = []
        
        # Add reference context first
        content.append({
            "type": "text",
            "text": reference_context
        })
        
        # Add claim information
        text_block = (
            f"RÉCLAMATION CLIENT:\n"
            f"ID: {claim.id}\n"
            f"Client: {claim.code_client}\n"
            f"Type de produit: {claim.type_produit}\n"
            f"Numéro de commande: {claim.num_commande}\n"
            f"Repères concernés: {claim.reperes}\n"
            f"Description du problème: {claim.description}\n"
            f"Souhait du client: {claim.souhait}\n"
        )
        
        # Add image descriptions if available
        if image_descriptions:
            text_block += "\nANALYSE DES IMAGES:\n"
            for i, desc in enumerate(image_descriptions, 1):
                text_block += f"Image {i}: {desc}\n"
        
        content.append({"type": "text", "text": text_block})
        
        # Add actual images (Bedrock can process them)
        for att in attachments:
            if att.mime_type == "image/jpeg":
                content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": att.mime_type,
                        "data": att.data_b64,
                    },
                })
            elif att.mime_type == "application/pdf":
                content.append({
                    "type": "text",
                    "text": f"[Document PDF joint : {att.filename}]",
                })
        
        # Enhanced system prompt
        system_prompt = """Tu es un expert SAV en menuiserie industrielle pour Atlantem.
Tu analyses des réclamations clients avec les images jointes et les documents de référence (garanties).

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
        
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [{"role": "user", "content": content}],
        }
        
        try:
            response = self.client.invoke_model(
                modelId=self.model_id,
                body=json.dumps(body),
                contentType="application/json",
                accept="application/json",
            )
            
            response_body = json.loads(response["body"].read())
            return response_body["content"][0]["text"]
            
        except ClientError as exc:
            logger.error("Erreur Bedrock pour %s : %s", claim.id, exc)
            raise
    
    def _parse_enhanced_response(self, claim_id: str, raw: str, 
                                 result: EnhancedClassificationResult) -> EnhancedClassificationResult:
        """Parse the enhanced JSON response from Bedrock."""
        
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