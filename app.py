"""CampusFix AI - Streamlit front end (voice in, voice out, admin dashboard)."""
import hashlib
import json
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
try:  # Streamlit Community Cloud keeps secrets in st.secrets
    for _k in ("OPENAI_API_KEY", "ADMIN_PIN", "LLM_MODEL", "STT_MODEL"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass

from agent import voice  # noqa: E402
from agent.conversation import ConversationAgent  # noqa: E402
from database import db  # noqa: E402

st.set_page_config(page_title="CampusFix AI", page_icon="🛠️", layout="centered")

# ----------------------------------------------------------------- session
ss = st.session_state
ss.setdefault("agent", ConversationAgent())
ss.setdefault("messages", [])        # [{"role", "text"}]
ss.setdefault("mic_n", 0)            # bump to reset the mic widget
ss.setdefault("last_audio_hash", None)
ss.setdefault("last_reply_audio", None)
ss.setdefault("autoplay", False)
ss.setdefault("notice", None)
agent: ConversationAgent = ss.agent

# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Settings")
    if not os.getenv("OPENAI_API_KEY"):
        st.error("OPENAI_API_KEY is not set. Voice transcription won't work, and the agent "
                 "will run in degraded rule-based mode.")
    reply_lang = st.selectbox("Reply language", ["Auto (match the student)", "English", "Telugu"])
    agent.reply_language = {"English": "en", "Telugu": "te"}.get(reply_lang, "auto")
    stt_hint = st.selectbox("Speech language hint", ["Auto-detect", "English", "Telugu"],
                            help="Whisper can mis-detect Telugu-English mixes. Force a language if it does.")
    stt_code = {"English": "en", "Telugu": "te"}.get(stt_hint)
    agent.simulate_db_failure = st.checkbox("Simulate database failure (demo)", value=False,
                                            help="Ticket creation will fail. The agent must say the complaint was NOT registered.")
    if st.button("Start new conversation"):
        agent.reset()
        ss.messages, ss.last_reply_audio, ss.autoplay = [], None, False
        st.rerun()
    with st.expander("Agent state (debug)"):
        st.code(json.dumps(agent.snapshot(), indent=2, ensure_ascii=False), language="json")


def process_text(text: str) -> None:
    ss.messages.append({"role": "user", "text": text})
    reply = agent.handle(text)
    ss.messages.append({"role": "assistant", "text": reply.text})
    ss.last_reply_audio = voice.synthesize(reply.text, reply.lang)
    ss.autoplay = ss.last_reply_audio is not None
    if reply.degraded:
        ss.notice = "The AI model was unreachable for that turn, so simpler rules were used. Answers may be less accurate."


tab_student, tab_admin = st.tabs(["Talk to CampusFix", "Admin dashboard"])

# ------------------------------------------------------------ student tab
with tab_student:
    st.title("CampusFix AI")
    st.caption("Report a hostel or campus problem by voice, in English, Telugu, or a mix. "
               "Ask for the status of a ticket any time.")

    audio = st.audio_input("Tap the mic, speak, then tap stop", key=f"mic_{ss.mic_n}")
    if audio is not None:
        data = audio.getvalue()
        h = hashlib.md5(data).hexdigest()
        if h != ss.last_audio_hash:      # never process the same recording twice
            ss.last_audio_hash = h
            try:
                with st.spinner("Listening..."):
                    heard = voice.transcribe(data, stt_code)
            except voice.VoiceError as exc:
                ss.notice = f"I couldn't transcribe that ({exc}). Please try again, or type below."
            else:
                if heard.strip():
                    with st.spinner("Thinking..."):
                        process_text(heard)
                    ss.mic_n += 1
                    st.rerun()
                else:
                    ss.notice = "I didn't hear anything. Please try again, a bit closer to the mic."

    with st.form("text_form", clear_on_submit=True):
        typed = st.text_input("...or type your message (fallback if the mic isn't working)")
        if st.form_submit_button("Send") and typed.strip():
            with st.spinner("Thinking..."):
                process_text(typed.strip())
            st.rerun()

    if ss.notice:
        st.warning(ss.notice)
        ss.notice = None

    if ss.last_reply_audio:
        st.audio(ss.last_reply_audio, format="audio/mp3", autoplay=ss.autoplay)
        ss.autoplay = False

    if not ss.messages:
        st.info("Try saying: \"Room lo fan work avvatledu\" or \"Water problem in hostel\".")
    for m in reversed(ss.messages):
        with st.chat_message("user" if m["role"] == "user" else "assistant"):
            st.write(m["text"])

# ------------------------------------------------------------- admin tab
with tab_admin:
    st.title("Admin dashboard")
    pin_expected = os.getenv("ADMIN_PIN", "admin123")
    pin = st.text_input("Admin PIN", type="password")
    if pin_expected == "admin123":
        st.caption("Using the default PIN. Set ADMIN_PIN before deploying.")
    if pin == pin_expected:
        try:
            tickets = db.list_tickets()
        except Exception as exc:
            st.error(f"Could not read the ticket database: {exc}")
            tickets = []
        if tickets:
            df = pd.DataFrame([t.__dict__ for t in tickets])
            c1, c2, c3 = st.columns(3)
            c1.metric("Total tickets", len(df))
            c2.metric("Open / In progress", int(df["status"].isin(db.OPEN_STATUSES).sum()))
            c3.metric("High / Critical", int(df["urgency"].isin(["High", "Critical"]).sum()))
            st.bar_chart(df["category"].value_counts())
            st.dataframe(df[["ticket_id", "category", "summary", "block", "room", "urgency", "status",
                             "reports_count", "language", "created_at", "admin_note"]],
                         use_container_width=True, hide_index=True)
            with st.form("update_form"):
                tid = st.selectbox("Ticket", [t.ticket_id for t in tickets])
                status = st.selectbox("New status", list(db.ALL_STATUSES))
                note = st.text_input("Note for the student (spoken back when they check status)")
                if st.form_submit_button("Update ticket"):
                    try:
                        ok = db.update_ticket(tid, status, note)
                        st.success(f"{tid} updated.") if ok else st.error("Ticket not found.")
                    except Exception as exc:
                        st.error(f"Update failed: {exc}")
        else:
            st.info("No tickets yet.")
    elif pin:
        st.error("Wrong PIN.")
