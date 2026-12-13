# HirePilot AI 🚀

HirePilot AI is an advanced, fully autonomous AI Interview and Proctoring Platform designed to streamline technical screening. It conducts dynamic, voice-based technical interviews while simultaneously enforcing strict computer-vision proctoring to ensure candidate integrity.

## ✨ Core Features

*   **Autonomous Interviewing Engine:** Powered by LangGraph and Groq, the AI dynamically generates interview questions by cross-referencing the candidate's resume with the target Job Description (70/30 weightage).
*   **Adaptive Follow-Ups:** The AI evaluates responses in real-time. If a candidate gives a shallow answer, the system automatically pivots to ask deep, penetrating follow-up questions to test their true understanding.
*   **Computer Vision Proctoring:** Uses highly memory-optimized OpenCV Haar Cascades to monitor the candidate's webcam feed every 5 seconds. It detects multiple faces and missing candidates, instantly adjusting a "Trust Score."
*   **Automated Email Delivery:** Automatically sends beautifully formatted HTML emails to candidates containing their secure interview links using the Resend API.
*   **Time-Sensitive Security:** Interview links are strictly tied to the candidate's verified email address and expire automatically after 24 hours.
*   **Browser-Level Security:** Enforces strict tab-visibility tracking. Switching tabs or exiting fullscreen during the interview immediately deducts trust points.
*   **Recruiter Dashboard:** Provides recruiters with a real-time overview of all active and completed sessions, displaying candidate details, final evaluations, and a granular breakdown of any proctoring violations.
*   **Text-to-Speech (TTS):** Provides a fully immersive experience by converting the AI's dynamically generated questions into natural-sounding speech.

## 🛠️ Technology Stack

*   **Backend:** Python, FastAPI, Resend API
*   **AI & State Management:** LangGraph, Groq API (LLaMA 3.3 70B & 3.1 8B)
*   **Computer Vision:** OpenCV (Haar Cascades for lightweight cloud deployment)
*   **Database & Cache:** PostgreSQL (for persistent records), Redis (for active session state)
*   **Frontend:** Vanilla JavaScript, HTML5, CSS3, WebRTC (MediaRecorder API)
*   **Infrastructure:** Render (Cloud Deployment), Docker, Docker Compose

## 🚀 Running Locally

You can spin up the entire architecture using Docker Compose.

### Prerequisites
- Docker and Docker Compose installed on your machine.
- A free API key from [Groq](https://console.groq.com/keys).
- A free API key from [Resend](https://resend.com) for sending emails.

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/18-aman/HirePilot-AI.git
   cd HirePilot-AI
   ```

2. **Configure Environment Variables**
   Create a `.env` file in the root directory and add your API keys:
   ```ini
   GROQ_API_KEY=your_groq_api_key_here
   RESEND_API_KEY=your_resend_api_key_here
   DATABASE_URL=postgresql://user:password@db/ai_interview
   JWT_SECRET=<private random value of at least 32 characters>
   REDIS_URL=redis://redis:6379/0
   ```

3. **Start the Platform**
   ```bash
   docker-compose up --build
   ```

4. **Access the Interfaces**
   - **Recruiter Dashboard:** `http://localhost:8000/recruiter.html`
   - **Candidate Interview Hub:** `http://localhost:8000/candidate.html`

## 🧹 Resetting Data
If you are testing locally and want to wipe all databases, caches, and temporary audio files, simply run the included reset script:
```bash
./reset_data.bat
```

## 📄 License
This project is open-source and available under the MIT License.
