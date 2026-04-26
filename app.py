"""
app.py — Interface "Conseiller SAV" pour Atlantem.

Lancement :
    streamlit run app.py
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration de la page
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Atlantem SAV Intelligence",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Chemins des données
# ---------------------------------------------------------------------------

DATA_DIR        = Path("data")
ATTACHMENTS_DIR = DATA_DIR / "attachments"

WEEK11_COMPLAINTS = DATA_DIR / "week11" / "CustomerComplaints_Week11.CSV"
WEEK11_LINKING    = DATA_DIR / "week11" / "FilesLinkingTable_Week11.CSV"
WEEK13_EXCEL      = DATA_DIR / "week13" / "Reclamations_Digit_20260323-20260327.xlsx"
WEEK13_LINKING    = DATA_DIR / "week13" / "Lien_Reclamation_PJ_20260323-20260327.CSV"

DB_WEEK11 = DATA_DIR / "week11" / "complaints_week11.db"
DB_WEEK13 = DATA_DIR / "week13" / "complaints.db"


# ---------------------------------------------------------------------------
# DB helper — mark a complaint as dealt with
# ---------------------------------------------------------------------------

def mark_as_traite(claim_id: str) -> None:
    """Set traite=1 for the given reference in the correct DB."""
    db = DB_WEEK13 if claim_id.startswith("R202603") and int(claim_id[1:9]) >= 20260323 and int(claim_id[1:9]) <= 20260327 else DB_WEEK11
    # Simpler: try both DBs
    for db_path in [DB_WEEK13, DB_WEEK11]:
        con = sqlite3.connect(db_path)
        cur = con.cursor()
        cur.execute("UPDATE complaints SET traite = 1 WHERE reference = ?", (claim_id,))
        changed = cur.rowcount
        con.commit()
        con.close()
        if changed:
            break
    # Clear cache so the list refreshes
    load_all_claims.clear()


# ---------------------------------------------------------------------------
# Chargement des données (mis en cache)
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Chargement des réclamations…")
def load_all_claims() -> list:
    """Charge toutes les réclamations (Week 11 + Week 13) et les trie chronologiquement."""
    from src.data_loader import load_week11, load_week13
    from datetime import datetime
    import re
    
    # Charger les deux semaines
    claims_w11 = load_week11(WEEK11_COMPLAINTS, WEEK11_LINKING)
    claims_w13 = load_week13(WEEK13_EXCEL, WEEK13_LINKING)
    all_claims = claims_w11 + claims_w13
    
    def extract_date_from_id(claim_id: str) -> tuple:
        """Extrait date et index depuis l'ID (ex: R20260323001 -> (2026-03-23, 1))"""
        match = re.match(r'R(\d{8})(\d{3})', claim_id)
        if match:
            date_str, index_str = match.groups()
            try:
                # Format YYYYMMDD -> datetime
                date = datetime.strptime(date_str, '%Y%m%d')
                index = int(index_str)
                return (date, index)
            except ValueError:
                pass
        # Fallback : date très ancienne pour les IDs non conformes
        return (datetime(1900, 1, 1), 0)
    
    # Trier par date puis par index (plus ancien au plus récent)
    all_claims.sort(key=lambda c: extract_date_from_id(c.id))
    
    return all_claims


# ---------------------------------------------------------------------------
# Initialisation du classifier (une seule instance)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner="Initialisation du modèle Gemini…")
def get_classifier():
    from src.gemini_classifier import GeminiSAVClassifier
    api_key = os.environ.get("GEMINI_API_KEY", "")
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        raise ValueError("GEMINI_API_KEY non configuré dans .env")
    return GeminiSAVClassifier(api_key=api_key, model_name=model_name)

@st.cache_resource(show_spinner="Initialisation du modèle Gemini amélioré…")
def get_enhanced_classifier():
    from src.gemini_enhanced_classifier import EnhancedGeminiSAVClassifier
    api_key = os.environ.get("GEMINI_API_KEY", "")
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        raise ValueError("GEMINI_API_KEY non configuré dans .env")
    referentiel_dir = DATA_DIR / "referentiel"
    return EnhancedGeminiSAVClassifier(api_key=api_key, model_name=model_name, referentiel_dir=referentiel_dir)


# ---------------------------------------------------------------------------
# CSS personnalisé
# ---------------------------------------------------------------------------

