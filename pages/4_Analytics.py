"""
ORC Research Dashboard - Analytics
Secure data visualization
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.security import secure_query, log_audit

st.set_page_config(page_title="Analytics", page_icon="📈", layout="wide")

# ============================================
# PAGE CONTENT
# ============================================

st.title("📈 Analytics")

# Fetch data securely
pubs, error = secure_query("SELECT * FROM publications ORDER BY publication_year DESC")

if error:
    st.error("❌ Could not load data")
    log_audit("analytics_load_error", "", False)
    st.stop()

if not pubs:
    st.warning("No data available")
    st.info("Go to **Publications** page to sync data first")
    st.stop()

df = pd.DataFrame(pubs)

# ============================================
# METRICS
# ============================================

st.header("📊 Overview")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Total Publications", len(df))

with col2:
    total_citations = int(df['citation_count'].sum()) if 'citation_count' in df else 0
    st.metric("Total Citations", f"{total_citations:,}")

with col3:
    avg_citations = df['citation_count'].mean() if 'citation_count' in df else 0
    st.metric("Avg Citations", f"{avg_citations:.1f}")

with col4:
    # Calculate h-index
    citations = sorted(df['citation_count'].fillna(0).tolist(), reverse=True)
    h_index = 0
    for i, c in enumerate(citations, 1):
        if c >= i:
            h_index = i
        else:
            break
    st.metric("h-index", h_index)

st.divider()

# ============================================
# CHARTS
# ============================================

col1, col2 = st.columns(2)

with col1:
    st.subheader("📅 Publications by Year")
    
    if 'publication_year' in df.columns:
        year_data = df.groupby('publication_year').size().reset_index(name='count')
        year_data = year_data.sort_values('publication_year')
        
        fig = px.bar(year_data, x='publication_year', y='count',
                     labels={'publication_year': 'Year', 'count': 'Publications'},
                     color_discrete_sequence=['#06b6d4'])
        fig.update_layout(showlegend=False, height=350)
        st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("📈 Citations by Year")
    
    if 'publication_year' in df.columns and 'citation_count' in df.columns:
        citations_data = df.groupby('publication_year')['citation_count'].sum().reset_index()
        citations_data = citations_data.sort_values('publication_year')
        
        fig = px.line(citations_data, x='publication_year', y='citation_count',
                      labels={'publication_year': 'Year', 'citation_count': 'Citations'},
                      markers=True)
        fig.update_traces(line_color='#8b5cf6')
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)

st.divider()

# Top Papers
st.subheader("🏆 Most Cited Papers")

if 'citation_count' in df.columns:
    top_papers = df.nlargest(10, 'citation_count')[['title', 'journal_name', 'publication_year', 'citation_count']].copy()
    top_papers['title'] = top_papers['title'].str[:60] + '...'
    
    fig = px.bar(top_papers, y='title', x='citation_count', orientation='h',
                 labels={'title': 'Paper', 'citation_count': 'Citations'},
                 color_discrete_sequence=['#22c55e'])
    fig.update_layout(yaxis={'categoryorder': 'total ascending'}, height=400)
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# Journals Distribution
col1, col2 = st.columns(2)

with col1:
    st.subheader("📰 Top Journals")
    
    if 'journal_name' in df.columns:
        journal_counts = df['journal_name'].value_counts().head(8).reset_index()
        journal_counts.columns = ['journal', 'count']
        
        fig = px.pie(journal_counts, values='count', names='journal',
                     color_discrete_sequence=px.colors.qualitative.Set3)
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("🔓 Open Access")
    
    if 'open_access' in df.columns:
        oa_count = int(df['open_access'].sum())
        closed_count = len(df) - oa_count
        
        fig = px.pie(values=[oa_count, closed_count], names=['Open Access', 'Subscription'],
                     color_discrete_sequence=['#22c55e', '#64748b'])
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)

# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.8rem;">
    Powered by <a href="https://www.linkedin.com/in/fahad-al-jubalie-55973926/" target="_blank">Fahad Al-Jubalie</a>
</div>
""", unsafe_allow_html=True)
