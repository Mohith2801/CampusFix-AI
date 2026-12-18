# CampusFix AI - submission note

> Fill in the bracketed parts after you have tested with a real person. Do not submit invented results:
> Comsync will ask you to explain and debug live.

**Option:** 1 - Voice agent

## Who it is for and why I picked it
Students living in college hostels, and wardens who receive vague, scattered complaints.
[Add your own story: a real problem you or a friend had, e.g. a broken fan or water outage that took days to fix.]

## What broke, and what I did about it
Fill from your real testing. Things worth checking (each is a likely failure point):
1. [Whisper mis-detecting Telugu-English mix -> what you saw / what you changed]
2. [Telugu TTS mispronouncing English words or ticket IDs -> what you saw]
3. [Agent asking the same question repeatedly -> fixed with MAX_ASKS = 2]
4. [LLM returning a block/room the student never said -> prompt rule "never invent", plus tests]
5. [Database failure -> agent must say NOT registered (tested with the simulate switch)]

## What the other person said or did
[Who tested it, what they said, where they got confused, what you changed afterwards.]

## What I would build next with one more week
- Streaming voice for lower latency
- Warden notifications and SLA timers on High / Critical tickets
- Postgres, student login, ticket ownership
- Native-speaker review of Telugu phrasing and a proper Telugu TTS voice
- Auto-escalation when many students report the same issue

## Tools and AI systems used
- ChatGPT for choosing and scoping the idea; Claude to generate the initial codebase
- OpenAI Whisper (speech-to-text), OpenAI gpt-4o-mini (understanding and phrasing), gTTS (text-to-speech)
- Streamlit, SQLite, pytest

## Links
- Live app: [URL]
- GitHub: [URL]
- Demo video (under 5 min, real person using it): [URL]
