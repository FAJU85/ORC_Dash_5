"""
ORC Research Dashboard - Security Utilities
Secure database access, input validation, rate limiting
"""

import streamlit as st
import requests
import hashlib
import re
import time
from datetime import datetime, timedelta
from functools import wraps

# ============================================
# SECURE SECRET ACCESS
# ============================================

def get_secret(key, default=""):
    """Safely get a secret value - never expose in errors"""
    try:
        val = st.secrets.get(key, default)
        return val if val else default
    except Exception:
        return default

def get_nested_secret(section, key, default=""):
    """Safely get nested secret like [researcher].name"""
    try:
        section_data = st.secrets.get(section, {})
        if isinstance(section_data, dict):
            return section_data.get(key, default)
        return default
    except Exception:
        return default

# ============================================
# INPUT VALIDATION & SANITIZATION
# ============================================

def sanitize_string(value, max_length=500):
    """Sanitize string input to prevent injection"""
    if not value:
        return ""
    # Convert to string and strip
    value = str(value).strip()
    # Limit length
    value = value[:max_length]
    # Remove potentially dangerous characters for SQL
    value = re.sub(r'[;\'"\\]', '', value)
    return value

def validate_orcid(orcid):
    """Validate ORCID format (0000-0000-0000-0000)"""
    if not orcid:
        return False
    pattern = r'^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$'
    return bool(re.match(pattern, orcid))

def validate_email(email):
    """Validate email format"""
    if not email:
        return False
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_otp(otp):
    """Validate OTP format (6 digits)"""
    if not otp:
        return False
    return bool(re.match(r'^\d{6}$', str(otp)))

# ============================================
# RATE LIMITING
# ============================================

def check_rate_limit(key, max_attempts=5, window_minutes=15):
    """Check if rate limit exceeded for a given key"""
    if 'rate_limits' not in st.session_state:
        st.session_state.rate_limits = {}
    
    now = datetime.now()
    window_start = now - timedelta(minutes=window_minutes)
    
    # Get attempts for this key
    if key not in st.session_state.rate_limits:
        st.session_state.rate_limits[key] = []
    
    # Filter to recent attempts only
    st.session_state.rate_limits[key] = [
        t for t in st.session_state.rate_limits[key] 
        if t > window_start
    ]
    
    # Check if exceeded
    if len(st.session_state.rate_limits[key]) >= max_attempts:
        return False, f"Too many attempts. Try again in {window_minutes} minutes."
    
    return True, None

def record_attempt(key):
    """Record an attempt for rate limiting"""
    if 'rate_limits' not in st.session_state:
        st.session_state.rate_limits = {}
    if key not in st.session_state.rate_limits:
        st.session_state.rate_limits[key] = []
    st.session_state.rate_limits[key].append(datetime.now())

def reset_rate_limit(key):
    """Reset rate limit for a key (on successful login)"""
    if 'rate_limits' in st.session_state and key in st.session_state.rate_limits:
        st.session_state.rate_limits[key] = []

# ============================================
# AUDIT LOGGING
# ============================================

def log_audit(action, details="", success=True):
    """Log security-relevant actions"""
    if 'audit_log' not in st.session_state:
        st.session_state.audit_log = []
    
    entry = {
        'timestamp': datetime.now().isoformat(),
        'action': action,
        'details': details[:200] if details else "",  # Limit detail length
        'success': success
    }
    
    st.session_state.audit_log.append(entry)
    
    # Keep only last 100 entries in session
    if len(st.session_state.audit_log) > 100:
        st.session_state.audit_log = st.session_state.audit_log[-100:]

# ============================================
# SECURE DATABASE ACCESS
# ============================================

def get_db_connection():
    """Get database connection parameters securely"""
    account_id = get_secret("CLOUDFLARE_ACCOUNT_ID")
    api_token = get_secret("CLOUDFLARE_API_TOKEN")
    database_id = get_secret("CLOUDFLARE_D1_DATABASE_ID")
    
    if not account_id or not api_token or not database_id:
        return None, None, None
    
    return account_id, api_token, database_id

def secure_query(sql, params=None):
    """Execute a parameterized query against Cloudflare D1
    
    ALWAYS use parameterized queries to prevent SQL injection.
    Never concatenate user input into SQL strings.
    """
    account_id, api_token, database_id = get_db_connection()
    
    if not account_id:
        return None, "Database not configured"
    
    try:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/d1/database/{database_id}/query"
        headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }
        
        payload = {"sql": sql}
        if params:
            # Sanitize all parameters
            payload["params"] = [sanitize_string(str(p)) if p else None for p in params]
        
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success") and data.get("result"):
                return data["result"][0].get("results", []), None
            return [], None
        
        # Don't expose detailed errors
        log_audit("db_query_error", f"Status: {response.status_code}", False)
        return None, "Database query failed"
        
    except requests.exceptions.Timeout:
        log_audit("db_timeout", "", False)
        return None, "Database timeout"
    except Exception as e:
        log_audit("db_error", str(type(e).__name__), False)
        return None, "Database error"

# ============================================
# PASSWORD HASHING
# ============================================

def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, stored_hash):
    """Verify password against stored hash"""
    return hash_password(password) == stored_hash

# ============================================
# OTP GENERATION (Secure)
# ============================================

import secrets

def generate_secure_otp():
    """Generate a cryptographically secure 6-digit OTP"""
    return ''.join([str(secrets.randbelow(10)) for _ in range(6)])

# ============================================
# AI SERVICE (No brand mention)
# ============================================

def get_ai_response(message, context=None):
    """Get AI response - no external brand mentioned"""
    api_key = get_secret("GROQ_API_KEY")
    
    if not api_key:
        return None, "AI service not configured"
    
    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        
        system = """You are an academic research assistant. Help analyze papers, summarize findings, and explain research concepts clearly and professionally."""
        
        if context:
            system += f"\n\nAnalyzing: {context.get('title', 'Paper')}"
            if context.get('abstract'):
                system += f"\nAbstract: {context['abstract'][:500]}"
        
        messages = [{"role": "system", "content": system}]
        messages.append({"role": "user", "content": sanitize_string(message, 2000)})
        
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.7,
            max_tokens=1500
        )
        
        return response.choices[0].message.content, None
        
    except ImportError:
        return None, "AI service unavailable"
    except Exception as e:
        log_audit("ai_error", str(type(e).__name__), False)
        return None, "AI service error"
