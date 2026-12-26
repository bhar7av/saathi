"""Rule-based helper used when no LLM is reachable.

It still asks clarifying questions, uses the local knowledge base, and keeps
the safety guarantees, so the app is useful even before Ollama is installed.
"""

from __future__ import annotations

import re
from typing import Any

from .knowledge import KnowledgeBase, extract_steps, extract_summary
from .safety import (
    detect_emergency,
    detect_scam,
    emergency_response,
    scam_response,
    scam_warning,
)

GREETINGS = {"hi", "hello", "hey", "namaste", "नमस्ते", "नमस्कार", "हैलो"}
THANKS = {"thanks", "thank you", "thankyou", "dhanyavad", "धन्यवाद", "शुक्रिया", "थैंक्स"}

VAGUE_TEXTS = {
    "help", "help me", "i need help", "can you help", "can you help me",
    "please help", "please help me", "i want to do this", "i want to do something",
    "how do i do this", "how can i do this", "how to do this", "i have a problem",
    "मदद", "मदद करो", "मेरी मदद करो", "मुझे मदद चाहिए", "यह कैसे करें",
    "मुझे यह करना है", "मुझे कुछ करना है", "मैं क्या करूं", "मैं क्या करूँ",
}

CLARIFY_RULES: list[dict[str, Any]] = [
    {
        "name": "bill",
        "triggers": [
            "pay bill", "pay a bill", "pay my bill", "bill payment", "bill pay",
            "बिल भर", "बिल का भुगतान", "बिल पे", "बिल जमा",
        ],
        "specifics": [
            "electricity", "water", "phone", "mobile", "gas", "credit card", "dth",
            "broadband", "bijli", "बिजली", "पानी", "फोन", "गैस", "कार्ड", "डीटीएच",
            "इंटरनेट",
        ],
        "question_en": "Which bill do you want to pay — electricity, water, phone, or gas?",
        "question_hi": "आप कौन-सा बिल भरना चाहते हैं — बिजली, पानी, फोन या गैस?",
    },
    {
        "name": "call",
        "triggers": [
            "call someone", "make a call", "call a person", "call somebody",
            "किसी को कॉल", "कॉल करना", "फोन करना",
        ],
        "specifics": [
            "whatsapp", "video", "family", "son", "daughter", "doctor", "friend",
            "brother", "sister", "व्हाट्सएप", "वीडियो", "बेटा", "बेटी", "डॉक्टर",
            "परिवार", "दोस्त", "भाई", "बहन",
        ],
        "question_en": "Who would you like to call, and would you like a voice call or a video call?",
        "question_hi": "आप किसे कॉल करना चाहते हैं, और वॉइस कॉल या वीडियो कॉल?",
    },
    {
        "name": "medicine",
        "triggers": ["medicine", "medicines", "दवा", "दवाई"],
        "specifics": [
            "reminder", "remind", "alarm", "याद", "रिमाइंडर", "अलार्म", "दिलाना",
            "खुराक", "dose", "tablet", "which", "कौन",
        ],
        "question_en": "Do you want to set a medicine reminder, or ask a question about a medicine?",
        "question_hi": "क्या आप दवा की याद दिलाने वाला अलार्म सेट करना चाहते हैं, या दवा के बारे में पूछना चाहते हैं?",
    },
    {
        "name": "whatsapp",
        "triggers": ["whatsapp", "whatsapp help", "help with whatsapp", "व्हाट्सएप", "वाट्सएप", "व्हाट्सऐप"],
        "specifics": [
            "video", "call", "photo", "picture", "message", "msg", "chat", "status",
            "group", "वीडियो", "कॉल", "फोटो", "तस्वीर", "संदेश", "मैसेज", "चैट", "ग्रुप",
        ],
        "question_en": (
            "What would you like to do on WhatsApp — send a message, make a call, or send a photo?"
        ),
        "question_hi": "आप WhatsApp पर क्या करना चाहते हैं — संदेश भेजना, कॉल करना या फोटो भेजना?",
    },
    {
        "name": "phone",
        "triggers": [
            "help with my phone", "help with phone", "phone help", "use my phone",
            "फोन में मदद", "फोन चलाना", "फोन इस्तेमाल",
        ],
        "specifics": [
            "font", "text size", "volume", "wifi", "wi-fi", "brightness", "photo",
            "camera", "call", "message", "अक्षर", "आवाज़", "वाई", "फोटो", "कैमरा",
            "कॉल", "संदेश",
        ],
        "question_en": (
            "What would you like help with on your phone — text size, volume, Wi-Fi, or something else?"
        ),
        "question_hi": "फोन में आपको किस चीज़ में मदद चाहिए — अक्षर बड़े करना, आवाज़, वाई-फाई या कुछ और?",
    },
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower()).strip(" .!?।")


