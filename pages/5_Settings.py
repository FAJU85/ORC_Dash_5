"""
ORC Research Dashboard - User Settings
User preferences (separate from Admin settings)
"""

import streamlit as st
import requests
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.security import get_secret, get_nested_secret, secure_query

st.set_page_config(page_title="Settings", page_icon="⚙️", layout="wide")

# ============================================
# SESSION STATE FOR USER PREFERENCES
# ============================================

if 'user_prefs' not in st.session_state:
    st.session_state.user_prefs = {
        'items_per_page': 10,
        'show_abstracts': True,
        'citation_format': 'APA',
        'theme': 'Dark'
    }

# ============================================
# PAGE CONTENT
# ============================================

st.title("⚙️ Settings")
st.markdown("Customize your dashboard experience")

st.divider()

# ============================================
# DISPLAY SETTINGS
# ============================================

st.header("🎨 Display Preferences")

col1, col2 = st.columns(2)

with col1:
    items_per_page = st.select_slider(
        "Items per page",
        options=[5, 10, 15, 20, 25],
        value=st.session_state.user_prefs.get('items_per_page', 10),
        help="Number of publications per page"
    )
    
    citation_format = st.selectbox(
        "Citation format",
        ["APA", "MLA", "Chicago", "Harvard", "IEEE"],
        index=["APA", "MLA", "Chicago", "Harvard", "IEEE"].index(
            st.session_state.user_prefs.get('citation_format', 'APA')
        )
    )

with col2:
    show_abstracts = st.toggle(
        "Show abstracts by default",
        value=st.session_state.user_prefs.get('show_abstracts', True)
    )
    
    theme = st.selectbox(
        "Theme",
        ["Dark", "Light (coming soon)"],
        disabled=True
    )

st.divider()

# ============================================
# EXPORT PREFERENCES
# ============================================

st.header("📥 Export Preferences")

col1, col2 = st.columns(2)

with col1:
    default_export = st.selectbox(
        "Default export format",
        ["CSV", "BibTeX", "JSON"]
    )

with col2:
    include_abstracts = st.toggle(
        "Include abstracts in exports",
        value=True
    )

st.divider()

# ============================================
# SAVE BUTTON
# ============================================

col1, col2, col3 = st.columns([1, 1, 2])

with col1:
    if st.button("💾 Save Settings", type="primary", use_container_width=True):
        st.session_state.user_prefs = {
            'items_per_page': items_per_page,
            'show_abstracts': show_abstracts,
            'citation_format': citation_format,
            'theme': theme
        }
        st.success("✅ Settings saved!")

with col2:
    if st.button("↩️ Reset", use_container_width=True):
        st.session_state.user_prefs = {
            'items_per_page': 10,
            'show_abstracts': True,
            'citation_format': 'APA',
            'theme': 'Dark'
        }
        st.success("✅ Reset to defaults!")
        st.rerun()

st.divider()

# ============================================
# SYSTEM STATUS
# ============================================

st.header("🔌 System Status")
st.markdown("Current connection status of integrated services")

col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("Database")
    result, _ = secure_query("SELECT 1")
    if result is not None:
        st.success("✅ Connected")
    else:
        st.error("❌ Unavailable")

with col2:
    st.subheader("AI Service")
    if get_secret("GROQ_API_KEY"):
        st.success("✅ Ready")
    else:
        st.warning("⚠️ Not configured")

with col3:
    st.subheader("OpenAlex")
    try:
        r = requests.get("https://api.openalex.org/works?per_page=1", timeout=5)
        if r.status_code == 200:
            st.success("✅ Online")
        else:
            st.error("❌ Offline")
    except:
        st.error("❌ Error")

st.divider()

# ============================================
# ABOUT
# ============================================

st.header("ℹ️ About")

st.markdown("""
**ORC Research Dashboard** v1.0

An AI-powered academic research analytics platform.

**Features:**
- 📚 Publication tracking from OpenAlex
- 🤖 AI-powered research assistant
- 📊 Interactive analytics
- 🕸️ Citation analysis
- 📥 Export to CSV, BibTeX, JSON

**Need Help?**
- Contact your administrator for AI configuration
- Use the **Admin Panel** for system settings (requires login)
""")

# Researcher info
st.divider()
st.subheader("👤 Current Researcher Profile")

name = get_nested_secret("researcher", "name", "Not set")
orcid = get_nested_secret("researcher", "orcid", "Not set")
institution = get_nested_secret("researcher", "institution", "Not set")

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown(f"**Name:** {name}")
with col2:
    st.markdown(f"**ORCID:** {orcid}")
with col3:
    st.markdown(f"**Institution:** {institution}")

st.info("📝 Researcher profile is managed by the administrator")

# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.8rem;">
    Powered by <a href="https://www.linkedin.com/in/fahad-al-jubalie-55973926/" target="_blank">Fahad Al-Jubalie</a>
</div>
""", unsafe_allow_html=True)
