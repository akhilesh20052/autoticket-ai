"""
Curated knowledge base articles used for context-aware AI response generation.
"""
from typing import List, Dict

KNOWLEDGE_BASE: List[Dict[str, str]] = [
    {
        "id": "KB-101",
        "category": "billing",
        "title": "Refund and Billing Disputes Policy",
        "keywords": ["refund", "charge", "charged", "double", "credit card", "invoice", "receipt", "overcharge", "dispute"],
        "content": "Our billing cycle runs on the 1st of every month. If you notice a duplicate charge or overcharge, refunds are processed within 3-5 business days back to your original payment method. To dispute an invoice, navigate to Settings > Billing > Invoices and click 'Request Review'."
    },
    {
        "id": "KB-102",
        "category": "billing",
        "title": "Updating Payment Methods and Subscription Plans",
        "keywords": ["update card", "subscription", "upgrade", "downgrade", "cancel plan", "payment method", "stripe"],
        "content": "You can change your payment method or switch subscription tiers at any time under Settings > Billing > Payment Methods. Upgrades are prorated immediately, and downgrades apply at the end of the current billing cycle."
    },
    {
        "id": "KB-201",
        "category": "account",
        "title": "Password Reset and 2FA Lockout Recovery",
        "keywords": ["password", "reset", "2fa", "two-factor", "authenticator", "locked out", "login", "otp", "code"],
        "content": "If you are locked out or cannot receive your 2FA token, click 'Forgot Password' on the login screen to receive a secure recovery magic link. If your 2FA device was lost, support agents can trigger an identity verification email after confirming your registered phone or recovery code."
    },
    {
        "id": "KB-202",
        "category": "account",
        "title": "Account Verification and Email Changes",
        "keywords": ["email change", "verify email", "verification", "profile name", "transfer ownership"],
        "content": "To update your account email address, go to Account Profile > Security > Change Email. A verification link will be sent to both your old and new email addresses to prevent unauthorized takeovers."
    },
    {
        "id": "KB-301",
        "category": "technical",
        "title": "API Rate Limiting and 429 Errors",
        "keywords": ["api", "rate limit", "429", "timeout", "latency", "headers", "token limit"],
        "content": "Standard API rate limits are 120 requests/minute for Starter and 1000 requests/minute for Enterprise. Check the 'X-RateLimit-Remaining' and 'Retry-After' response headers. If you require higher throughput, request a quota increase through your account manager."
    },
    {
        "id": "KB-302",
        "category": "technical",
        "title": "Database Connection Drops and SSL Handshake Failures",
        "keywords": ["database", "postgres", "ssl", "connection refused", "timeout", "500", "504", "server error"],
        "content": "Ensure your database client enforces TLS 1.3. For server connection timeouts, check your IP whitelist in the Cloud Console > Security > IP Access Rules. Set connection pool sizes between 10 and 50 connections to prevent resource exhaustion."
    },
    {
        "id": "KB-401",
        "category": "bug",
        "title": "Reporting Web & Mobile App Glitches",
        "keywords": ["bug", "crash", "blank screen", "button broken", "error 500", "not working", "fails", "glitch", "broken"],
        "content": "When reporting a software defect, please provide your operating system, browser/app version, exact steps to reproduce, and any console error logs or screenshots. Our engineering triage team reviews bug reports with a 4-hour SLA."
    },
    {
        "id": "KB-501",
        "category": "feature_request",
        "title": "Product Roadmap and Feature Suggestions",
        "keywords": ["feature", "request", "suggest", "roadmap", "integration", "enhancement", "wishlist"],
        "content": "We love customer ideas! All feature requests are forwarded directly to the Product Management team. Once a request receives 10+ votes on our community portal, it is reviewed for inclusion in the upcoming quarterly roadmap sprint."
    }
]

def search_knowledge_base(query: str, category: str = None) -> List[Dict[str, str]]:
    """Search knowledge base snippets matching query keywords or category."""
    query_lower = query.lower()
    matches = []
    for article in KNOWLEDGE_BASE:
        score = 0
        if category and article["category"].lower() == category.lower():
            score += 2
        for kw in article["keywords"]:
            if kw in query_lower:
                score += 1
        if score > 0:
            matches.append((score, article))
    
    matches.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in matches[:2]]
