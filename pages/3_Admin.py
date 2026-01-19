"""
ORC Research Dashboard - Secure Admin Panel
Rate limiting, OTP via email, audit logging, restricted debug info
"""

import streamlit as st
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.security import (
    get_secret, get_nested_secret, secure_query,
    hash_password, verify_password, generate_secure_otp,
    check_rate_limit, record_attempt, reset_rate_limit,
    log_audit, sanitize_string, validate_email, validate_otp
)

st.set_page_config(page_title="Admin Panel", page_icon="🔐", layout="wide")

# ============================================
# OTP EMAIL FUNCTION
# ============================================

def send_otp_email(email, otp):
    """Send OTP via email - returns success status"""
    try:
        smtp_host = get_nested_secret("smtp", "host", "smtp.gmail.com")
        smtp_port = int(get_nested_secret("smtp", "port", "587"))
        smtp_user = get_nested_secret("smtp", "user")
        smtp_password = get_nested_secret("smtp", "password")
        
        if not smtp_user or not smtp_password:
            # SMTP not configured - log but still allow (for testing)
            log_audit("otp_send", "SMTP not configured - OTP not sent", False)
            return False, "Email service not configured. Contact administrator."
        
        msg = MIMEMultipart()
        msg['From'] = smtp_user
        msg['To'] = email
        msg['Subject'] = "ORC Dashboard - Login Verification Code"
        
        body = f"""
Your verification code for ORC Research Dashboard Admin Panel:

{otp}

This code expires in 5 minutes.

If you did not request this code, please ignore this email.

---
ORC Research Dashboard
        """
        
        msg.attach(MIMEText(body, 'plain'))
        
        server = smtplib.SMTP(smtp_host, smtp_port)
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(msg)
        server.quit()
        
        log_audit("otp_sent", f"To: {email[:3]}***")
        return True, None
        
    except Exception as e:
        log_audit("otp_send_error", str(type(e).__name__), False)
        return False, "Could not send verification code"

# ============================================
# SESSION STATE
# ============================================

if "admin_auth" not in st.session_state:
    st.session_state.admin_auth = False
if "otp_step" not in st.session_state:
    st.session_state.otp_step = False
if "otp_code" not in st.session_state:
    st.session_state.otp_code = None
if "otp_expiry" not in st.session_state:
    st.session_state.otp_expiry = None
if "login_email" not in st.session_state:
    st.session_state.login_email = None

# ============================================
# PAGE CONTENT
# ============================================

st.title("🔐 Administrator Panel")

# Get admin credentials
admin_email = get_nested_secret("admin", "email")
admin_hash = get_nested_secret("admin", "password_hash")

if not admin_email or not admin_hash:
    st.warning("⚠️ Admin account not configured")
    st.info("Contact system administrator to set up admin access")
    st.stop()

# ============================================
# AUTHENTICATION FLOW
# ============================================