def _pending_clarification(history: list[dict[str, Any]]) -> str | None:
    if not history:
        return None
    last = history[-1]
    if last.get("role") != "assistant":
        return None
    meta = last.get("meta") or {}
    if not meta.get("needs_clarification"):
        return None
    for turn in reversed(history[:-1]):
        if turn.get("role") == "user":
            return str(turn.get("text") or "")
    return None


class FallbackEngine:
    def __init__(self, knowledge: KnowledgeBase) -> None:
        self.knowledge = knowledge

    def _clarify(self, question_en: str, question_hi: str, language: str) -> dict:
        question = question_hi if language == "hi" else question_en
        return {
            "needs_clarification": True,
            "question": question,
            "answer": "",
            "steps": [],
            "language": language,
        }

    def _match_rule(self, text: str) -> dict[str, Any] | None:
        normalized = _normalize(text)
        for rule in CLARIFY_RULES:
            if not any(trigger in normalized for trigger in rule["triggers"]):
                continue
            if any(specific in normalized for specific in rule["specifics"]):
                continue
            return rule
        return None

    def answer(
        self,
        text: str,
        language: str,
        history: list[dict[str, Any]] | None = None,
    ) -> dict:
        history = history or []
        language = "hi" if language == "hi" else "en"
        normalized = _normalize(text)

        if detect_emergency(text):
            return emergency_response(language)
        if detect_scam(text):
            return scam_response(language)

        if normalized in GREETINGS:
            return {
                "needs_clarification": False,
                "question": "",
                "answer": (
                    "नमस्ते! मैं साथी हूँ। आपको किस चीज़ में मदद चाहिए?"
                    if language == "hi"
                    else "Hello! I am Saathi. What would you like help with?"
                ),
                "steps": [],
                "language": language,
            }
        if normalized in THANKS:
            return {
                "needs_clarification": False,
                "question": "",
                "answer": (
                    "आपका स्वागत है। मदद चाहिए तो बताइए।"
                    if language == "hi"
                    else "You're welcome. I'm here if you need help."
                ),
                "steps": [],
                "language": language,
            }

        pending = _pending_clarification(history)
        query = f"{pending} {text}" if pending else text

        if not pending:
            rule = self._match_rule(text)
            if rule:
                return self._clarify(rule["question_en"], rule["question_hi"], language)
            if normalized in VAGUE_TEXTS:
                return self._clarify(
                    "What would you like help with? For example: WhatsApp, paying a bill, "
                    "or a medicine reminder.",
                    "आपको किस चीज़ में मदद चाहिए? जैसे: WhatsApp, बिल भरना, या दवा की याद।",
                    language,
                )

        results = self.knowledge.lexical_search(query, language=language, limit=3)
        if not results:
            results = self.knowledge.lexical_search(query, language=None, limit=3)

        if results and results[0][0] >= 0.25:
            score, chunk = results[0]
            steps = extract_steps(chunk.text)[:6]
            summary = extract_summary(chunk.text)
            intro = "इसे ऐसे करें:" if language == "hi" else "Here is how to do it:"
            answer = summary or intro
            if detect_scam(text):
                answer = f"{answer}\n\n{scam_warning(language)}"
            return {
                "needs_clarification": False,
                "question": "",
                "answer": answer,
                "steps": steps,
                "language": language,
                "sources": [
                    {
                        "title": chunk.title,
                        "source": chunk.source,
                        "language": chunk.language,
                        "score": round(score, 3),
                    }
                ],
            }

        if language == "hi":
            answer = (
                "मुझे इसके बारे में पूरी जानकारी नहीं है। कृपया परिवार के किसी सदस्य से पूछें, "
                "या मुझे थोड़ा और बताएं।"
            )
        else:
            answer = (
                "I am not sure about that yet. Please ask a family member, or tell me "
                "a little more about what you want to do."
            )
        return {
            "needs_clarification": False,
            "question": "",
            "answer": answer,
            "steps": [],
            "language": language,
        }
