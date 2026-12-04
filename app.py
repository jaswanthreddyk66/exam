"""
ExamForge AI — Syllabus & Lecture PDF to Practice Question Paper Generator
Flask REST API and web server entry point (runs on port 5003).
"""

import os
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from database import (
    delete_paper,
    get_paper,
    get_stats,
    init_db,
    list_papers,
    list_questions,
    save_paper,
    toggle_star,
)
from exam_engine import extract_text_from_upload, run_exam_generation

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max for lecture PDFs

# Initialize SQLite database on startup
init_db()

SAMPLE_SYLLABI = [
    {
        "id": "os-syllabus",
        "label": "Operating Systems (Processes, Scheduling & Deadlocks)",
        "title": "Operating Systems — Mid-Term Practice",
        "course_code": "CS-302",
        "exam_type": "Mid-Term",
        "difficulty": "Balanced",
        "total_marks": 50,
        "duration": "90 Minutes",
        "syllabus": (
            "Unit 1: OS Architecture, System Calls, Process States & PCB, Context Switching, Threads vs Processes.\n"
            "Unit 2: CPU Scheduling Algorithms (FCFS, SJF, Round Robin, Priority Scheduling), Gantt Charts, Turnaround & Waiting Time.\n"
            "Unit 3: Process Synchronization, Critical Section Problem, Mutex Locks, Semaphores, Producer-Consumer Problem.\n"
            "Unit 4: Deadlocks — Necessary Conditions, Resource Allocation Graph, Banker's Algorithm, Deadlock Prevention & Recovery."
        ),
    },
    {
        "id": "cn-syllabus",
        "label": "Computer Networks (OSI, TCP/IP & Routing)",
        "title": "Computer Networks — Unit Test",
        "course_code": "CS-308",
        "exam_type": "Unit Test",
        "difficulty": "Challenging",
        "total_marks": 25,
        "duration": "45 Minutes",
        "syllabus": (
            "Module 1: OSI 7-Layer Model vs TCP/IP Suite, Encapsulation, Packet Switching vs Circuit Switching.\n"
            "Module 2: Data Link Layer — Framing, CRC Error Detection, CSMA/CD, Ethernet Switches & ARP.\n"
            "Module 3: Network Layer — IPv4 Subnetting (CIDR), Distance Vector vs Link State Routing (Dijkstra/OSPF).\n"
            "Module 4: Transport Layer — TCP 3-Way Handshake, Flow Control, Congestion Control (AIMD), UDP vs TCP."
        ),
    },
    {
        "id": "ml-syllabus",
        "label": "Machine Learning Fundamentals (Regression, Trees & Evaluation)",
        "title": "Introduction to Machine Learning — Final Practice",
        "course_code": "AI-401",
        "exam_type": "Final Exam",
        "difficulty": "Balanced",
        "total_marks": 100,
        "duration": "3 Hours",
        "syllabus": (
            "Unit 1: Supervised vs Unsupervised Learning, Linear Regression, Gradient Descent, Cost Functions, Overfitting & Regularization (L1/L2).\n"
            "Unit 2: Classification — Logistic Regression, Decision Trees (Entropy & Information Gain), Random Forests, k-NN, Support Vector Machines.\n"
            "Unit 3: Model Evaluation — Confusion Matrix, Precision, Recall, F1-Score, ROC-AUC, Cross-Validation, Bias-Variance Tradeoff.\n"
            "Unit 4: Unsupervised Learning — K-Means Clustering, Hierarchical Clustering, Principal Component Analysis (PCA)."
        ),
    },
]


def _resolve_api_key() -> str:
    """Prefer API key from request header, falling back to server .env variable."""
    header_key = (request.headers.get("X-Gemini-Key") or "").strip()
    if header_key:
        return header_key
    return (os.getenv("GEMINI_API_KEY") or "").strip()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/samples", methods=["GET"])
def api_samples():
    return jsonify({"samples": SAMPLE_SYLLABI})


@app.route("/api/stats", methods=["GET"])
def api_stats():
    stats = get_stats()
    stats["server_api_configured"] = bool((os.getenv("GEMINI_API_KEY") or "").strip())
    return jsonify(stats)


