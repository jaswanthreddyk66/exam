# ExamForge AI — Syllabus & Lecture PDF to Practice Question Paper Studio

A full-stack academic web application styled in an **Oxford Ivory & Forest Emerald** theme that turns plain syllabi and uploaded lecture PDFs into formatted, print-ready university practice question papers with toggleable answer keys and a relational SQLite Question Bank.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript (ES6) | Academic exam paper workbench, multi-PDF drag & drop, print-to-PDF layout, Markdown export |
| **Backend** | Python 3 + Flask + `pypdf` | REST API accepting plain text + multiple PDF/TXT uploads (`multipart/form-data`) |
| **Database** | SQLite (`sqlite3`) | Relational `papers` & `questions` tables with `ON DELETE CASCADE` foreign key |
| **AI Engine** | Google Gemini API (`gemini-3.5-flash-lite`) | Syllabus-grounded question generation + built-in offline topic parser fallback |

---

## Quick Start

### 1. Install dependencies
```bash
cd examforge
pip install -r requirements.txt
```

### 2. Run the application
```bash
python app.py
```
Open **http://127.0.0.1:5003** in your browser.
*(Runs on port `5003` so it won't conflict with your other projects on ports `5000`, `5001`, and `5002`.)*

### 3. Connect Gemini AI (Optional)
Click **API Settings** in the top-right corner and paste your free Google AI Studio Gemini API key (or copy `.env.example` to `.env` and set `GEMINI_API_KEY=`).

---

## Database Inspection (Windows PowerShell)

```powershell
python -c "import sqlite3; c=sqlite3.connect('instance/examforge.db'); print('\n'.join(str(r) for r in c.execute('SELECT id, course_code, title, exam_type, total_marks FROM papers').fetchall()))"
```
