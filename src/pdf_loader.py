"""
pdf_loader.py — Extraction de texte depuis les documents PDF de référence.

Charge et extrait le contenu textuel des documents de garantie pour l'analyse.
"""

from __future__ import annotations

import logging
from pathlib import Path

from pypdf import PdfReader

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: Path) -> str:
    """
    Extrait le texte d'un fichier PDF.

    Args:
        pdf_path: Chemin vers le fichier PDF.

    Returns:
        Texte extrait du PDF.
    """
    try:
        reader = PdfReader(pdf_path)
        text_parts = []
        
        for page_num, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            if text.strip():
                text_parts.append(f"--- Page {page_num} ---\n{text}")
        
        full_text = "\n\n".join(text_parts)
        logger.info("PDF extrait : %s (%d pages, %d caractères)", 
                   pdf_path.name, len(reader.pages), len(full_text))
        return full_text
    
    except Exception as exc:
        logger.error("Erreur lors de l'extraction du PDF %s : %s", pdf_path.name, exc)
        return ""


def load_reference_documents(referentiel_dir: Path) -> dict[str, str]:
    """
    Charge tous les documents PDF de référence depuis le répertoire.

    Args:
        referentiel_dir: Répertoire contenant les PDFs de référence.

    Returns:
        Dictionnaire {nom_fichier: contenu_texte}.
    """
    documents = {}
    
    if not referentiel_dir.exists():
        logger.warning("Répertoire de référence introuvable : %s", referentiel_dir)
        return documents
    
    pdf_files = list(referentiel_dir.glob("*.pdf"))
    logger.info("Chargement de %d documents de référence depuis %s", 
               len(pdf_files), referentiel_dir)
    
    for pdf_path in pdf_files:
        text = extract_text_from_pdf(pdf_path)
        if text:
            documents[pdf_path.name] = text
    
    logger.info("Documents de référence chargés : %d", len(documents))
    return documents
