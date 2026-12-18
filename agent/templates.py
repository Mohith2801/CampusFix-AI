"""Deterministic reply templates (English + Telugu).

Anything that states a FACT (ticket ID, status, success/failure) comes from these
templates, never from the LLM. The LLM is only allowed to phrase follow-up questions.
"""
from __future__ import annotations

URGENCY_TE = {"Low": "తక్కువ", "Medium": "మధ్యస్థం", "High": "ఎక్కువ", "Critical": "అత్యవసరం"}
STATUS_TE = {"Open": "తెరిచి ఉంది", "In Progress": "పురోగతిలో ఉంది",
             "Resolved": "పరిష్కరించబడింది", "Closed": "మూసివేయబడింది"}

T = {
    "greeting": {
        "en": "Hi, I'm CampusFix. Tell me what's wrong on campus or in your hostel, or ask me for the status of a ticket.",
        "te": "నమస్కారం! నేను క్యాంపస్‌ఫిక్స్. మీ సమస్య ఏమిటో చెప్పండి, లేదా టికెట్ స్థితి అడగండి.",
    },
    "thanks": {
        "en": "You're welcome! Tell me if there's anything else.",
        "te": "ధన్యవాదాలు! ఇంకేదైనా సమస్య ఉంటే చెప్పండి.",
    },
    "not_understood": {
        "en": "Sorry, I didn't catch that. Could you say it again?",
        "te": "క్షమించండి, అర్థం కాలేదు. మళ్లీ చెప్పగలరా?",
    },
    "understood": {"en": "I understand: {summary}. ", "te": "అర్థమైంది: {summary}. "},
    "ask_detail_opts": {
        "en": "Could you tell me a bit more? For example: {options}. ",
        "te": "సమస్య గురించి కొంచెం వివరంగా చెప్పగలరా? ఉదాహరణకు: {options}. ",
    },
    "ask_detail": {
        "en": "Could you describe the problem in a bit more detail? ",
        "te": "సమస్య గురించి కొంచెం వివరంగా చెప్పగలరా? ",
    },
    "ask_block_room": {"en": "Which block and room number is this?", "te": "ఇది ఏ బ్లాక్, ఏ గది నంబర్‌లో ఉంది?"},
    "ask_block": {"en": "Which block is this in?", "te": "ఇది ఏ బ్లాక్‌లో ఉంది?"},
    "ask_room": {"en": "Which room number or place is it?", "te": "గది నంబర్ లేదా ప్రదేశం ఏమిటి?"},
    "confirm_summary": {
        "en": "Here's what I'll file: {summary}. Location: block {block}, room {room}. Priority: {urgency}. "
              "Is that correct? Say yes to submit, or tell me what to change.",
        "te": "నేను నమోదు చేయబోయేది: {summary}. స్థానం: బ్లాక్ {block}, గది {room}. ప్రాధాన్యత: {urgency}. "
              "సరైనదేనా? సమర్పించడానికి అవును అనండి, లేదా ఏం మార్చాలో చెప్పండి.",
    },
    "what_to_change": {
        "en": "No problem. What should I change? You can tell me the correct block, room, or problem.",
        "te": "సరే. ఏం మార్చాలి? సరైన బ్లాక్, గది లేదా సమస్య చెప్పండి.",
    },
    "ticket_created": {
        "en": "Done. Your complaint is registered. Your ticket ID is {tid}. Issue: {summary}, block {block}, "
              "room {room}, priority {urgency}. You can ask me for its status any time using this ID.",
        "te": "మీ ఫిర్యాదు నమోదు అయింది. మీ టికెట్ ఐడి {tid}. సమస్య: {summary}. బ్లాక్ {block}, గది {room}. "
              "ప్రాధాన్యత: {urgency}. స్థితి తెలుసుకోవడానికి ఈ ఐడి చెప్పండి.",
    },
    "ticket_failed": {
        "en": "I'm sorry, a technical problem stopped me from saving your complaint, so it has NOT been "
              "registered. Say yes to try again, or please contact your warden directly.",
        "te": "క్షమించండి, సాంకేతిక సమస్య వల్ల మీ ఫిర్యాదు నమోదు కాలేదు. మళ్లీ ప్రయత్నించడానికి అవును అనండి, "
              "లేదా దయచేసి వార్డెన్‌ను నేరుగా సంప్రదించండి.",
    },
    "duplicate": {
        "en": "There is already an open ticket for something similar: {tid}, {summary}, currently {status}. "
              "Is yours the same problem? Say yes to add your report to that ticket, or no to file a separate one.",
        "te": "ఇలాంటి సమస్యకు ఇప్పటికే టికెట్ {tid} తెరిచి ఉంది: {summary}. స్థితి: {status}. ఇదే సమస్య అయితే అవును అనండి, "
              "వేరే సమస్య అయితే కాదు అనండి.",
    },
    "merged": {
        "en": "Okay, I've added your report to ticket {tid}. The team can see that more than one person is affected.",
        "te": "సరే, మీ రిపోర్ట్‌ను టికెట్ {tid}కి జోడించాను. ఒకరి కంటే ఎక్కువ మంది ప్రభావితమయ్యారని బృందానికి తెలుస్తుంది.",
    },
    "merge_failed": {
        "en": "I'm sorry, I couldn't update ticket {tid} just now, so nothing was changed. "
              "Say yes to try again, or no to file a separate ticket.",
        "te": "క్షమించండి, ఇప్పుడు టికెట్ {tid}ను అప్‌డేట్ చేయలేకపోయాను, కాబట్టి ఏ మార్పూ జరగలేదు. మళ్లీ ప్రయత్నించడానికి "
              "అవును, వేరే టికెట్ కోసం కాదు అనండి.",
    },
    "status": {
        "en": "Ticket {tid} is {status}. Issue: {summary}.{note}",
        "te": "టికెట్ {tid} స్థితి: {status}. సమస్య: {summary}.{note}",
    },
    "status_note": {"en": " Note from the team: {note}.", "te": " బృందం నోట్: {note}."},
    "status_not_found": {
        "en": "I couldn't find a ticket with that ID. Please say it again, for example C F 1 0 0 1.",
        "te": "ఈ ఐడితో టికెట్ కనబడలేదు. దయచేసి ఐడిని మళ్లీ చెప్పండి, ఉదాహరణకు సి ఎఫ్ 1 0 0 1.",
    },
    "ask_ticket_id": {
        "en": "Sure. What is your ticket ID? For example, C F 1 0 0 1.",
        "te": "సరే. మీ టికెట్ ఐడి చెప్పండి, ఉదాహరణకు సి ఎఫ్ 1 0 0 1.",
    },
    "status_error": {
        "en": "Sorry, I can't look up ticket details right now. Please try again in a moment.",
        "te": "క్షమించండి, ఇప్పుడు టికెట్ వివరాలు పొందలేకపోయాను. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి.",
    },
    "cancelled": {
        "en": "Okay, I've cancelled that. Tell me if there's anything else.",
        "te": "సరే, రద్దు చేశాను. ఇంకేదైనా ఉంటే చెప్పండి.",
    },
    "safety": {
        "en": "This sounds urgent. Please contact your warden or campus security right away. I'm also filing an urgent ticket.",
        "te": "ఇది అత్యవసరంగా అనిపిస్తోంది. వెంటనే వార్డెన్ లేదా క్యాంపస్ సెక్యూరిటీని సంప్రదించండి. నేను కూడా అత్యవసర టికెట్ నమోదు చేస్తున్నాను.",
    },
}


def render(key: str, lang: str = "en", **kw) -> str:
    lang = "te" if lang == "te" else "en"
    if lang == "te":
        if "urgency" in kw:
            kw["urgency"] = URGENCY_TE.get(kw["urgency"], kw["urgency"])
        if "status" in kw:
            kw["status"] = STATUS_TE.get(kw["status"], kw["status"])
    return T[key][lang].format(**kw)
