# 🛠️ CampusFix AI

**A multilingual, voice-powered campus and hostel complaint reporting system.**

CampusFix AI allows students to report hostel and campus issues through natural voice conversations in **English, Telugu, or a mixture of both languages**. The agent understands the complaint, asks for missing information, checks for duplicate reports, creates a ticket, and allows students to check ticket status later.

<p align="center">
  <a href="https://campusfix-ai-fedxechcujrmegydwtytvu.streamlit.app/">
    <strong>🚀 Try CampusFix AI — Live Demo</strong>
  </a>
</p>

<p align="center">
  Built for the Comsync Forward Deployed Engineering Intern Task — Option 1: Voice Agent
</p>

---

## 📌 Problem Statement

Students often report hostel problems through WhatsApp groups, complaint registers, or directly to wardens. These approaches can make it difficult to track complaints, identify repeated issues, and communicate updates.

CampusFix AI addresses this problem through a conversational voice interface that converts natural-language complaints into structured, trackable tickets.

## ✨ Key Features

- **Voice-based interaction:** Students can speak instead of filling out lengthy forms.
- **Multilingual support:** Supports English, Telugu, and Telugu-English mixed conversations.
- **Speech recognition:** Uses OpenAI Whisper to convert speech into text.
- **Intelligent complaint understanding:** Extracts complaint details and identifies the relevant category.
- **Conversational follow-up:** Asks for missing information such as hostel block and room number.
- **Duplicate detection:** Identifies potentially duplicate open complaints.
- **Ticket generation:** Creates a unique complaint ID after successful database registration.
- **Ticket status tracking:** Students can ask for the status of a previously created ticket.
- **Text fallback:** Students can type messages if microphone input fails.
- **Voice responses:** Uses gTTS to convert agent responses into speech.
- **Admin dashboard:** Allows administrators to view complaints and update ticket status.
- **Failure handling:** Handles speech, language-model, and database failures with fallback responses.

## 🧠 How It Works

```text
       Student Voice Input
                |
                v
       Speech Recognition
          (Whisper)
                |
                v
       Conversation Agent
                |
        +-------+-------+
        |               |
        v               v
  Complaint         Follow-up
 Understanding      Questions
        |               |
        +-------+-------+
                |
                v
       Information Collection
                |
                v
        Duplicate Detection
                |
                v
       Student Confirmation
                |
                v
        SQLite Database
                |
                v
          Ticket Created
                |
                v
       Voice / Text Response
```

### Important Design Decision

The language model is used for understanding student messages and phrasing conversational questions.

Core application logic is controlled by Python:

- Conversation state management
- Required information collection
- Duplicate complaint detection
- Ticket creation
- Database operations
- Ticket status responses

This separation helps prevent the language model from inventing ticket IDs or incorrectly claiming that a complaint has been registered.

## 🏗️ Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Frontend | Streamlit |
| Speech-to-Text | OpenAI Whisper |
| Language Model | OpenAI API |
| Text-to-Speech | gTTS |
| Database | SQLite |
| Data Processing | Pandas |
| Environment Management | python-dotenv |
| Testing | Pytest |
| Deployment | Streamlit Community Cloud |

## 🔄 Complaint Workflow

The conversation follows these stages:

1. **Collecting:** Understands the complaint and collects missing details.
2. **Duplicate Check:** Checks whether a similar open complaint already exists.
3. **Confirmation:** Asks the student to confirm the complaint before submission.
4. **Ticket Creation:** Creates a ticket after successful database registration.
5. **Status Tracking:** Allows students to check the status of their ticket.

## 🚨 Failure Handling

The system includes fallback mechanisms for important failure scenarios.

| Scenario | System Behaviour |
|---|---|
| OpenAI API unavailable | Uses rule-based extraction where possible. |
| Speech recognition failure | Displays an error and provides typed input. |
| Empty audio input | Asks the student to try again. |
| Text-to-speech failure | Displays the response as text. |
| Database write failure | Reports that the complaint was NOT registered and retains the draft for retry. |
| Missing room or block | Requests the missing information, with a limit on repeated questions. |
| Emergency-related complaint | Applies Critical priority rules and advises contacting the warden or security immediately. |
| Possible duplicate complaint | Asks the student whether the existing complaint is the same issue. |

## 🔍 Duplicate Complaint Detection

CampusFix AI checks for potential duplicates using:

- Complaint category
- Hostel block
- Room number
- Complaint description
- Existing ticket status
- Complaint creation time

The duplicate check considers open complaints within a seven-day window.

For example, a new complaint about a non-working fan in a room may be flagged if a similar open complaint already exists for that room.

## 📂 Project Structure

