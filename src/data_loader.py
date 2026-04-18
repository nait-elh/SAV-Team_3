"""
data_loader.py — Chargement des réclamations SAV depuis les bases SQLite.

Week11 : data/week11/complaints_week11.db
Week13 : data/week13/complaints.db

Les arguments de chemin (complaints_path, linking_path, excel_path) sont
conservés pour compatibilité avec main.py et app.py, mais ignorés —
seul le dossier parent est utilisé pour localiser le fichier .db.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class Claim:
    """Représente une réclamation SAV."""
    id: str
    code_client: str
    type_produit: str
    num_commande: str
    reperes: str
    description: str
    souhait: str
    numero_ligne: str
    attachments: list[str] = field(default_factory=list)
    # Labels de référence (week13 uniquement)
    ref_type_litige: str = ""
    ref_responsabilite: str = ""
    ref_solution: str = ""
    ref_precision_produit: str = ""
    # Statut de traitement
    traite: int = 0


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _load_from_db(db_path: Path, week13: bool = False) -> list[Claim]:
    """Charge toutes les réclamations depuis une base SQLite."""
    if not db_path.exists():
        raise FileNotFoundError(f"Base de données introuvable : {db_path}")

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # Load all complaints
    cur.execute("SELECT * FROM complaints ORDER BY reference")
    rows = cur.fetchall()

    # Load all attachments into a dict {reference: [filename, ...]}
    cur.execute("SELECT reference, filename FROM attachments ORDER BY reference, filename")
    attachment_map: dict[str, list[str]] = {}
    for att_row in cur.fetchall():
        attachment_map.setdefault(att_row["reference"], []).append(att_row["filename"])

    con.close()

    claims: list[Claim] = []
    for row in rows:
        ref = row["reference"]
        description = row["description"] or ""
        if not description.strip():
            logger.warning("Réclamation ignorée (description vide) : %s", ref)
            continue

        claims.append(Claim(
            id=ref,
            code_client=row["codeClient"] or "",
            type_produit=row["typeProduit"] or "",
            num_commande=row["numCdeOrigine"] or "",
            reperes=row["reperesConernes"] or "",
            description=description,
            souhait=row["souhait"] or "",
            numero_ligne=row["numeroLigne"] or "",
            attachments=attachment_map.get(ref, []),
            ref_type_litige=row["typeLitige"] if week13 else "",
            ref_responsabilite=row["responsabilite"] if week13 else "",
            ref_solution=row["solution"] if week13 else "",
            ref_precision_produit=row["precisionProduit"] if week13 else "",
            traite=int(row["traite"]) if row["traite"] is not None else 0,
        ))

    logger.info("Chargé %d réclamations depuis %s", len(claims), db_path.name)
    return claims


# ---------------------------------------------------------------------------
# Week 11
# ---------------------------------------------------------------------------

def load_week11(
    complaints_path: Path,
    linking_path: Path,
) -> list[Claim]:
    """Charge les réclamations de la semaine 11 depuis la base SQLite."""
    db_path = complaints_path.parent / "complaints_week11.db"
    return _load_from_db(db_path, week13=False)


# ---------------------------------------------------------------------------
# Week 13
# ---------------------------------------------------------------------------

def load_week13(
    excel_path: Path,
    linking_path: Path,
) -> list[Claim]:
    """Charge les réclamations de la semaine 13 depuis la base SQLite."""
    db_path = excel_path.parent / "complaints.db"
    return _load_from_db(db_path, week13=True)