st.markdown("""
<style>
    .claim-card {
        background: #f8f9fa;
        border-left: 4px solid #0066cc;
        border-radius: 6px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
    }
    .result-card {
        background: #ffffff;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
        box-shadow: 0 1px 4px rgba(0,0,0,0.06);
    }
    .result-label {
        font-size: 0.75rem;
        color: #666;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.3rem;
    }
    .result-value {
        font-size: 1.1rem;
        font-weight: 700;
        color: #0066cc;
    }
    .ref-badge {
        font-size: 0.72rem;
        color: #888;
        margin-top: 0.2rem;
    }
    .section-title {
        font-size: 0.85rem;
        font-weight: 600;
        color: #444;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-bottom: 0.5rem;
    }
    .confidence-high {
        color: #10b981;
    }
    .confidence-medium {
        color: #f59e0b;
    }
    .confidence-low {
        color: #ef4444;
    }
    .client-response {
        background: #f0f8ff;
        border: 1px solid #cce5ff;
        border-radius: 8px;
        padding: 1.2rem;
        margin-top: 0.5rem;
        line-height: 1.6;
    }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# En-tête principal
# ---------------------------------------------------------------------------

st.title("🛠️ Atlantem SAV Intelligence")
st.caption("Analyse automatique des réclamations menuiserie industrielle")

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("📋 Réclamations")

    claims = load_all_claims()

    # ── Filters ──────────────────────────────────────────────────────────────
    search = st.text_input("🔍 Recherche par ID client", placeholder="ex: PRM049005")

    show_traite = st.checkbox("Afficher les réclamations traitées", value=False)

    filtered = claims
    if not show_traite:
        filtered = [c for c in filtered if c.traite == 0]
    if search.strip():
        filtered = [c for c in filtered if search.strip().lower() in c.code_client.lower()]

    # counts
    total_undealt = sum(1 for c in claims if c.traite == 0)
    total_dealt   = sum(1 for c in claims if c.traite == 1)
    st.caption(f"🟠 {total_undealt} à traiter · ✅ {total_dealt} traitées")

    if not filtered:
        st.warning("Aucune réclamation trouvée.")
        st.stop()

    # Selectbox
    def format_claim_option(claim):
        from datetime import datetime
        import re
        match = re.match(r'R(\d{8})(\d{3})', claim.id)
        if match:
            date_str = match.groups()[0]
            try:
                date = datetime.strptime(date_str, '%Y%m%d')
                date_formatted = date.strftime('%d/%m/%Y')
                prefix = "✅ " if claim.traite else ""
                return f"{prefix}{date_formatted} • {claim.id} • {claim.type_produit}"
            except ValueError:
                pass
        prefix = "✅ " if claim.traite else ""
        return f"{prefix}{claim.id} • {claim.type_produit}"

    options = {format_claim_option(c): c for c in filtered}
    selected_label = st.selectbox(
        f"{len(filtered)} réclamation(s) (chronologique)",
        list(options.keys()),
        label_visibility="visible",
    )
    claim = options[selected_label]

    st.divider()
    st.caption(f"Modèle : `{os.environ.get('GEMINI_MODEL', 'gemini-2.5-flash')}`")
    st.caption(f"API : Google Gemini")


# ---------------------------------------------------------------------------
# Layout principal : colonne gauche (détails) | colonne droite (IA)
# ---------------------------------------------------------------------------

col_left, col_right = st.columns([3, 2], gap="large")

# ── Colonne gauche : détails de la réclamation ──────────────────────────────

with col_left:

    # Détails
    st.markdown('<p class="section-title">Détails de la réclamation</p>', unsafe_allow_html=True)

    st.markdown(f"""
    <div class="claim-card">
        <b>ID</b> &nbsp; <code>{claim.id}</code><br>
        <b>Client</b> &nbsp; {claim.code_client or "—"}<br>
        <b>Type de produit</b> &nbsp; {claim.type_produit or "—"}<br>
        <b>N° commande</b> &nbsp; {claim.num_commande or "—"}<br>
        <b>Repères</b> &nbsp; {claim.reperes or "—"}
    </div>
    """, unsafe_allow_html=True)

    # ── Statut traitement ─────────────────────────────────────────────────────
    if claim.traite:
        st.success("✅ Cette réclamation a été traitée.")
    else:
        if st.button("✅ Marquer comme traitée", type="primary"):
            mark_as_traite(claim.id)
            st.rerun()

    # ── Galerie d'images ──────────────────────────────────────────────────────

    if claim.attachments:
        st.markdown('<p class="section-title">📸 Images associées</p>', unsafe_allow_html=True)
        
        # Filtrer uniquement les images
        image_files = [f for f in claim.attachments 
                      if Path(f).suffix.lower() in ('.jpg', '.jpeg', '.png')]
        
        if image_files:
            # Afficher en galerie (max 3 colonnes)
            cols = st.columns(min(len(image_files), 3))
            for i, filename in enumerate(image_files):
                file_path = ATTACHMENTS_DIR / filename
                with cols[i % len(cols)]:
                    try:
                        st.image(str(file_path), caption=filename, use_container_width=True)
                    except Exception as e:
                        st.warning(f"Erreur image `{filename}` : {e}")
        
        # PDFs séparément
        pdf_files = [f for f in claim.attachments 
                    if Path(f).suffix.lower() == '.pdf']
        if pdf_files:
            st.markdown('<p class="section-title">📄 Documents PDF</p>', unsafe_allow_html=True)
            for filename in pdf_files:
                file_path = ATTACHMENTS_DIR / filename
                if file_path.exists():
                    with open(file_path, "rb") as f:
                        pdf_bytes = f.read()
                    st.download_button(
                        label=f"📄 Télécharger {filename}",
                        data=pdf_bytes,
                        file_name=filename,
                        mime="application/pdf",
                    )
                else:
                    st.warning(f"PDF introuvable : `{filename}`")

    st.markdown("**📝 Description**")
    st.markdown(
        f'<div style="background:#fff;border:1px solid #ddd;border-radius:6px;'
        f'padding:0.9rem 1rem;font-size:0.97rem;line-height:1.6;">'
        f'{claim.description}</div>',
        unsafe_allow_html=True,
    )

    if claim.souhait:
        st.markdown("**💬 Souhait client**")
        st.info(claim.souhait)

    # Labels de référence (week13)
    if any([claim.ref_type_litige, claim.ref_responsabilite,
            claim.ref_solution, claim.ref_precision_produit]):
        with st.expander("📌 Labels de référence (humain)", expanded=False):
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Type litige",      claim.ref_type_litige      or "—")
            r2.metric("Responsabilité",   claim.ref_responsabilite   or "—")
            r3.metric("Solution",         claim.ref_solution         or "—")
            r4.metric("Précision produit",claim.ref_precision_produit or "—")


# ── Colonne droite : analyse IA améliorée ───────────────────────────────────

with col_right:
    st.markdown('<p class="section-title">🤖 Analyse IA Améliorée</p>', unsafe_allow_html=True)
    
    # Mode sélection
    analysis_mode = st.radio(
        "Mode d'analyse:",
        ["Standard", "Amélioré (avec analyse d'images et réponse client)"],
        index=1,
        horizontal=True
    )
    
    use_enhanced = analysis_mode == "Amélioré (avec analyse d'images et réponse client)"

    # Bouton d'analyse
    run_analysis = st.button(
        "🚀 Lancer l'analyse IA",
        type="primary",
        use_container_width=True,
    )

    # Clé de session pour stocker le résultat par réclamation
    result_key = f"result_{claim.id}"
    enhanced_result_key = f"enhanced_result_{claim.id}"

    if run_analysis:
        from src.image_loader import resolve_attachments

        with st.spinner("Analyse en cours…"):
            try:
                if use_enhanced:
                    classifier = get_enhanced_classifier()
                    attachments = resolve_attachments(claim.attachments, ATTACHMENTS_DIR)
                    result = classifier.classify(claim, attachments)
                    st.session_state[enhanced_result_key] = result
                    # Clear standard result if exists
                    st.session_state.pop(result_key, None)
                else:
                    classifier = get_classifier()
                    attachments = resolve_attachments(claim.attachments, ATTACHMENTS_DIR)
                    result = classifier.classify(claim, attachments)
                    st.session_state[result_key] = result
                    # Clear enhanced result if exists
                    st.session_state.pop(enhanced_result_key, None)
            except Exception as exc:
                st.error(f"❌ Erreur lors de l'analyse : {exc}")
                st.session_state.pop(result_key, None)
                st.session_state.pop(enhanced_result_key, None)

    # Affichage du résultat
    result = st.session_state.get(result_key)
    enhanced_result = st.session_state.get(enhanced_result_key)

    if enhanced_result is not None:
        if enhanced_result.error:
            st.error(f"❌ Erreur Gemini : {enhanced_result.error}")
        else:
            st.success("✅ Analyse améliorée terminée avec succès")
            st.divider()
            
            # Afficher les descriptions d'images si disponibles
            if enhanced_result.image_descriptions:
                with st.expander("📸 Analyse des images", expanded=True):
                    for i, desc in enumerate(enhanced_result.image_descriptions, 1):
                        st.markdown(f"**Image {i}:**")
                        st.info(desc)
            
            # Cards des 4 champs avec scores de confiance
            fields = [
                ("⚖️ Type de litige",    enhanced_result.type_litige,       claim.ref_type_litige,
                 enhanced_result.confidence_scores.get("type_litige", 0.0)),
                ("👤 Responsabilité",    enhanced_result.responsabilite,    claim.ref_responsabilite,
                 enhanced_result.confidence_scores.get("responsabilite", 0.0)),
                ("🔧 Solution",          enhanced_result.solution,          claim.ref_solution,
                 enhanced_result.confidence_scores.get("solution", 0.0)),
                ("🔩 Précision produit", enhanced_result.precision_produit, claim.ref_precision_produit,
                 enhanced_result.confidence_scores.get("precision_produit", 0.0)),
            ]

            for label, value, ref, confidence in fields:
                match = ""
                if ref:
                    icon = "✅" if value.lower() == ref.lower() else "❌"
                    match = f'<div class="ref-badge">{icon} Référence : {ref}</div>'
                
                # Barre de confiance
                confidence_bar = ""
                if confidence > 0:
                    confidence_percent = int(confidence * 100)
                    confidence_color = "🟢" if confidence_percent >= 80 else "🟡" if confidence_percent >= 60 else "🔴"
                    confidence_bar = f'<div class="ref-badge">{confidence_color} Confiance: {confidence_percent}%</div>'

                st.markdown(f"""
                <div class="result-card">
                    <div class="result-label">{label}</div>
                    <div class="result-value">{value}</div>
                    {match}
                    {confidence_bar}
                </div>
                """, unsafe_allow_html=True)
                st.write("")  # espacement
            
            # Réponse à envoyer au client
            st.divider()
            st.markdown('<p class="section-title">📝 Réponse à envoyer au client</p>', unsafe_allow_html=True)
            st.markdown(f"""
            <div style="background:#f0f8ff;border:1px solid #cce5ff;border-radius:8px;padding:1.2rem;margin-top:0.5rem;">
                {enhanced_result.client_response}
            </div>
            """, unsafe_allow_html=True)
            
            # Bouton pour copier la réponse
            if st.button("📋 Copier la réponse", use_container_width=True):
                st.code(enhanced_result.client_response, language=None)
                st.success("Réponse copiée dans le presse-papier!")

    elif result is not None:
        if result.error:
            st.error(f"❌ Erreur Gemini : {result.error}")
        else:
            st.success("✅ Analyse standard terminée avec succès")
            st.divider()

            # Cards des 4 champs
            fields = [
                ("⚖️ Type de litige",    result.type_litige,       claim.ref_type_litige),
                ("👤 Responsabilité",    result.responsabilite,    claim.ref_responsabilite),
                ("🔧 Solution",          result.solution,          claim.ref_solution),
                ("🔩 Précision produit", result.precision_produit, claim.ref_precision_produit),
            ]

            for label, value, ref in fields:
                match = ""
                if ref:
                    icon = "✅" if value.lower() == ref.lower() else "❌"
                    match = f'<div class="ref-badge">{icon} Référence : {ref}</div>'

                st.markdown(f"""
                <div class="result-card">
                    <div class="result-label">{label}</div>
                    <div class="result-value">{value}</div>
                    {match}
                </div>
                """, unsafe_allow_html=True)
                st.write("")  # espacement

    else:
        st.markdown("""
        <div style="text-align:center;color:#aaa;padding:3rem 1rem;">
            <div style="font-size:2.5rem;">🤖</div>
            <div style="margin-top:0.5rem;font-size:0.9rem;">
                Cliquez sur <b>Lancer l'analyse IA</b><br>pour analyser cette réclamation.
            </div>
        </div>
        """, unsafe_allow_html=True)
