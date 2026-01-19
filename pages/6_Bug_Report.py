"""
ORC Research Dashboard - Bug Report System
Streamlit → Telegram → GitHub Issues
"""

import streamlit as st
import requests
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.security import (
    get_nested_secret, sanitize_string, validate_email, log_audit
)

st.set_page_config(page_title="Report Bug", page_icon="🐛", layout="centered")

# ============================================
# HELPER FUNCTIONS
# ============================================

def send_telegram_alert(summary, description, user_contact, github_url=None):
    """Send bug report alert to admin via Telegram"""
    bot_token = get_nested_secret("telegram", "bot_token")
    admin_chat_id = get_nested_secret("telegram", "admin_chat_id")
    
    if not bot_token or not admin_chat_id:
        return False, "Telegram not configured"
    
    try:
        message = f"""🐛 *NEW BUG REPORT*

*Summary:* {sanitize_string(summary, 100)}

*From:* {sanitize_string(user_contact, 50) or 'Anonymous'}

*Description:*
{sanitize_string(description, 300)}{'...' if len(description) > 300 else ''}

*Time:* {datetime.now().strftime('%Y-%m-%d %H:%M')}"""
        
        if github_url:
            message += f"\n\n🔗 [View on GitHub]({github_url})"
        
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        response = requests.post(url, json={
            "chat_id": admin_chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }, timeout=10)
        
        if response.status_code == 200:
            log_audit("telegram_sent", summary[:30])
            return True, None
        return False, "Telegram API error"
        
    except Exception as e:
        log_audit("telegram_error", str(type(e).__name__), False)
        return False, "Could not send Telegram alert"

def create_github_issue(summary, description, steps, expected_actual, user_contact):
    """Create a GitHub issue"""
    token = get_nested_secret("github", "token")
    owner = get_nested_secret("github", "owner")
    repo = get_nested_secret("github", "repo")
    
    if not token or not owner or not repo:
        return None, "GitHub not configured"
    
    try:
        body = f"""## 📋 Bug Report

### Description
{sanitize_string(description, 1000)}

### Steps to Reproduce
{sanitize_string(steps, 500) if steps else 'Not provided'}

### Expected vs Actual
{sanitize_string(expected_actual, 500) if expected_actual else 'Not provided'}

---

**Reporter:** {sanitize_string(user_contact, 50) or 'Anonymous'}
**Source:** ORC Research Dashboard
**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M')}
"""
        
        url = f"https://api.github.com/repos/{owner}/{repo}/issues"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.v3+json"
        }
        
        response = requests.post(url, headers=headers, json={
            "title": f"[Bug] {sanitize_string(summary, 100)}",
            "body": body,
            "labels": ["bug", "from-streamlit"]
        }, timeout=10)
        
        if response.status_code == 201:
            issue_url = response.json().get("html_url")
            log_audit("github_issue_created", summary[:30])
            return issue_url, None
        return None, f"GitHub API error: {response.status_code}"
        
    except Exception as e:
        log_audit("github_error", str(type(e).__name__), False)
        return None, "Could not create GitHub issue"

# ============================================
# SESSION STATE
# ============================================

if 'bug_submitted' not in st.session_state:
    st.session_state.bug_submitted = False
if 'github_url' not in st.session_state:
    st.session_state.github_url = None

# ============================================
# PAGE CONTENT
# ============================================

st.title("🐛 Report a Bug")
st.markdown("Help us improve by reporting issues you encounter")

st.divider()

if st.session_state.bug_submitted:
    # Success screen
    st.success("✅ Bug Report Submitted!")
    st.markdown("Thank you for helping us improve the dashboard.")
    
    if st.session_state.github_url:
        st.markdown(f"🔗 **GitHub Issue:** [{st.session_state.github_url}]({st.session_state.github_url})")
    
    st.info("The administrator has been notified.")
    
    if st.button("📝 Submit Another Report"):
        st.session_state.bug_submitted = False
        st.session_state.github_url = None
        st.rerun()

else:
    # Bug report form
    with st.form("bug_form"):
        st.subheader("📋 Bug Details")
        
        summary = st.text_input(
            "Summary *",
            max_chars=100,
            placeholder="Brief description of the issue",
            help="Short, clear summary"
        )
        
        description = st.text_area(
            "Description *",
            max_chars=1000,
            height=100,
            placeholder="Describe what happened...",
            help="Detailed description of the bug"
        )
        
        steps = st.text_area(
            "Steps to Reproduce",
            max_chars=500,
            height=80,
            placeholder="1. Go to...\n2. Click on...\n3. See error...",
            help="How can we reproduce this issue?"
        )
        
        expected_actual = st.text_area(
            "Expected vs Actual",
            max_chars=500,
            height=80,
            placeholder="Expected: ...\nActual: ...",
            help="What should have happened vs what actually happened"
        )
        
        st.divider()
        
        col1, col2 = st.columns(2)
        
        with col1:
            severity = st.selectbox("Severity", [
                "Low - Minor issue",
                "Medium - Affects usability",
                "High - Major feature broken",
                "Critical - App unusable"
            ])
        
        with col2:
            category = st.selectbox("Category", [
                "UI/Display Issue",
                "Data Problem",
                "AI Assistant",
                "Publications",
                "Analytics",
                "Performance",
                "Other"
            ])
        
        user_contact = st.text_input(
            "Your Email (optional)",
            max_chars=100,
            placeholder="your@email.com",
            help="We may contact you for more details"
        )
        
        st.divider()
        
        submitted = st.form_submit_button("🚀 Submit Report", type="primary", use_container_width=True)
        
        if submitted:
            # Validate
            if not summary or not description:
                st.error("Please fill in Summary and Description")
            elif user_contact and not validate_email(user_contact):
                st.error("Please enter a valid email or leave blank")
            else:
                with st.spinner("Submitting..."):
                    # Add metadata to description
                    full_desc = f"**Category:** {category}\n**Severity:** {severity}\n\n{description}"
                    
                    # Try GitHub first
                    github_url, github_error = create_github_issue(
                        summary, full_desc, steps, expected_actual, user_contact
                    )
                    
                    if github_url:
                        st.session_state.github_url = github_url
                    
                    # Send Telegram alert
                    telegram_success, telegram_error = send_telegram_alert(
                        summary, full_desc, user_contact, github_url
                    )
                    
                    # Mark as submitted
                    st.session_state.bug_submitted = True
                    log_audit("bug_reported", summary[:50])
                    st.rerun()
    
    # Tips
    st.divider()
    st.markdown("""
    **💡 Tips for a good bug report:**
    - Be specific about what happened
    - Include steps to reproduce
    - Mention which page was affected
    - Include any error messages you saw
    """)

# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.8rem;">
    Your report helps us improve the dashboard for everyone.
</div>
""", unsafe_allow_html=True)