@app.route("/api/generate", methods=["POST"])
def api_generate():
    """
    Accept plain syllabus text AND/OR one or more uploaded lecture PDF / TXT files.
    Supports both multipart/form-data (when uploading PDFs) and application/json.
    """
    uploaded_names = []
    extracted_chunks = []

    if request.content_type and "multipart/form-data" in request.content_type:
        syllabus_text = (request.form.get("syllabus") or "").strip()
        title = (request.form.get("title") or "").strip()
        course_code = (request.form.get("course_code") or "CS-101").strip()
        exam_type = (request.form.get("exam_type") or "Mid-Term").strip()
        difficulty = (request.form.get("difficulty") or "Balanced").strip()
        duration = (request.form.get("duration") or "90 Minutes").strip()
        raw_marks = request.form.get("total_marks", "50")

        files = request.files.getlist("files")
        for f in files:
            if not f or not f.filename:
                continue
            raw_bytes = f.read()
            if not raw_bytes:
                continue
            try:
                text = extract_text_from_upload(f.filename, raw_bytes)
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            except Exception as exc:
                return jsonify({"error": f"Could not read '{f.filename}': {exc}"}), 400

            if text:
                uploaded_names.append(f.filename)
                extracted_chunks.append(f"--- SOURCE FILE: {f.filename} ---\n{text}")
    else:
        data = request.get_json(silent=True) or {}
        syllabus_text = (data.get("syllabus") or "").strip()
        title = (data.get("title") or "").strip()
        course_code = (data.get("course_code") or "CS-101").strip()
        exam_type = (data.get("exam_type") or "Mid-Term").strip()
        difficulty = (data.get("difficulty") or "Balanced").strip()
        duration = (data.get("duration") or "90 Minutes").strip()
        raw_marks = data.get("total_marks", 50)

    try:
        total_marks = int(raw_marks)
        if total_marks not in (25, 50, 100):
            total_marks = 50
    except (TypeError, ValueError):
        total_marks = 50

    combined_source = "\n\n".join(
        part for part in [syllabus_text, "\n\n".join(extracted_chunks)] if part.strip()
    ).strip()

    if not combined_source:
        return jsonify({"error": "Please paste a syllabus or upload at least one lecture PDF / TXT file."}), 400

    api_key = _resolve_api_key()

    try:
        generated = run_exam_generation(
            source_text=combined_source,
            title=title,
            course_code=course_code,
            exam_type=exam_type,
            difficulty=difficulty,
            total_marks=total_marks,
            duration=duration,
            api_key=api_key,
        )
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    saved = save_paper(
        {
            "title": generated["title"],
            "course_code": course_code,
            "exam_type": exam_type,
            "difficulty": difficulty,
            "total_marks": generated["total_marks"],
            "duration": duration,
            "source_filenames": ", ".join(uploaded_names),
            "source_syllabus": syllabus_text or combined_source[:1200],
            "instructions": generated["instructions"],
            "questions": generated["questions"],
            "engine": generated["engine"],
        }
    )

    return jsonify({"paper": saved}), 201


@app.route("/api/papers", methods=["GET"])
def api_list_papers():
    search = request.args.get("q", "")
    exam_type = request.args.get("exam_type", "All")
    starred_only = request.args.get("starred", "0") == "1"
    papers = list_papers(search=search, exam_type=exam_type, starred_only=starred_only)
    return jsonify({"papers": papers})


@app.route("/api/papers/<int:paper_id>", methods=["GET"])
def api_get_paper(paper_id: int):
    paper = get_paper(paper_id)
    if not paper:
        return jsonify({"error": "Question paper not found."}), 404
    return jsonify({"paper": paper})


@app.route("/api/papers/<int:paper_id>/star", methods=["PATCH"])
def api_toggle_star(paper_id: int):
    state = toggle_star(paper_id)
    if state is None:
        return jsonify({"error": "Question paper not found."}), 404
    return jsonify({"id": paper_id, "is_starred": state})


@app.route("/api/papers/<int:paper_id>", methods=["DELETE"])
def api_delete_paper(paper_id: int):
    deleted = delete_paper(paper_id)
    if not deleted:
        return jsonify({"error": "Question paper not found."}), 404
    return jsonify({"deleted": True, "id": paper_id})


@app.route("/api/questions", methods=["GET"])
def api_list_questions():
    search = request.args.get("q", "")
    q_type = request.args.get("q_type", "All")
    questions = list_questions(search=search, q_type=q_type)
    return jsonify({"questions": questions})


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5003"))
    debug = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="127.0.0.1", port=port, debug=debug)