```text
CampusFix-AI/
│
├── app.py
│
├── agent/
│   ├── __init__.py
│   ├── conversation.py
│   ├── issue_classifier.py
│   ├── llm.py
│   ├── templates.py
│   ├── ticket_manager.py
│   └── voice.py
│
├── database/
│   ├── __init__.py
│   └── db.py
│
├── prompts/
│   ├── phrase_prompt.txt
│   └── system_prompt.txt
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_classifier.py
│   ├── test_conversation.py
│   └── test_ticket_creation.py
│
├── scripts/
│   └── seed_demo_data.py
│
├── data/
│   └── .gitkeep
│
├── .streamlit/
│   └── config.toml
│
├── .env.example
├── .gitignore
├── requirements.txt
├── SUBMISSION_NOTE.md
└── README.md
```

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/Mohith2801/CampusFix-AI.git

cd CampusFix-AI
```

### 2. Create a Virtual Environment

**Windows:**

```bash
python -m venv .venv

.venv\Scripts\activate
```

**Linux / macOS:**

```bash
python -m venv .venv

source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a reference.

```env
OPENAI_API_KEY=your_openai_api_key

LLM_MODEL=gpt-4o-mini
STT_MODEL=whisper-1

ADMIN_PIN=your_unique_secret_of_at_least_12_characters

CAMPUSFIX_DB_PATH=data/campusfix.db

CAMPUSFIX_SIMULATE_DB_FAILURE=0
```

Replace the API key and admin PIN with your own values.

**Security:** Never upload your `.env` file or expose your API key in a public repository.

### 5. Run the Application

```bash
streamlit run app.py
```

The application will open in your browser.

## 🧪 Running Tests

Run the automated test suite using:

```bash
python -m pytest -q
```

The tests cover complaint classification, conversation workflows, ticket creation, and related application behaviour.

The automated tests use a simulated language-model response, so they do not replace testing with a real API key, microphone, or human users.

## ☁️ Deployment

CampusFix AI is deployed using Streamlit Community Cloud.

**Live Application:**

https://campusfix-ai-fedxechcujrmegydwtytvu.streamlit.app/

To deploy your own instance:

1. Push the project to GitHub.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/).
3. Connect your GitHub repository.
4. Select `app.py` as the application entry point.
5. Configure the required secrets.

Example Streamlit secrets:

```toml
OPENAI_API_KEY = "your_openai_api_key"
ADMIN_PIN = "your_unique_secret_of_at_least_12_characters"
```

**Deployment Note:** Streamlit Community Cloud does not guarantee persistent local SQLite storage across application restarts. A persistent database should be used for production deployment.

## 🎤 Example Conversations

**Example 1: English**

Student:

> There is a water problem in my hostel.

Agent:

> What kind of water problem are you experiencing? Please provide your block and room number.

**Example 2: Telugu-English**

Student:

> Room lo fan work avvatledu.

Agent:

> Understands the fan issue, collects the required details, and proceeds through the complaint workflow.

**Example 3: Ticket Status**

Student:

> What is the status of my complaint?

Agent:

> Checks the ticket and provides its current status.

## ⚖️ Design Trade-offs

Some features were deliberately kept simple to prioritize a reliable end-to-end workflow.

- A single conversational agent was used instead of unnecessary multi-agent orchestration.
- SQLite was selected for a lightweight demonstration.
- Rule-based Python logic controls ticket creation and factual responses.
- A text-input fallback is available when voice recognition fails.
- Authentication, persistent cloud storage, and institutional integrations were left outside the initial prototype.

## 🚧 Known Limitations

- Telugu-English code-switching may sometimes be transcribed incorrectly.
- Telugu text-to-speech pronunciation may need improvement.
- Spoken ticket IDs can be misrecognized by speech recognition.
- Student authentication and ticket ownership are not implemented.
- Anyone who obtains a ticket ID may be able to check its status.
- The admin PIN mechanism does not include rate limiting or full identity management.
- SQLite on Streamlit Community Cloud is not suitable for guaranteed persistent production storage.
- Telugu response templates should be reviewed by native speakers.

## 🚀 Future Improvements

- Integrate college authentication or student SSO.
- Replace SQLite with PostgreSQL for persistent storage.
- Add WhatsApp, SMS, or email notifications.
- Introduce automatic escalation for high-priority complaints.
- Improve Telugu-English speech recognition.
- Add complaint analytics and resolution-time tracking.
- Implement role-based access control for administrators.
- Add persistent conversation and ticket history.

## 🎯 What I Deliberately Left Out

For this prototype, I prioritized completing a working complaint-reporting workflow rather than adding features that were not essential to the core problem.

The initial version does not include:

- Multi-agent orchestration
- Student login and college SSO
- Image-based complaint attachments
- Push notifications
- Model fine-tuning

## 👨‍💻 Developer

**Narra Mohith Charan**

Final-Year Information Technology Student  
IIIT Bhubaneswar

- **GitHub:** https://github.com/Mohith2801
- **Project Repository:** https://github.com/Mohith2801/CampusFix-AI

---

<p align="center">
  <strong>CampusFix AI — Making Campus Complaint Reporting Conversational.</strong>
</p>
