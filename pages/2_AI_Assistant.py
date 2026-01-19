"""
ORC Research Dashboard - AI Research Assistant
Secure AI integration without external brand mentions
"""

import streamlit as st
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.security import (
    get_secret, sanitize_string, log_audit, get_ai_response
)

st.set_page_config(page_title="AI Assistant", page_icon="🤖", layout="wide")

# ============================================
# SESSION STATE
# ============================================

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# ============================================
# AI FUNCTION (Using centralized secure function)
# ============================================

def chat_with_ai(message, paper_context=None):
    """Send message to AI with optional paper context"""
    
    # Sanitize input
    clean_message = sanitize_string(message, 2000)
    
    if not clean_message:
        return None, "Please enter a message"
    
    log_audit("ai_query", clean_message[:50])
    
    # Build context
    context = None
    if paper_context:
        context = {
            'title': paper_context.get('title', ''),
            'journal_name': paper_context.get('journal_name', ''),
            'publication_year': paper_context.get('publication_year', ''),
            'citation_count': paper_context.get('citation_count', 0),
            'abstract': paper_context.get('abstract', '')[:500]
        }
    
    return get_ai_response(clean_message, context)

# ============================================
# PAGE CONTENT
# ============================================

st.title("🤖 AI Research Assistant")

# Check AI availability (no brand mention)
if not get_secret("GROQ_API_KEY"):
    st.error("❌ AI service not configured")
    st.info("Contact your administrator to enable AI features")
    st.stop()

st.success("✅ AI Service Ready")

st.divider()

# Selected Paper
paper = st.session_state.get("selected_paper")

st.header("📄 Selected Paper")

if paper:
    st.markdown(f"""
    **{paper.get('title', 'Unknown')}**  
    📰 {paper.get('journal_name', '')} • {paper.get('publication_year', '')} • {paper.get('citation_count', 0)} citations
    """)
    
    if paper.get('abstract'):
        with st.expander("📝 Abstract"):
            st.write(paper['abstract'][:500] + ("..." if len(paper.get('abstract', '')) > 500 else ""))
    
    if st.button("❌ Clear Selection"):
        st.session_state.selected_paper = None
        st.rerun()
else:
    st.info("💡 Select a paper from **Publications** page for detailed analysis")

st.divider()

# Quick Actions
st.header("⚡ Quick Actions")

col1, col2, col3, col4 = st.columns(4)

with col1:
    if st.button("📝 Summarize", use_container_width=True, disabled=not paper):
        if paper:
            st.session_state.pending = f"Please provide a comprehensive summary of this paper: {paper['title']}"

with col2:
    if st.button("🔍 Key Findings", use_container_width=True, disabled=not paper):
        if paper:
            st.session_state.pending = f"What are the key findings and conclusions of: {paper['title']}?"

with col3:
    if st.button("📊 Methodology", use_container_width=True, disabled=not paper):
        if paper:
            st.session_state.pending = f"Explain the methodology and approach used in: {paper['title']}"

with col4:
    if st.button("🔗 Implications", use_container_width=True, disabled=not paper):
        if paper:
            st.session_state.pending = f"What are the practical implications and applications of: {paper['title']}?"

st.divider()

# Chat Interface
st.header("💬 Chat")

# Display history
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

# Handle pending action
if "pending" in st.session_state and st.session_state.pending:
    user_msg = st.session_state.pending
    st.session_state.pending = None
    
    # Add to history
    st.session_state.chat_history.append({"role": "user", "content": user_msg})
    
    with st.chat_message("user"):
        st.write(user_msg)
    
    with st.chat_message("assistant"):
        with st.spinner("Analyzing..."):
            response, error = chat_with_ai(user_msg, paper)
        
        if response:
            st.write(response)
            st.session_state.chat_history.append({"role": "assistant", "content": response})
            log_audit("ai_response", "success")
        else:
            error_msg = "I couldn't process that request. Please try again."
            st.error(error_msg)
            st.session_state.chat_history.append({"role": "assistant", "content": error_msg})
            log_audit("ai_response", "error", False)
    
    st.rerun()

# Chat input
user_input = st.chat_input("Ask about your research...")

if user_input:
    # Sanitize
    clean_input = sanitize_string(user_input, 2000)
    
    if clean_input:
        st.session_state.chat_history.append({"role": "user", "content": clean_input})
        
        with st.chat_message("user"):
            st.write(clean_input)
        
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response, error = chat_with_ai(clean_input, paper)
            
            if response:
                st.write(response)
                st.session_state.chat_history.append({"role": "assistant", "content": response})
            else:
                error_msg = "I couldn't process that request. Please try again."
                st.error(error_msg)
                st.session_state.chat_history.append({"role": "assistant", "content": error_msg})
        
        st.rerun()

# Clear button
if st.session_state.chat_history:
    if st.button("🗑️ Clear Chat"):
        st.session_state.chat_history = []
        log_audit("chat_cleared")
        st.rerun()

# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.8rem;">
    <p>Powered by <a href="https://www.linkedin.com/in/fahad-al-jubalie-55973926/" target="_blank">Fahad Al-Jubalie</a></p>
</div>
""", unsafe_allow_html=True)