if not st.session_state.admin_auth:
    
    # Rate limit check
    can_attempt, rate_error = check_rate_limit("admin_login", max_attempts=5, window_minutes=15)
    
    if not can_attempt:
        st.error(f"🔒 {rate_error}")
        log_audit("login_rate_limited", "", False)
        st.stop()
    
    if not st.session_state.otp_step:
        # STEP 1: Email + Password
        st.header("🔑 Login")
        
        with st.form("login_form"):
            email_input = st.text_input("📧 Email", max_chars=100)
            password_input = st.text_input("🔒 Password", type="password", max_chars=100)
            
            submitted = st.form_submit_button("Continue", type="primary")
            
            if submitted:
                # Sanitize inputs
                email_input = sanitize_string(email_input, 100)
                
                if not email_input or not password_input:
                    st.error("Please fill in all fields")
                    record_attempt("admin_login")
                    log_audit("login_attempt", "empty fields", False)
                
                elif email_input.lower() != admin_email.lower():
                    st.error("Invalid credentials")
                    record_attempt("admin_login")
                    log_audit("login_attempt", "wrong email", False)
                
                elif hash_password(password_input) != admin_hash:
                    st.error("Invalid credentials")
                    record_attempt("admin_login")
                    log_audit("login_attempt", "wrong password", False)
                
                else:
                    # Generate OTP
                    otp = generate_secure_otp()
                    st.session_state.otp_code = otp
                    st.session_state.otp_expiry = datetime.now() + timedelta(minutes=5)
                    st.session_state.login_email = email_input
                    
                    # Try to send OTP via email
                    success, error = send_otp_email(email_input, otp)
                    
                    if success:
                        st.session_state.otp_step = True
                        st.success("✅ Verification code sent to your email")
                        log_audit("otp_generated", email_input[:3] + "***")
                        st.rerun()
                    else:
                        # Email failed - for demo/testing, still proceed but warn
                        st.session_state.otp_step = True
                        st.warning(f"⚠️ {error}")
                        st.info("For testing: Check server logs or contact administrator")
                        log_audit("otp_email_failed", "", False)
                        st.rerun()
    
    else:
        # STEP 2: OTP Verification
        st.header("📱 Verify Identity")
        st.markdown(f"Enter the 6-digit code sent to **{st.session_state.login_email[:3]}***")
        
        # Check if OTP expired
        if st.session_state.otp_expiry and datetime.now() > st.session_state.otp_expiry:
            st.error("❌ Verification code expired")
            st.session_state.otp_step = False
            st.session_state.otp_code = None
            log_audit("otp_expired", "", False)
            st.rerun()
        
        with st.form("otp_form"):
            otp_input = st.text_input("🔢 Verification Code", max_chars=6)
            
            col1, col2 = st.columns(2)
            with col1:
                verify_btn = st.form_submit_button("✅ Verify", type="primary")
            with col2:
                back_btn = st.form_submit_button("← Back")
            
            if verify_btn:
                if not validate_otp(otp_input):
                    st.error("Invalid code format")
                    record_attempt("admin_login")
                    log_audit("otp_invalid_format", "", False)
                
                elif otp_input != st.session_state.otp_code:
                    st.error("Incorrect verification code")
                    record_attempt("admin_login")
                    log_audit("otp_wrong", "", False)
                
                else:
                    # Success!
                    st.session_state.admin_auth = True
                    st.session_state.otp_step = False
                    st.session_state.otp_code = None
                    st.session_state.otp_expiry = None
                    reset_rate_limit("admin_login")
                    log_audit("login_success", st.session_state.login_email[:3] + "***")
                    st.success("✅ Authentication successful!")
                    st.rerun()
            
            if back_btn:
                st.session_state.otp_step = False
                st.session_state.otp_code = None
                st.rerun()
        
        # Resend option
        st.divider()
        if st.button("📧 Resend Code"):
            otp = generate_secure_otp()
            st.session_state.otp_code = otp
            st.session_state.otp_expiry = datetime.now() + timedelta(minutes=5)
            success, error = send_otp_email(st.session_state.login_email, otp)
            if success:
                st.success("New code sent!")
            else:
                st.warning(f"⚠️ {error}")
            log_audit("otp_resent", st.session_state.login_email[:3] + "***")

