"""
image_analyzer.py — Analyse des images avec description détaillée via AWS Bedrock.

Utilise Claude pour générer des descriptions détaillées des images de réclamations SAV.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import boto3
from botocore.exceptions import ClientError

from src.image_loader import Attachment

logger = logging.getLogger(__name__)


@dataclass
class ImageAnalysis:
    """Résultat de l'analyse d'une image."""
    filename: str
    description: str
    error: str | None = None


class ImageAnalyzer:
    """Analyse les images de réclamations SAV pour extraire des descriptions détaillées."""

    def __init__(self, model_id: str, aws_region: str) -> None:
        self.model_id = model_id
        self.client = boto3.client("bedrock-runtime", region_name=aws_region)
        logger.info("ImageAnalyzer initialisé — modèle : %s, région : %s", model_id, aws_region)

    def analyze_image(self, attachment: Attachment) -> ImageAnalysis:
        """
        Analyse une image et retourne une description détaillée.

        Args:
            attachment: Pièce jointe à analyser (doit être une image).

        Returns:
            ImageAnalysis avec la description ou une erreur.
        """
        if attachment.mime_type != "image/jpeg":
            return ImageAnalysis(
                filename=attachment.filename,
                description="",
                error="Format non supporté pour l'analyse d'image",
            )

        try:
            description = self._call_bedrock(attachment)
            logger.info("Image analysée : %s", attachment.filename)
            return ImageAnalysis(
                filename=attachment.filename,
                description=description,
            )
        except (ClientError, Exception) as exc:
            logger.error("Erreur lors de l'analyse de %s : %s", attachment.filename, exc)
            return ImageAnalysis(
                filename=attachment.filename,
                description="",
                error=str(exc),
            )

    def _call_bedrock(self, attachment: Attachment) -> str:
        """Appelle Bedrock pour analyser l'image."""
        system_prompt = """Tu es un expert en analyse d'images pour le service après-vente (SAV) d'une entreprise de menuiserie industrielle.

Analyse l'image fournie et décris en détail :
1. Le type de produit visible (fenêtre, porte, portail, clôture, etc.)
2. Les défauts ou problèmes visibles (dommages, défauts esthétiques, problèmes de fonctionnement, etc.)
3. L'état général du produit
4. Tout élément pertinent pour comprendre la réclamation du client

Sois précis et factuel. Si l'image ne montre pas clairement un problème, indique-le."""

        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": attachment.mime_type,
                    "data": attachment.data_b64,
                },
            },
            {
                "type": "text",
                "text": "Analyse cette image de réclamation SAV et décris ce que tu observes.",
            },
        ]

        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "system": system_prompt,
            "messages": [{"role": "user", "content": content}],
        }

        response = self.client.invoke_model(
            modelId=self.model_id,
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json",
        )

        response_body = json.loads(response["body"].read())
        return response_body["content"][0]["text"]

    def analyze_images(self, attachments: list[Attachment]) -> list[ImageAnalysis]:
        """
        Analyse plusieurs images.

        Args:
            attachments: Liste de pièces jointes à analyser.

        Returns:
            Liste d'ImageAnalysis.
        """
        results = []
        for att in attachments:
            if att.mime_type == "image/jpeg":
                result = self.analyze_image(att)
                results.append(result)
        return results
