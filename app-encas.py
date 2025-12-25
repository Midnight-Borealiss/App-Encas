import streamlit as st
import pandas as pd
import requests
import plotly.express as px
from datetime import datetime

# ==========================================
# 1. CONFIGURATION DE LA PAGE & STYLE
# ==========================================
st.set_page_config(page_title="Encas - Gestion Crêperie", layout="wide")

# CSS pour reproduire le look Airtable (Barre latérale verte)
st.markdown("""
    <style>
    [data-testid="stSidebar"] { background-color: #00873c !important; }
    [data-testid="stSidebar"] * { color: white !important; }
    .stMetric { background-color: #ffffff; padding: 15px; border-radius: 10px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); border-left: 5px solid #00873c; }
    .critical-card { background-color: #fff0f0; padding: 25px; border-radius: 12px; border: 1px solid #ffcccc; color: #b91c1c; text-align: center; margin-bottom: 20px; }
    </style>
    """, unsafe_allow_html=True)

# ==========================================
# 2. RÉCUPÉRATION SÉCURISÉE DES SECRETS
# ==========================================
try:
    AIRTABLE_TOKEN = st.secrets["AIRTABLE_TOKEN"]
    BASE_ID = st.secrets["BASE_ID"]
    ADMIN_PWD = st.secrets["ADMIN_PASSWORD"]
    
    # Noms des tables issus de votre configuration secrets.toml
    T_COMMANDES = st.secrets["TABLE_COMMANDES"]
    T_PRODUITS = st.secrets["TABLE_PRODUITS"]
    T_STOCKS = st.secrets["TABLE_STOCKS"]
    T_FAQ = st.secrets["TABLE_FAQ"]
    T_LOGS = st.secrets["TABLE_LOGS"]
except Exception as e:
    st.error(f"⚠️ Erreur de configuration : {e}. Assurez-vous d'avoir rempli les secrets sur Streamlit Cloud.")
    st.stop()

HEADERS = {"Authorization": f"Bearer {AIRTABLE_TOKEN}", "Content-Type": "application/json"}

# ==========================================
# 3. FONCTIONS API AIRTABLE
# ==========================================
def fetch_airtable(table_name):
    """Récupère les données d'une table."""
    url = f"https://api.airtable.com/v0/{BASE_ID}/{table_name}"
    res = requests.get(url, headers=HEADERS)
    if res.status_code == 200:
        records = res.json().get('records', [])
        return pd.DataFrame([{**r['fields'], 'id': r['id']} for r in records])
    return pd.DataFrame()

def post_airtable(table_name, fields):
    """Ajoute une ligne dans une table."""
    url = f"https://api.airtable.com/v0/{BASE_ID}/{table_name}"
    res = requests.post(url, headers=HEADERS, json={"fields": fields})
    return res.status_code == 200

# ==========================================
# 4. NAVIGATION ET ROLES (SESSION)
# ==========================================
if 'role' not in st.session_state:
    st.session_state.role = "client"

st.sidebar.title("🍴 Encas Gestion")

if st.session_state.role == "client":
    menu = st.sidebar.radio("Navigation", ["🛒 Commander", "❓ Aide & FAQ"])
    with st.sidebar.expander("🔐 Connexion Admin"):
        pwd_input = st.text_input("Mot de passe", type="password")
        if st.button("Se connecter"):
            if pwd_input == ADMIN_PWD:
                st.session_state.role = "admin"
                post_airtable(T_LOGS, {"Action": "Connexion Admin", "Date": datetime.now().isoformat()})
                st.rerun()
            else:
                st.error("Mot de passe incorrect")
else:
    st.sidebar.success("👨‍🍳 Mode Admin Activé")
    menu = st.sidebar.radio("Navigation Admin", [
        "📊 Suivi des Commandes", 
        "📦 Gestion des Stocks", 
        "📋 Liste des Commandes",
        "📓 Logs Système"
    ])
    if st.sidebar.button("🚪 Déconnexion"):
        st.session_state.role = "client"
        st.rerun()

# ==========================================
# 5. LOGIQUE DES PAGES
# ==========================================

# --- PAGE COMMANDER (CLIENT) ---
if menu == "🛒 Commander":
    st.header("🛒 Passer une commande")
    df_p = fetch_airtable(T_PRODUITS)
    
    if not df_p.empty:
        with st.form("form_order"):
            nom = st.text_input("Votre Nom")
            item = st.selectbox("Produit", df_p['Nom'].tolist() if 'Nom' in df_p else [])
            qte = st.number_input("Quantité", min_value=1, value=1)
            if st.form_submit_button("Valider"):
                if nom:
                    success = post_airtable(T_COMMANDES, {"Client": nom, "Produit": item, "Quantite": qte, "Statut": "En cours"})
                    if success: st.success("Commande envoyée !")
                    else: st.error("Erreur de connexion.")

# --- PAGE DASHBOARD ADMIN (Inspiré de l'Image 191248) ---
elif menu == "📊 Suivi des Commandes":
    st.header("📊 Suivi des Commandes")
    df_c = fetch_airtable(T_COMMANDES)
    
    if not df_c.empty:
        c1, c2 = st.columns(2)
        total_encours = len(df_c[df_c['Statut'] == "En cours"]) if 'Statut' in df_c else 0
        c1.metric("Nombre total de commandes en cours", total_encours)
        c2.metric("Temps moyen de préparation", "12 min")
        
        st.subheader("Répartition par Statut")
        fig = px.bar(df_c['Statut'].value_counts().reset_index(), x='Statut', y='count', color='Statut', color_discrete_sequence=["#00873c", "#ffcc00", "#3b82f6"])
        st.plotly_chart(fig, use_container_width=True)

# --- PAGE GESTION STOCKS (Inspiré de l'Image 19651c) ---
elif menu == "📦 Gestion des Stocks":
    st.header("📦 État des Stocks")
    df_s = fetch_airtable(T_STOCKS)
    
    if not df_s.empty:
        # Alerte stock critique
        critique_count = len(df_s[df_s['Quantite'] <= 5]) if 'Quantite' in df_s else 0
        st.markdown(f'<div class="critical-card"><h3>Ingrédients à niveau critique</h3><h1>{critique_count}</h1></div>', unsafe_allow_html=True)
        
        st.subheader("Inventaire Interactif")
        st.data_editor(df_s, use_container_width=True, hide_index=True)

# --- PAGE LISTE COMMANDES (Inspiré de l'Image 191209) ---
elif menu == "📋 Liste des Commandes":
    st.header("📋 Historique complet")
    df_l = fetch_airtable(T_COMMANDES)
    st.dataframe(df_l, use_container_width=True)

# --- PAGE LOGS ---
elif menu == "📓 Logs Système":
    st.header("📓 Historique des actions")
    df_logs = fetch_airtable(T_LOGS)
    st.dataframe(df_logs, use_container_width=True)

# --- PAGE FAQ ---
elif menu == "❓ Aide & FAQ":
    st.header("❓ Foire aux questions")
    df_faq = fetch_airtable(T_FAQ)
    if not df_faq.empty:
        for _, row in df_faq.iterrows():
            with st.expander(row['Question']):
                st.write(row['Reponse'])