else:
    # ============================================
    # ADMIN DASHBOARD (Authenticated)
    # ============================================
    
    st.success("✅ Logged in as Administrator")
    
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.admin_auth = False
            st.session_state.otp_step = False
            log_audit("logout")
            st.rerun()
    
    st.divider()
    
    # Admin Tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Dashboard", "👥 Authors", "⚙️ Settings", "📋 Audit Log"])
    
    with tab1:
        st.header("System Overview")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.subheader("Database")
            if get_secret("CLOUDFLARE_ACCOUNT_ID") and get_secret("CLOUDFLARE_API_TOKEN"):
                st.success("✅ Configured")
            else:
                st.error("❌ Not configured")
        
        with col2:
            st.subheader("AI Service")
            if get_secret("GROQ_API_KEY"):
                st.success("✅ Configured")
            else:
                st.warning("⚠️ Not configured")
        
        with col3:
            st.subheader("Email (SMTP)")
            if get_nested_secret("smtp", "user"):
                st.success("✅ Configured")
            else:
                st.warning("⚠️ Not configured")
        
        st.divider()
        
        # Quick Stats
        st.subheader("Quick Stats")
        
        stats, _ = secure_query("SELECT COUNT(*) as count, COALESCE(SUM(citation_count), 0) as citations FROM publications")
        
        if stats:
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Total Publications", stats[0].get("count", 0))
            with col2:
                st.metric("Total Citations", stats[0].get("citations", 0) or 0)
    
    with tab2:
        st.header("Manage Authors")
        
        st.subheader("Primary Researcher")
        
        col1, col2 = st.columns(2)
        with col1:
            st.text_input("Name", value=get_nested_secret("researcher", "name", "Not set"), disabled=True)
            st.text_input("Institution", value=get_nested_secret("researcher", "institution", "Not set"), disabled=True)
        with col2:
            st.text_input("ORCID", value=get_nested_secret("researcher", "orcid", "Not set"), disabled=True)
            st.text_input("Email", value=get_nested_secret("researcher", "email", "Not set"), disabled=True)
        
        st.info("📝 To edit researcher info, update Streamlit Secrets under `[researcher]`")
        
        st.divider()
        
        st.subheader("Add Additional Author")
        st.info("🚧 Multi-author management coming soon. Currently edit via Streamlit Secrets.")
    
    with tab3:
        st.header("System Settings")
        
        st.subheader("AI Configuration")
        model = st.selectbox("Default Model", ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"], disabled=True)
        st.info("Model selection saved in secrets")
        
        st.divider()
        
        st.subheader("Cache Control")
        if st.button("🗑️ Clear Application Cache"):
            st.cache_data.clear()
            log_audit("cache_cleared")
            st.success("✅ Cache cleared!")
        
        st.divider()
        
        st.subheader("Configuration Status")
        # Only show status, not actual values
        config_status = {
            "Database Account": "✅" if get_secret("CLOUDFLARE_ACCOUNT_ID") else "❌",
            "Database Token": "✅" if get_secret("CLOUDFLARE_API_TOKEN") else "❌",
            "Database ID": "✅" if get_secret("CLOUDFLARE_D1_DATABASE_ID") else "❌",
            "AI API Key": "✅" if get_secret("GROQ_API_KEY") else "❌",
            "SMTP User": "✅" if get_nested_secret("smtp", "user") else "❌",
            "SMTP Password": "✅" if get_nested_secret("smtp", "password") else "❌",
            "Admin Email": get_nested_secret("admin", "email", "Not set"),
            "Researcher Name": get_nested_secret("researcher", "name", "Not set"),
        }
        st.json(config_status)
    
    with tab4:
        st.header("Audit Log")
        st.markdown("Recent security-relevant actions")
        
        if 'audit_log' in st.session_state and st.session_state.audit_log:
            # Show recent entries (newest first)
            for entry in reversed(st.session_state.audit_log[-20:]):
                status = "✅" if entry.get('success', True) else "❌"
                st.markdown(f"`{entry['timestamp'][:19]}` {status} **{entry['action']}** - {entry.get('details', '')}")
        else:
            st.info("No audit entries yet")
        
        if st.button("🗑️ Clear Audit Log"):
            st.session_state.audit_log = []
            log_audit("audit_log_cleared")
            st.rerun()

# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.8rem;">
    Powered by <a href="https://www.linkedin.com/in/fahad-al-jubalie-55973926/" target="_blank">Fahad Al-Jubalie</a>
</div>
""", unsafe_allow_html=True)
