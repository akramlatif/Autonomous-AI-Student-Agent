<div align="center">

# 🤖 Autonomous AI Student Agent

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![OpenAI](https://img.shields.io/badge/OpenAI-Whisper%20%7C%20GPT--4o-412991?style=for-the-badge&logo=openai&logoColor=white)](https://openai.com)
[![Selenium](https://img.shields.io/badge/Selenium-43B02A?style=for-the-badge&logo=selenium&logoColor=white)](https://www.selenium.dev/)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

**An intelligent automation system that autonomously attends your online classes, responds when your name is called using your cloned voice, and generates structured lecture notes — all on autopilot.**

[Features](#-features) •
[Architecture](#-architecture) •
[Screenshots](#-screenshots) •
[Setup](#-setup-guide) •
[Usage](#-running-the-agent) •
[Troubleshooting](#%EF%B8%8F-troubleshooting)

</div>

---

## Working with lecture transcripts

From the project root, you can format an existing UTF-8 transcript without
a meeting, microphone, network connection or third-party Python dependencies.

```bash
python main.py --transcript lecture.txt --subject "Operating Systems" --offline
```

Use --output-dir "data/lecture_notes/week 1" to override the configured
destination for one import. Missing folders are created automatically.
Files outside data/lecture_notes may be visible to Git. Export binary
documents as UTF-8 text before importing them.

Offline mode writes the original text as Markdown. Omit `--offline` to request
study notes from the configured provider. OpenAI mode sends transcript sections
to OpenAI. Local mode sends them to the configured Ollama server. Use only
material you have permission to process. Long lectures use multiple requests,
which may increase usage costs. If a provider fails, the document includes
the original text of each affected section. Treat these files as private.

Only one session can use the browser and audio devices at a time. An overlapping
start is skipped. Ctrl+C waits for the active session to save its document.
Voice output requires the optional TTS package and your own local recording.
Use meeting or recording features only with permission and disclose automation.

Run the regression suite with `python -m unittest discover -s tests -v` after
installing `schedule`. Tests use synthetic inputs and mocked devices. No live
meeting, message, recording or provider key is required.

## ✨ Features

| Feature | Description |
|---|---|
| 📅 **Auto-Join** | Joins Zoom, Google Meet, or Teams at scheduled time via Selenium |
| 💬 **WhatsApp Monitor** | Watches class WhatsApp groups for meeting links & joins automatically |
| 🎙️ **Live Transcription** | Converts lecture audio to text in real-time via OpenAI Whisper |
| 📣 **Name Detection** | Detects your name (e.g., "Akram" or "Akram Latif") in real-time |
| 🗣️ **Voice Response** | Replies "Present sir" in your **cloned voice** using XTTS-v2 |
| 🧠 **Smart Q&A** | Answers teacher questions with LLM using live lecture context |
| 📝 **Lecture Notes** | Auto-generates structured Markdown notes after every class |
| 📄 **Summary** | Creates a concise summary at the end of each session |

---

## 🏗️ Architecture

The agent follows a modular pipeline design. Each component runs independently and communicates through a central orchestrator.

<div align="center">

![System Architecture](assets/architecture.png)

</div>

**Pipeline Flow:**
```
Schedule / WhatsApp Link Detected
        ↓
Agent joins meeting (Chrome/Edge via Selenium)
        ↓
Audio capture starts (sounddevice loopback)
        ↓
Whisper transcribes each 5-second chunk
        ↓
Name detector scans transcript
        ↓
   ┌────┴────────────────────────────┐
   │  "Akram" detected               │
   │  Attendance context?  → "Present sir" (instant)
   │  Question context?    → LLM generates answer
   └────┬────────────────────────────┘
        ↓
Cloned voice synthesised (XTTS-v2)
        ↓
Audio routed → Virtual Cable → Meeting mic
        ↓
End of class → Notes & Summary saved
```

---

## 📸 Screenshots

### Agent Running — Live Session
The agent joining a class, listening for audio, detecting the student's name, and responding with a cloned voice:

![Agent Running - Live Session](assets/agent_running.png)

### WhatsApp Monitoring & Scheduling
The agent monitoring WhatsApp groups for meeting links and scheduling auto-joins:

![WhatsApp Monitor & Scheduler](assets/whatsapp_monitor.png)

---

## 🗂️ Project Structure

```
Autonomous-AI-Student-Agent/
│
├── main.py                  # Main entry point & CLI
├── scheduler.py             # Class schedule manager (day/time based)
├── config.json              # All settings — edit this first!
├── requirements.txt         # Python dependencies
├── .env                     # API keys (never committed)
│
├── modules/
│   ├── meeting_joiner.py    # Selenium browser automation (Meet/Zoom/Teams)
│   ├── browser_utils.py     # Shared Edge & Chrome driver builders
│   ├── whatsapp_monitor.py  # WhatsApp Web group monitoring
│   ├── audio_listener.py    # Real-time system audio capture
│   ├── speech_to_text.py    # OpenAI Whisper transcription engine
│   ├── name_detector.py     # Trigger-word & context classifier
│   ├── ai_responder.py      # LLM response generator (OpenAI / Ollama)
│   ├── voice_generator.py   # XTTS-v2 zero-shot voice cloning
│   ├── audio_output.py      # Virtual audio cable routing
│   └── notes_generator.py   # Post-class Markdown note generator
│
├── data/
│   ├── voice_samples/       # Your voice recordings (required!)
│   │   └── reference.wav    # ← Main 30-sec voice sample
│   └── lecture_notes/       # Auto-generated notes go here
│
└── assets/                  # README images
```

---

## 🔧 Setup Guide

### 1. Prerequisites — Install These First

| Tool | Download | Purpose |
|---|---|---|
| Python 3.10+ | [python.org](https://python.org) | Runtime |
| Google Chrome or Edge | Pre-installed | Browser automation |
| VB-Audio Virtual Cable | [vb-audio.com](https://vb-audio.com/Cable/) (free) | Audio routing |
| ffmpeg *(optional)* | [ffmpeg.org](https://ffmpeg.org) | Audio processing |

> **VB-Audio Virtual Cable** is free. After installing it, go to your meeting app's **Audio Settings** and set your **Microphone** to `CABLE Output (VB-Audio Virtual Cable)`.

---

### 2. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/Autonomous-AI-Student-Agent.git
cd Autonomous-AI-Student-Agent
```

### 3. Create a Virtual Environment

```powershell
python -m venv venv
.\venv\Scripts\activate
```

### 4. Install Dependencies

```powershell
pip install -r requirements.txt
```

> ⚠️ First install takes a few minutes. PyTorch and Whisper are large packages.

---

### 5. Configure the Agent

Open `config.json` and update your class schedule:

```json
{
  "student": {
    "name": "Your Name",
    "trigger_words": ["YourFirstName", "Your Full Name"],
    "default_response": "Present sir"
  },
  "schedule": [
    {
      "subject": "Your Subject Name",
      "meeting_url": "https://meet.google.com/YOUR-LINK",
      "platform": "google_meet",
      "day": "Monday",
      "time": "09:00",
      "duration_minutes": 60
    }
  ]
}
```

**Supported platforms:** `google_meet` | `zoom` | `teams`

---

### 6. Set Your API Key

**Option A: OpenAI (cloud)**
```powershell
# Add to .env file
OPENAI_API_KEY=sk-your-key-here
```

**Option B: Ollama (local, free)**
```powershell
# Install Ollama and pull a model
ollama pull llama3
```
Then in `config.json`, set `"use_local_llm": true`

---

### 7. Record Your Voice *(for voice cloning)*

- Record **10–15 minutes** of yourself speaking naturally
- Save the best **30-second** clip as `data/voice_samples/reference.wav`
- Format: `.wav`, 16-bit PCM, 22050 Hz or higher

---

## 🚀 Running the Agent

### Normal Mode *(follows schedule + monitors WhatsApp)*
```powershell
python main.py
```

### Test: Join a Meeting Right Now
```powershell
python main.py --test-join --url "https://meet.google.com/your-link" --platform google_meet
```

### Test: Name Detection *(no meeting needed)*
```powershell
python main.py --test-detect
```

### Test: Voice Cloning Output
```powershell
python main.py --test-voice
```

### Run All Component Tests
```powershell
python main.py --test-all
```

### List Available Audio Devices
```powershell
python main.py --list-devices
```

### Disable WhatsApp Monitoring
```powershell
python main.py --no-whatsapp
```

---

## 📋 Tech Stack

| Component | Technology | Purpose |
|---|---|---|
| Browser Automation | Selenium + undetected-chromedriver | Join meetings, monitor WhatsApp |
| Speech Recognition | OpenAI Whisper (local) | Real-time transcription |
| Voice Cloning | Coqui XTTS-v2 (local, free) | Zero-shot voice synthesis |
| LLM Responses | OpenAI GPT-4o-mini / Ollama | Context-aware Q&A |
| Audio Routing | VB-Audio Virtual Cable | Meeting microphone input |
| Scheduling | Python `schedule` library | Day/time class triggers |
| WhatsApp | Selenium + WhatsApp Web | Group monitoring for links |

---

## 🛠️ Troubleshooting

| Problem | Solution |
|---|---|
| Chrome/Edge doesn't open | Install the latest browser version. Drivers are auto-managed |
| No audio captured | Run `python main.py --list-devices` and set the correct device in `config.json` |
| Voice sounds wrong | Record a longer, cleaner `reference.wav` (at least 30s, quiet room) |
| Meeting join fails | Check if the URL works in a normal browser; some meetings require sign-in |
| Ollama not responding | Make sure Ollama is running: `ollama serve` |
| WhatsApp QR timeout | Scan the QR code within 2 minutes on first run; subsequent runs are automatic |

---

## 📁 Lecture Notes Output

After each class, structured notes are saved as Markdown:
```
data/lecture_notes/2026-05-24_09-00-00_Operating_Systems_0123456789.md
```

Example output:
```markdown
# Operating Systems — Lecture Notes
**Date**: May 24, 2026 09:00

## Key Topics
- Process scheduling
  - Round Robin algorithm
  - Priority scheduling
  - Multilevel queue scheduling

## Summary
Today's lecture covered process scheduling algorithms with a focus
on Round Robin and priority-based approaches...
```

---

## 🤝 Contributing

Contributions are welcome! Feel free to open issues or submit pull requests.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

<div align="center">

**Built by Akram Latif** • Autonomous AI Student Agent v1.0

⭐ Star this repo if you found it useful!

</div>
