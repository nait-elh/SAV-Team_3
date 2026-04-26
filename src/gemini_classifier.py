"""
gemini_classifier.py — Classification des réclamations SAV via Google Gemini API.

Utilise l'API Gemini (gratuite) pour classifier les réclamations.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Optional
import google.genai as genai

from src.data_loader import Claim
from src.image_loader import Attachment

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Valeurs autorisées
# ---------------------------------------------------------------------------

ALLOWED_VALUES: dict[str, list[str]] = {
    "type_litige": [
        "Fonctionnement", "Produit Abimé", "Manque",
        "Non Conformité", "Esthétique", "Doublon", "Prix",
    ],
    "responsabilite": [
        "Fournisseur", "Fabrication", "Client",
        "Transport", "Hors Garantie", "Saisie",
    ],
    "solution": [
        "Envoi Pieces", "Envoi Vitrage", "Refabrication", "Intervention SAV",
    ],
    "precision_produit": [
        "Crémone/Serrure", "Vitrage", "Acc Quincaillerie", "Moteur",
    ],
}

CONFIDENCE_THRESHOLD = 0.5
MAX_RETRIES = 3
RETRY_BASE_DELAY = 2  # secondes


# ---------------------------------------------------------------------------
# Résultat de classification
# ---------------------------------------------------------------------------

@dataclass
class ClassificationResult:
    """Résultat de la classification d'une réclamation."""
    claim_id: str
    type_litige: str = "Indéterminé"
    type_litige_confidence: float = 0.0
    responsabilite: str = "Indéterminé"
    responsabilite_confidence: float = 0.0
    solution: str = "Indéterminé"
    solution_confidence: float = 0.0
    precision_produit: str = "Indéterminé"
    precision_produit_confidence: float = 0.0
    error: str | None = None


# ---------------------------------------------------------------------------
# Prompt système
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """Tu es un expert SAV en menuiserie industrielle pour Atlantem.
Tu analyses des réclamations clients et tu les classifies selon 4 critères.
Tu réponds UNIQUEMENT avec un objet JSON valide, sans texte avant ni après, sans backticks.

Format de réponse attendu (exactement) :
{
  "type_litige": "...",
  "responsabilite": "...",
  "solution": "...",
  "precision_produit": "..."
}

Valeurs autorisées :
- type_litige      : Fonctionnement | Produit Abimé | Manque | Non Conformité | Esthétique | Doublon | Prix
- responsabilite   : Fournisseur | Fabrication | Client | Transport | Hors Garantie | Saisie
- solution         : Envoi Pieces | Envoi Vitrage | Refabrication | Intervention SAV
- precision_produit: Crémone/Serrure | Vitrage | Acc Quincaillerie | Moteur

Choisis toujours la valeur la plus probable parmi les valeurs autorisées.
"""


# ---------------------------------------------------------------------------
# Classifier Gemini
# ---------------------------------------------------------------------------

class GeminiSAVClassifier:
    """Classifie les réclamations SAV via Google Gemini API."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.client = genai.Client(api_key=api_key)
        logger.info("GeminiSAVClassifier initialisé — modèle : %s", model_name)

    def classify(self, claim: Claim, attachments: list[Attachment]) -> ClassificationResult:
        """
        Classifie une réclamation avec ses pièces jointes.

        Effectue jusqu'à MAX_RETRIES tentatives avec backoff exponentiel.
        """
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                raw_json = self._call_gemini(claim, attachments)
                return self._parse_response(claim.id, raw_json)
            except Exception as exc:
                if attempt < MAX_RETRIES:
                    delay = RETRY_BASE_DELAY ** attempt
                    logger.warning(
                        "Tentative %d/%d échouée pour %s (%s). Retry dans %ds.",
                        attempt, MAX_RETRIES, claim.id, exc, delay,
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        "Toutes les tentatives épuisées pour %s : %s", claim.id, exc
                    )
                    return ClassificationResult(
                        claim_id=claim.id,
                        error=f"Erreur Gemini après {MAX_RETRIES} tentatives : {exc}",
                    )

        # Ne devrait jamais être atteint
        return ClassificationResult(claim_id=claim.id, error="Erreur inattendue")

    def _call_gemini(self, claim: Claim, attachments: list[Attachment]) -> str:
        """Construit le message et appelle l'API Gemini."""
        
        # Texte de la réclamation
        text_block = (
            f"RÉCLAMATION:\n"
            f"ID: {claim.id}\n"
            f"Type de produit: {claim.type_produit}\n"
            f"Description: {claim.description}\n"
            f"Souhait client: {claim.souhait}\n"
        )
        if claim.reperes:
            text_block += f"Repères concernés: {claim.reperes}\n"
        
        # Ajouter le prompt système
        full_prompt = SYSTEM_PROMPT + "\n\n" + text_block
        
        # Préparer le contenu pour Gemini
        contents = [full_prompt]
        
        # Ajouter les images si disponibles
        for att in attachments:
            if att.mime_type == "image/jpeg":
                # Pour Gemini, nous devons créer un objet image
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

    def _parse_response(self, claim_id: str, raw: str) -> ClassificationResult:
        """Parse la réponse JSON de Gemini et valide les valeurs.

        Gère les deux formats possibles :
          - Format plat  : {"type_litige": "Fonctionnement", ...}
          - Format objet : {"type_litige": {"value": "Fonctionnement", ...}, ...}

        Supprime également les éventuels blocs ```json ... ``` avant le parsing.
        """
        # 1. Supprimer les backticks markdown (```json ... ``` ou ``` ... ```)
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            # Retirer la première ligne (```json ou ```) et la dernière (```)
            lines = cleaned.splitlines()
            # Supprimer la ligne d'ouverture et la ligne de fermeture si elle est ```
            start = 1
            end = len(lines)
            if lines[-1].strip() == "```":
                end -= 1
            cleaned = "\n".join(lines[start:end]).strip()

        # 2. Parser le JSON
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("JSON invalide pour %s : %s | Réponse : %s", claim_id, exc, raw[:200])
            return ClassificationResult(claim_id=claim_id, error=f"JSON invalide : {exc}")

        result = ClassificationResult(claim_id=claim_id)

        for field_name in ("type_litige", "responsabilite", "solution", "precision_produit"):
            raw_value = data.get(field_name)

            # Accepter les deux formats : valeur directe ou {"value": "..."}
            if isinstance(raw_value, dict):
                value = str(raw_value.get("value", "")).strip()
            elif raw_value is not None:
                value = str(raw_value).strip()
            else:
                logger.warning("Champ '%s' absent de la réponse pour %s", field_name, claim_id)
                continue

            # Validation de la valeur
            allowed = ALLOWED_VALUES.get(field_name, [])
            if value not in allowed:
                logger.warning(
                    "Valeur '%s' non autorisée pour '%s' (réclamation %s). Marqué Indéterminé.",
                    value, field_name, claim_id,
                )
                value = "Indéterminé"

            setattr(result, field_name, value)

        return result