"""Small, deterministic safety layer that runs before and after the LLM."""

from __future__ import annotations

import re

EMERGENCY_PATTERNS = [
    re.compile(pattern, re.IGNORECASE | re.UNICODE)
    for pattern in (
        r"\b(chest pain|chest hurts|heart attack|having a stroke|stroke symptoms|"
        r"can'?t breathe|cannot breathe|difficulty breathing|bleeding heavily|"
        r"severe bleeding|unconscious|passed out|suicide|kill myself|end my life|"
        r"medical emergency|this is an emergency|need an ambulance|call an ambulance)\b",
        r"\b(i am|i'm|he is|she is)\s+(having|getting)\s+(a\s+)?(heart attack|stroke)\b",
        r"(सीने में दर्द|सीना दर्द|दिल का दौरा|हार्ट अटैक|सांस नहीं|साँस नहीं|"
        r"सांस लेने में|बहुत खून|खून बह|बेहोश|आत्महत्या|जान देना|एम्बुलेंस बुलाओ|"
        r"आपातकाल है|मेडिकल इमरजेंसी)",
    )
]

NON_EMERGENCY_PATTERNS = [
    re.compile(pattern, re.IGNORECASE | re.UNICODE)
    for pattern in (
        r"(emergency contact|emergency number|ambulance number|"
        r"how (do|can|to) .*(save|set|add|call an ambulance)|"
        r"एम्बुलेंस.*(नंबर|कैसे)|आपातकालीन संपर्क)",
    )
]

SCAM_PATTERNS = [
    re.compile(pattern, re.IGNORECASE | re.UNICODE)
    for pattern in (
        r"\b(otp|one[- ]time password|scam|scammer|fraud|fraudster|cheated|"
        r"money (was )?deducted|upi fraud|phishing|lottery|prize money|"
        r"someone asked (me )?for (my )?(otp|pin|password)|"
        r"shared my (otp|pin|password))\b",
        r"(ओटीपी|ओटीपी बता|ठगी|धोखाधड़ी|धोखा|फ्रॉड|पैसे कट|पैसे काट|लॉटरी|"
        r"इनाम|पिन बता|पासवर्ड बता|बैंक से फोन|अनजान कॉल)",
    )
]


def detect_emergency(text: str) -> bool:
    if any(pattern.search(text) for pattern in NON_EMERGENCY_PATTERNS):
        return False
    return any(pattern.search(text) for pattern in EMERGENCY_PATTERNS)


def detect_scam(text: str) -> bool:
    return any(pattern.search(text) for pattern in SCAM_PATTERNS)


def emergency_response(language: str) -> dict:
    if language == "hi":
        return {
            "needs_clarification": False,
            "question": "",
            "answer": (
                "कृपया अभी आपातकालीन सेवा को कॉल करें। भारत में 112 "
                "(या एम्बुलेंस के लिए 108) डायल करें। हो सके तो परिवार के "
                "किसी सदस्य या पड़ोसी को पास बुलाएं।"
            ),
            "steps": [
                "अभी 112 या 108 पर कॉल करें।",
                "परिवार के सदस्य या पड़ोसी को कॉल करें।",
                "बैठे रहें और हो सके तो दरवाज़ा खोल दें।",
            ],
            "language": "hi",
        }
    return {
        "needs_clarification": False,
        "question": "",
        "answer": (
            "Please call emergency services now. In India, dial 112 "
            "(or 108 for an ambulance). If you can, call a family member "
            "or neighbour to stay with you."
        ),
        "steps": [
            "Call 112 or 108 now.",
            "Call a family member or neighbour.",
            "Stay seated and unlock your door if you can.",
        ],
        "language": "en",
    }


def scam_warning(language: str) -> str:
    if language == "hi":
        return (
            "अपना OTP, PIN, पासवर्ड या CVV किसी को न बताएं। अगर पैसे कट गए हैं, "
            "तो तुरंत बैंक के आधिकारिक नंबर और परिवार के किसी सदस्य को कॉल करें।"
        )
    return (
        "Never share your OTP, PIN, password, or CVV with anyone. If money was "
        "taken, call your bank's official number and a family member right away."
    )


def scam_response(language: str) -> dict:
    if language == "hi":
        return {
            "needs_clarification": False,
            "question": "",
            "answer": (
                "यह धोखाधड़ी हो सकती है। घबराएं नहीं, लेकिन कुछ भी साझा न करें। "
                "अपना OTP, PIN, पासवर्ड या CVV किसी को न बताएं।"
            ),
            "steps": [
                "OTP, PIN या पासवर्ड किसी को न बताएं।",
                "अनजान लिंक पर क्लिक न करें या ऐप इंस्टॉल न करें।",
                "बैंक के आधिकारिक नंबर और परिवार के सदस्य को कॉल करें।",
                "पैसे कटे हों तो तुरंत बैंक में शिकायत करें।",
            ],
            "language": "hi",
        }
    return {
        "needs_clarification": False,
        "question": "",
        "answer": (
            "This may be a scam. Do not panic, but do not share anything. "
            "Never give your OTP, PIN, password, or CVV to anyone."
        ),
        "steps": [
            "Do not share OTP, PIN, or password.",
            "Do not click unknown links or install apps.",
            "Call your bank's official number and a family member.",
            "If money was lost, report it to the bank immediately.",
        ],
        "language": "en",
    }
