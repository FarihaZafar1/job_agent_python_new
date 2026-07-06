# 🤖 Fariha's Agentic Job Search System (Python/FastAPI)

Full Python backend with **spaCy + scikit-learn NLP** for CV-job matching, Playwright for scraping/applying, Groq LLM for natural language generation, Discord bot for approvals, and follow-up automation.

---

## 🧠 How NLP Works Here

1. **spaCy** extracts technical skills from job descriptions (keyword matching + NER)
2. **scikit-learn** (TF-IDF + Cosine Similarity) calculates how similar Fariha's CV text is to the job description
3. **Combined score** = 65% skill overlap + 35% text similarity
4. **Groq LLM** (free) only used for writing natural-language CV summaries and emails — not for matching/scoring (that's pure NLP/ML)

---

## ⚡ Setup

### 1. Install Python dependencies
```bash
cd job-agent-python
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run setup script (downloads spaCy model + Playwright browser)
```bash
chmod +x setup.sh
./setup.sh
```

Or manually:
```bash
python -m spacy download en_core_web_sm
playwright install chromium
```

### 3. Configure environment
```bash
cp .env.example .env
nano .env
```

Fill in:
- `GROQ_API_KEY` — free from https://console.groq.com
- `EMAIL_PASS` — Gmail App Password
- `DISCORD_TOKEN` + `DISCORD_CHANNEL_ID` — from Discord Developer Portal

### 4. Add your CV PDF
```
assets/Fariha_Zafar_CV.pdf
```

### 5. Run
```bash
python -m app.main
```
Server runs on http://localhost:8000

API docs auto-generated at: http://localhost:8000/docs

---

## 🔄 Pipeline

```
Every 2 hours (or POST /api/agent/run):
│
├─ 🕷️  Playwright scrapes Rozee.pk, Indeed PK, LinkedIn
│   └─ Strict Pakistan-only filter (rejects UK/USA/India etc)
│
├─ 🧠 NLP Evaluation (spaCy + sklearn)
│   ├─ extract_skills() — finds tech skills in job description  
│   ├─ calculate_match_score() — TF-IDF cosine similarity + skill overlap
│   └─ Only jobs ≥ 65% match saved
│
├─ 🔔 Notify (Discord buttons + Email links)
│
└─ You approve → 
    ├─ customize_cv() — Groq writes tailored CV text using NLP's matched_skills
    ├─ Apply: 📧 email OR 🌐 Playwright fills website form
    └─ Auto-schedule follow-up (5 business days later)
        └─ generate_followup_script() — call script or WhatsApp message
```

---

## 📁 Structure

```
job-agent-python/
├── app/
│   ├── main.py                  ← FastAPI app + all routes + orchestrator
│   ├── nlp/
│   │   ├── engine.py             ← spaCy + sklearn matching engine
│   │   └── cv_profile.py         ← Fariha's CV data
│   ├── agents/
│   │   ├── scraper.py            ← Playwright scraping (Rozee/Indeed/LinkedIn)
│   │   ├── cv_agent.py           ← NLP evaluation + Groq CV customization
│   │   ├── apply_agent.py        ← Email + Playwright portal apply
│   │   ├── followup_agent.py     ← Follow-up scripts + scheduling
│   │   ├── discord_bot.py        ← Discord bot (fixed interaction handling)
│   │   └── notify_agent.py       ← Email notifications
│   └── db/
│       └── models.py             ← SQLAlchemy models
├── assets/
│   └── Fariha_Zafar_CV.pdf       ← YOUR CV HERE
├── data/
│   └── jobs.db                   ← auto-created SQLite DB
├── requirements.txt
├── setup.sh
└── .env.example
```

## 📞 Follow-Up Feature

System tracks applications and **5 business days** after applying:
1. Extracts company phone number (if found in job posting)
2. Generates a polite follow-up call script OR WhatsApp message (via Groq)
3. Shows up in `/api/followups` — you make the actual call/message manually
   (automated calling requires paid Twilio — script generation is free)

## 🐛 Common Issues

**spaCy model not found**
```bash
python -m spacy download en_core_web_sm
```

**Playwright browser missing**
```bash
playwright install chromium
```

**Foreign jobs still appearing**
→ Check `app/agents/scraper.py` → `is_pakistan_job()` — strict filter built in

**Discord "interaction failed"**
→ Fixed via `interaction.response.defer()` called immediately in `discord_bot.py`
