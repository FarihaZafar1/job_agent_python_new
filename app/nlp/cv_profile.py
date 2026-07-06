"""
FARIHA'S BASE CV DATA
Used for NLP matching and CV customization
"""

FARIHA_PROFILE = {
    "name": "Fariha Zafar",
    "email": "zafarfariha66@gmail.com",
    "phone": "+92-318-676-4011",
    "linkedin": "linkedin.com/in/fariha-zafar-233a2b29b",
    "location": "Lahore, Pakistan",
    "education": "BS Computer Science, UMT Lahore — GPA 3.58/4.0 (Expected June 2027)",

    "skills_flat": [
        "html5", "css3", "javascript", "react.js", "redux", "responsive design",
        "node.js", "express.js", "rest api", "wordpress",
        "mysql", "mongodb", "postgresql",
        "tensorflow", "pytorch", "keras", "scikit-learn", "hugging face",
        "sentence-bert", "nlp", "python",
        "git", "vs code", "google colab", "jupyter notebook", "streamlit"
    ],

    "experience": [
        {
            "role": "Web Developer",
            "company": "Business Ventures, Lahore",
            "period": "Aug–Sep 2024",
            "bullets": [
                "Engineered full-stack web solutions and custom WordPress plugins for multiple clients",
                "Contributed to an ERP system with dashboards serving 100+ concurrent users",
                "Translated business requirements into technical specs, reducing revision cycles by 30%"
            ]
        },
        {
            "role": "Web Developer (Internship)",
            "company": "DPS Lahore",
            "period": "Mar–Apr 2023",
            "bullets": [
                "Developed responsive frontend features using HTML5, CSS3, JavaScript for 500+ users",
                "Designed RFID-based Employee Attendance System, reducing logging time by 40%",
                "Optimized MySQL databases with indexed queries for faster data retrieval"
            ]
        },
        {
            "role": "Intern (6 Weeks)",
            "company": "ISPR Pakistan",
            "period": "2023",
            "bullets": [
                "Completed professional development covering strategic communication and team coordination"
            ]
        }
    ],

    "projects": [
        {
            "name": "AI-Powered Paper Evaluation System",
            "tech": "Python, PyTorch, TrOCR, Sentence-BERT, React, Node.js, PostgreSQL",
            "bullets": [
                "Built OCR pipeline using TrOCR for handwritten text extraction",
                "Implemented semantic similarity using Sentence-BERT for automated grading (70% effort reduction)",
                "Architected RESTful backend with Node.js/Express.js and PostgreSQL"
            ]
        },
        {
            "name": "MedX Plastic Surgery — Full-Stack Website",
            "tech": "React, Node.js, Express.js, MongoDB, Redux",
            "bullets": [
                "Developed decoupled MERN stack app with React.js frontend and Node.js backend",
                "Designed secure REST APIs handling consultation forms and booking workflows"
            ]
        },
        {
            "name": "Fake News Classifier",
            "tech": "Python, Scikit-learn, TensorFlow, NLP, Streamlit",
            "bullets": [
                "Benchmarked 4+ ML/DL models achieving best F1-score with fine-tuned Neural Network",
                "Deployed real-time Streamlit app for instant news classification"
            ]
        }
    ],

    "leadership": [
        "Women Staff Lead, Hack The Box (HTB) Lahore — organized 10+ technical meetups",
        "Module Organizer, TechVerse — UMT's premier tech mega-event"
    ]
}


def get_full_cv_text() -> str:
    """Generate full CV as plain text for NLP similarity matching."""
    parts = [
        f"{FARIHA_PROFILE['name']} {FARIHA_PROFILE['education']}",
        "Skills: " + ", ".join(FARIHA_PROFILE["skills_flat"]),
    ]
    for exp in FARIHA_PROFILE["experience"]:
        parts.append(f"{exp['role']} at {exp['company']}: " + " ".join(exp["bullets"]))
    for proj in FARIHA_PROFILE["projects"]:
        parts.append(f"{proj['name']} ({proj['tech']}): " + " ".join(proj["bullets"]))
    for lead in FARIHA_PROFILE["leadership"]:
        parts.append(lead)

    return " ".join(parts)
