import json
import re
import logging
from typing import Dict, Any, List, Optional
import httpx
from app.core.config import settings
from app.models.ticket import TicketCategory, TicketPriority
from app.schemas.ai import AIComprehensiveAnalysis
from app.services.knowledge_base import search_knowledge_base

logger = logging.getLogger(__name__)

class AIService:
    """
    Intelligent AI Service for Customer Support Ticket Classification,
    Priority & Urgency Detection, Sentiment Analysis, and Suggested Response Generation.
    
    Operates in dual-mode:
    1. Remote LLM (Gemini / OpenAI API) when API key is configured.
    2. Intelligent Local Heuristic / NLP Inference Engine as high-fidelity fallback.
    """

    def __init__(self):
        self.gemini_api_key = settings.GEMINI_API_KEY
        self.openai_api_key = settings.OPENAI_API_KEY
        self.model_name = settings.AI_MODEL_NAME

    async def analyze_ticket(
        self,
        title: str,
        description: str,
        customer_name: str = "Customer"
    ) -> AIComprehensiveAnalysis:
        """
        Runs comprehensive AI analysis on a ticket:
        - Category classification & confidence
        - Urgency score & priority assignment
        - Sentiment analysis & score
        - Issue summary & tags
        - Contextual suggested draft response
        """
        # Try Remote LLM first if valid API key configured
        if self.gemini_api_key and len(self.gemini_api_key.strip()) > 10:
            try:
                result = await self._analyze_with_gemini(title, description, customer_name)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"Gemini API analysis failed, falling back to local NLP engine: {e}")

        if self.openai_api_key and len(self.openai_api_key.strip()) > 10 and self.openai_api_key.startswith("sk-"):
            try:
                result = await self._analyze_with_openai(title, description, customer_name)
                if result:
                    return result
            except Exception as e:
                logger.warning(f"OpenAI API analysis failed, falling back to local NLP engine: {e}")

        # Local High-Fidelity Heuristic NLP Engine
        return self._analyze_with_heuristic_engine(title, description, customer_name)

    async def _analyze_with_gemini(self, title: str, description: str, customer_name: str) -> Optional[AIComprehensiveAnalysis]:
        """Calls Google Gemini API to analyze ticket using JSON structured output."""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent?key={self.gemini_api_key}"
        
        prompt = f"""
You are an expert AI customer support triage agent. Analyze the following support ticket and return a strict JSON object.
Title: {title}
Description: {description}
Customer Name: {customer_name}

Categories allowed: billing, technical, account, feature_request, bug, general
Priorities allowed: low, medium, high, urgent
Sentiment allowed: positive, neutral, negative, frustrated

Respond ONLY with valid JSON with this exact schema:
{{
  "category": "billing|technical|account|feature_request|bug|general",
  "confidence_score": 0.95,
  "priority": "low|medium|high|urgent",
  "urgency_score": 8.5,
  "sentiment": "frustrated",
  "sentiment_score": -0.8,
  "summary": "Customer charged twice for annual subscription and requests refund.",
  "tags": ["billing", "duplicate-charge", "refund"],
  "estimated_resolution_hours": 4.0,
  "suggested_response": "Dear {customer_name},\\n\\nThank you for reaching out..."
}}
"""
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "response_mime_type": "application/json"}
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(text)
                return AIComprehensiveAnalysis(
                    category=TicketCategory(parsed["category"]),
                    confidence_score=float(parsed["confidence_score"]),
                    priority=TicketPriority(parsed["priority"]),
                    urgency_score=float(parsed["urgency_score"]),
                    sentiment=str(parsed["sentiment"]),
                    sentiment_score=float(parsed["sentiment_score"]),
                    summary=str(parsed["summary"]),
                    tags=list(parsed.get("tags", [])),
                    estimated_resolution_hours=float(parsed.get("estimated_resolution_hours", 24.0)),
                    suggested_response=str(parsed["suggested_response"])
                )
        return None

    async def _analyze_with_openai(self, title: str, description: str, customer_name: str) -> Optional[AIComprehensiveAnalysis]:
        """Calls OpenAI API to analyze ticket."""
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.openai_api_key}", "Content-Type": "application/json"}
        prompt = f"""Analyze this ticket:
Title: {title}
Description: {description}
Customer: {customer_name}
Format output as JSON with fields: category, confidence_score, priority, urgency_score, sentiment, sentiment_score, summary, tags, estimated_resolution_hours, suggested_response."""
        
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": "You are a professional customer support AI classifier. Return JSON only."},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                return AIComprehensiveAnalysis(
                    category=TicketCategory(parsed["category"]),
                    confidence_score=float(parsed["confidence_score"]),
                    priority=TicketPriority(parsed["priority"]),
                    urgency_score=float(parsed["urgency_score"]),
                    sentiment=str(parsed["sentiment"]),
                    sentiment_score=float(parsed["sentiment_score"]),
                    summary=str(parsed["summary"]),
                    tags=list(parsed.get("tags", [])),
                    estimated_resolution_hours=float(parsed.get("estimated_resolution_hours", 24.0)),
                    suggested_response=str(parsed["suggested_response"])
                )
        return None

    def _analyze_with_heuristic_engine(
        self,
        title: str,
        description: str,
        customer_name: str
    ) -> AIComprehensiveAnalysis:
        """
        Sophisticated Rule & NLP Classifier:
        Uses token frequency, intent indicators, sentiment lexicon, and KB RAG.
        """
        text = f"{title} {description}".lower()

        # 1. Category Detection
        category_scores = {
            TicketCategory.BILLING: 0,
            TicketCategory.ACCOUNT: 0,
            TicketCategory.TECHNICAL: 0,
            TicketCategory.BUG: 0,
            TicketCategory.FEATURE_REQUEST: 0,
            TicketCategory.GENERAL: 1
        }

        billing_kw = ["invoice", "charge", "charged", "billing", "refund", "credit card", "payment", "subscription", "price", "overpaid", "cost", "receipt", "plan"]
        account_kw = ["login", "password", "2fa", "two-factor", "authenticator", "locked", "account", "profile", "sign in", "reset password", "email verification", "credentials"]
        tech_kw = ["api", "database", "latency", "timeout", "server", "endpoint", "sdk", "gateway", "ssl", "handshake", "500 error", "429", "webhook", "cors"]
        bug_kw = ["bug", "glitch", "crash", "broken", "fails", "error", "not working", "blank page", "freeze", "unexpected", "reproduce", "regression"]
        feature_kw = ["feature", "request", "suggest", "enhancement", "wishlist", "roadmap", "integration", "would be great", "can we have", "add support"]

        for kw in billing_kw:
            if kw in text: category_scores[TicketCategory.BILLING] += 3
        for kw in account_kw:
            if kw in text: category_scores[TicketCategory.ACCOUNT] += 3
        for kw in tech_kw:
            if kw in text: category_scores[TicketCategory.TECHNICAL] += 3
        for kw in bug_kw:
            if kw in text: category_scores[TicketCategory.BUG] += 3
        for kw in feature_kw:
            if kw in text: category_scores[TicketCategory.FEATURE_REQUEST] += 3

        best_category = max(category_scores.items(), key=lambda x: x[1])[0]
        max_score = category_scores[best_category]
        confidence = min(0.70 + (max_score * 0.04), 0.98) if max_score > 1 else 0.65

        # 2. Sentiment Analysis
        frustrated_kw = ["angry", "furious", "unacceptable", "scam", "worst", "ridiculous", "immediately", "lawsuit", "cancel my account", "terrible", "waste of money", "disaster", "emergency"]
        negative_kw = ["frustrated", "annoyed", "confused", "problem", "issue", "trouble", "fail", "slow", "broken", "cannot", "can't", "disappointed", "stuck", "error", "errors", "down", "outage", "unreachable", "crash"]
        positive_kw = ["thanks", "thank you", "great", "love", "helpful", "appreciate", "kindly", "excellent", "pleased", "awesome"]

        sentiment = "neutral"
        sentiment_score = 0.0

        frustrated_hits = sum(1 for kw in frustrated_kw if kw in text)
        negative_hits = sum(1 for kw in negative_kw if kw in text)
        positive_hits = sum(1 for kw in positive_kw if kw in text)

        if frustrated_hits >= 2 or (frustrated_hits >= 1 and negative_hits >= 2):
            sentiment = "frustrated"
            sentiment_score = -0.85
        elif negative_hits > positive_hits:
            sentiment = "negative"
            sentiment_score = max(-0.70, -0.25 * negative_hits)
        elif positive_hits > negative_hits:
            sentiment = "positive"
            sentiment_score = min(0.85, 0.3 * positive_hits)
        else:
            sentiment = "neutral"
            sentiment_score = 0.0

        # 3. Urgency & Priority Detection
        urgency_score = 4.0  # Base
        urgent_kw = ["urgent", "asap", "emergency", "production down", "critical", "blocked", "outage", "system down", "data loss", "security breach", "p0", "immediately"]
        high_kw = ["important", "deadline", "revenue", "loss", "broken for all users", "priority", "affecting customers", "cannot work", "severe"]

        for kw in urgent_kw:
            if kw in text: urgency_score += 3.5
        for kw in high_kw:
            if kw in text: urgency_score += 2.0
        if sentiment == "frustrated":
            urgency_score += 2.0
        elif sentiment == "negative":
            urgency_score += 1.0

        urgency_score = min(max(urgency_score, 1.0), 10.0)

        if urgency_score >= 8.0:
            priority = TicketPriority.URGENT
            est_hours = 2.0
        elif urgency_score >= 6.0:
            priority = TicketPriority.HIGH
            est_hours = 6.0
        elif urgency_score >= 4.0:
            priority = TicketPriority.MEDIUM
            est_hours = 24.0
        else:
            priority = TicketPriority.LOW
            est_hours = 48.0

        # 4. Tags Extraction
        tags = [best_category.value]
        if sentiment in ["negative", "frustrated"]:
            tags.append("needs-attention")
        if priority in [TicketPriority.URGENT, TicketPriority.HIGH]:
            tags.append("high-sla")
        for kw in ["api", "refund", "password", "database", "invoice", "crash", "2fa", "subscription"]:
            if kw in text and kw not in tags:
                tags.append(kw)

        # 5. Summary Generation
        summary = f"{title.strip().capitalize()} ({best_category.value.replace('_', ' ').title()})"
        if len(description) > 10:
            clean_desc = re.sub(r'\s+', ' ', description).strip()
            summary = (clean_desc[:120] + "...") if len(clean_desc) > 120 else clean_desc

        # 6. Context-Aware Suggested Response via Knowledge Base
        kb_articles = search_knowledge_base(text, best_category.value)
        kb_context = ""
        if kb_articles:
            kb_context = f"\n\nReference Guide ({kb_articles[0]['title']}):\n{kb_articles[0]['content']}"

        suggested_response = self._generate_suggested_reply(
            customer_name=customer_name,
            title=title,
            category=best_category,
            sentiment=sentiment,
            priority=priority,
            kb_context=kb_context
        )

        return AIComprehensiveAnalysis(
            category=best_category,
            confidence_score=round(confidence, 2),
            priority=priority,
            urgency_score=round(urgency_score, 1),
            sentiment=sentiment,
            sentiment_score=round(sentiment_score, 2),
            summary=summary,
            tags=tags[:5],
            estimated_resolution_hours=est_hours,
            suggested_response=suggested_response
        )

    def deflect_query(self, title: str, description: str = "") -> Dict[str, Any]:
        """
        Self-service AI deflection:
        Matches customer query keywords against Knowledge Base articles to deflect tickets.
        """
        text = f"{title} {description}".strip().lower()
        articles = search_knowledge_base(text)
        
        results = []
        for a in articles:
            relevance = 0.60
            for kw in a.get("keywords", []):
                if kw in text:
                    relevance += 0.12
            relevance = min(round(relevance, 2), 0.98)
            results.append({
                "id": a["id"],
                "category": a["category"],
                "title": a["title"],
                "content": a["content"],
                "relevance_score": relevance
            })

        has_high_match = any(r["relevance_score"] >= 0.75 for r in results)
        
        # Estimate category
        est_cat = None
        if "refund" in text or "charge" in text or "invoice" in text:
            est_cat = TicketCategory.BILLING
        elif "login" in text or "password" in text or "2fa" in text:
            est_cat = TicketCategory.ACCOUNT
        elif "api" in text or "database" in text or "timeout" in text:
            est_cat = TicketCategory.TECHNICAL
        elif "bug" in text or "crash" in text or "error" in text:
            est_cat = TicketCategory.BUG

        return {
            "recommended_articles": results,
            "has_high_confidence_match": has_high_match,
            "suggested_category": est_cat
        }

    def _generate_suggested_reply(
        self,
        customer_name: str,
        title: str,
        category: TicketCategory,
        sentiment: str,
        priority: TicketPriority,
        kb_context: str,
        tone: str = "empathetic"
    ) -> str:
        """Crafts custom tone-adjusted support response drafts (empathetic, technical, executive, concise)."""
        salutation = f"Hi {customer_name},"

        if tone == "technical":
            salutation = f"Hello {customer_name},"
            empathy = f"Our engineering tier has received diagnostic report: '{title}'. We have initiated a telemetry review."
            action = f"System analysis for [{category.value.upper()}]: Inspecting gateway logs, connection pools, and error traces. If reproducible, verify request headers and payload validation."
            sla_note = f"Engineering SLA Priority: {priority.value.upper()}. Target resolution window: {int(priority == TicketPriority.URGENT and 2 or 6)} hours."
            closing = "Regards,\nSRE & Technical Operations\nAutoTicket Diagnostics"
        elif tone == "executive":
            salutation = f"Dear {customer_name},"
            empathy = f"Thank you for contacting Executive Client Services regarding '{title}'. We recognize the critical importance of uninterrupted service to your organization."
            action = f"We have escalated your inquiry directly to our senior lead for {category.value.replace('_', ' ').title()}. Corrective measures and account reviews are currently underway."
            sla_note = f"Your Enterprise SLA tier guarantees prioritized resolution within our expedited timeline ({priority.value.upper()} priority)."
            closing = "Sincerely,\nExecutive Escalations Team\nAutoTicket AI Platform"
        elif tone == "concise":
            salutation = f"Hi {customer_name},"
            empathy = f"We are on it."
            action = f"Your request regarding '{title}' is being handled by our {category.value.replace('_', ' ')} specialists."
            sla_note = f"Priority is set to {priority.value.upper()}. We will notify you as soon as this is updated."
            closing = "Best,\nAutoTicket Support"
        else: # empathetic
            if sentiment == "frustrated":
                empathy = "Thank you for bringing this to our attention. I completely understand how frustrating this situation is, and I apologize for the inconvenience this has caused you."
            elif sentiment == "negative":
                empathy = "Thank you for reaching out to our support team. I'm sorry to hear that you are encountering this issue, and I'd be glad to help resolve it promptly."
            else:
                empathy = f"Thank you for contacting support regarding '{title}'. We are happy to assist you today!"

            if category == TicketCategory.BILLING:
                action = "I have reviewed your account billing records. Our finance system handles automated adjustments promptly, and our team is actively reviewing the transaction details."
            elif category == TicketCategory.ACCOUNT:
                action = "I understand you need assistance accessing your account. Your account security is our top priority, and we have verification procedures in place to get you back in safely."
            elif category == TicketCategory.BUG:
                action = "I have escalated this defect report to our quality engineering team with priority. We are currently analyzing the reproduction steps to deploy a hotfix."
            elif category == TicketCategory.TECHNICAL:
                action = "Our technical operations team has flagged your ticket for diagnostics. We are inspecting service logs and system health metrics to address the root cause."
            elif category == TicketCategory.FEATURE_REQUEST:
                action = "Thank you for sharing your feedback and product enhancement idea! Our product managers review all user suggestions during our roadmap planning."
            else:
                action = "We are currently investigating the details of your inquiry and will follow up with complete next steps shortly."

            if priority == TicketPriority.URGENT:
                sla_note = "Because this is flagged as an urgent priority, our senior tier support engineers are actively reviewing your case. You can expect a direct update within 2 hours."
            else:
                sla_note = "If you have any extra logs, screenshots, or account details to provide in the meantime, please feel free to reply directly to this ticket."

            closing = "Best regards,\nCustomer Support Team\nAutoTicket AI Platform"

        parts = [salutation, empathy, action]
        if kb_context:
            parts.append(kb_context.strip())
        parts.append(sla_note)
        parts.append(closing)

        return "\n\n".join(parts)

ai_service = AIService()
