"""
SQLite database layer for ExamForge AI.
Manages two relational tables:
  - papers: stores generated practice question papers, exam metadata, source syllabus/PDF names, and instructions
  - questions: stores every individual question (MCQ, Short Answer, Long Answer) linked to papers via foreign key
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
DB_PATH = os.path.join(INSTANCE_DIR, "examforge.db")


@contextmanager
def get_connection(db_path: str = DB_PATH):
    """Yield a SQLite connection with Row access and foreign key enforcement enabled."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str = DB_PATH, seed_sample: bool = True) -> None:
    """Create database tables and indexes if they do not exist, and optionally seed starter papers."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                course_code TEXT NOT NULL DEFAULT 'CS-101',
                exam_type TEXT NOT NULL DEFAULT 'Mid-Term',
                difficulty TEXT NOT NULL DEFAULT 'Balanced',
                total_marks INTEGER NOT NULL DEFAULT 50,
                duration TEXT NOT NULL DEFAULT '90 Minutes',
                source_filenames TEXT NOT NULL DEFAULT '',
                source_syllabus TEXT NOT NULL DEFAULT '',
                instructions_json TEXT NOT NULL DEFAULT '[]',
                is_starred INTEGER NOT NULL DEFAULT 0,
                engine TEXT NOT NULL DEFAULT 'gemini',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paper_id INTEGER NOT NULL,
                section TEXT NOT NULL DEFAULT 'A',
                q_number INTEGER NOT NULL DEFAULT 1,
                q_type TEXT NOT NULL DEFAULT 'MCQ',
                topic TEXT NOT NULL DEFAULT 'General',
                bloom_level TEXT NOT NULL DEFAULT 'Understand',
                marks INTEGER NOT NULL DEFAULT 2,
                prompt TEXT NOT NULL,
                options_json TEXT NOT NULL DEFAULT '[]',
                answer_key TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_papers_created ON papers(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_papers_type ON papers(exam_type);
            CREATE INDEX IF NOT EXISTS idx_questions_paper ON questions(paper_id);
            CREATE INDEX IF NOT EXISTS idx_questions_type ON questions(q_type);
            """
        )

        if seed_sample:
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM papers").fetchone()["cnt"]
            if existing == 0:
                _seed_initial_papers(conn)


def _seed_initial_papers(conn: sqlite3.Connection) -> None:
    """Seed two realistic university practice question papers so Vault and Question Bank are populated."""
    starters = [
        {
            "title": "Database Management Systems — Mid-Term Practice",
            "course_code": "CS-304",
            "exam_type": "Mid-Term",
            "difficulty": "Balanced",
            "total_marks": 50,
            "duration": "90 Minutes",
            "source_filenames": "dbms_unit1_notes.pdf",
            "source_syllabus": "Unit 1: ER Modeling, Relational Algebra, Keys & Constraints. Unit 2: Functional Dependencies, Normalization (1NF, 2NF, 3NF, BCNF), Indexing & Transactions (ACID).",
            "instructions": [
                "Answer all questions from Section A, Section B, and Section C.",
                "Draw neat ER diagrams or relational schemas wherever applicable.",
                "Marks are indicated against each question in the right margin.",
            ],
            "is_starred": 1,
            "questions": [
                {
                    "section": "A",
                    "q_number": 1,
                    "q_type": "MCQ",
                    "topic": "Normalization",
                    "bloom_level": "Understand",
                    "marks": 2,
                    "prompt": "Which normal form eliminates transitive dependencies on a candidate key?",
                    "options": ["A) First Normal Form (1NF)", "B) Second Normal Form (2NF)", "C) Third Normal Form (3NF)", "D) Unnormalized Form"],
                    "answer_key": "C) Third Normal Form (3NF) — 3NF requires 2NF plus no non-prime attribute transitively dependent on a candidate key.",
                },
                {
                    "section": "A",
                    "q_number": 2,
                    "q_type": "MCQ",
                    "topic": "Transactions",
                    "bloom_level": "Remember",
                    "marks": 2,
                    "prompt": "In ACID properties, which property guarantees that committed changes survive a system crash?",
                    "options": ["A) Atomicity", "B) Consistency", "C) Isolation", "D) Durability"],
                    "answer_key": "D) Durability — once a transaction commits, its updates are persisted in non-volatile storage.",
                },
                {
                    "section": "B",
                    "q_number": 3,
                    "q_type": "Short Answer",
                    "topic": "Keys & Integrity",
                    "bloom_level": "Analyze",
                    "marks": 6,
                    "prompt": "Differentiate between a Super Key, Candidate Key, and Primary Key using a Student(roll_no, email, name, dept) relation.",
                    "options": [],
                    "answer_key": "Super Key: any attribute set uniquely identifying a tuple (e.g., {roll_no, name}). Candidate Key: minimal super key ({roll_no}, {email}). Primary Key: the single candidate key chosen by the designer ({roll_no}).",
                },
                {
                    "section": "B",
                    "q_number": 4,
                    "q_type": "Short Answer",
                    "topic": "SQL Joins",
                    "bloom_level": "Apply",
                    "marks": 10,
                    "prompt": "Explain the difference between INNER JOIN and LEFT OUTER JOIN with a concise SQL example involving Orders and Customers tables.",
                    "options": [],
                    "answer_key": "INNER JOIN returns only rows with matching keys in both tables. LEFT OUTER JOIN returns all rows from the left table (Customers) with NULLs for unmatched right-table columns (Orders).",
                },
                {
                    "section": "C",
                    "q_number": 5,
                    "q_type": "Long Answer",
                    "topic": "Normalization",
                    "bloom_level": "Evaluate",
                    "marks": 30,
                    "prompt": "Given R(StudentID, CourseID, Instructor, Dept, Grade) with functional dependencies {StudentID, CourseID} -> Grade, CourseID -> Instructor, and Instructor -> Dept: (a) Identify the candidate key, (b) Explain the update anomalies present, and (c) Decompose R step-by-step into BCNF.",
                    "options": [],
                    "answer_key": "(a) Candidate key: {StudentID, CourseID}. (b) Partial dependency (CourseID -> Instructor) and transitive dependency (Instructor -> Dept) cause insertion, update, and deletion anomalies. (c) BCNF tables: Enrollment(StudentID, CourseID, Grade), CourseInstructor(CourseID, Instructor), InstructorDept(Instructor, Dept).",
                },
            ],
        }
    ]

    for p in starters:
        cur = conn.execute(
            """
            INSERT INTO papers (
                title, course_code, exam_type, difficulty, total_marks, duration,
                source_filenames, source_syllabus, instructions_json, is_starred, engine
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'sample')
            """,
            (
                p["title"],
                p["course_code"],
                p["exam_type"],
                p["difficulty"],
                p["total_marks"],
                p["duration"],
                p["source_filenames"],
                p["source_syllabus"],
                json.dumps(p["instructions"]),
                p["is_starred"],
            ),
        )
        pid = cur.lastrowid
        for q in p["questions"]:
            conn.execute(
                """
                INSERT INTO questions (
                    paper_id, section, q_number, q_type, topic, bloom_level,
                    marks, prompt, options_json, answer_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    q["section"],
                    q["q_number"],
                    q["q_type"],
                    q["topic"],
                    q["bloom_level"],
                    q["marks"],
                    q["prompt"],
                    json.dumps(q.get("options", [])),
                    q.get("answer_key", ""),
                ),
            )


def _row_to_question(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert a questions row into a clean dictionary."""
    try:
        options = json.loads(row["options_json"] or "[]")
    except json.JSONDecodeError:
        options = []
    data = {
        "id": row["id"],
        "paper_id": row["paper_id"],
        "section": row["section"],
        "q_number": row["q_number"],
        "q_type": row["q_type"],
        "topic": row["topic"],
        "bloom_level": row["bloom_level"],
        "marks": row["marks"],
        "prompt": row["prompt"],
        "options": options,
        "answer_key": row["answer_key"],
        "created_at": row["created_at"],
    }
    if "paper_title" in row.keys():
        data["paper_title"] = row["paper_title"]
        data["exam_type"] = row["exam_type"]
    return data


def _row_to_paper(row: sqlite3.Row, questions: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Convert a papers row into an API-ready dictionary."""
    try:
        instructions = json.loads(row["instructions_json"] or "[]")
    except json.JSONDecodeError:
        instructions = []
    data = {
        "id": row["id"],
        "title": row["title"],
        "course_code": row["course_code"],
        "exam_type": row["exam_type"],
        "difficulty": row["difficulty"],
        "total_marks": row["total_marks"],
        "duration": row["duration"],
        "source_filenames": row["source_filenames"],
        "source_syllabus": row["source_syllabus"],
        "instructions": instructions,
        "is_starred": bool(row["is_starred"]),
        "engine": row["engine"],
        "created_at": row["created_at"],
    }
    if "question_count" in row.keys():
        data["question_count"] = row["question_count"]
    if questions is not None:
        data["questions"] = questions
        data["question_count"] = len(questions)
    return data


def save_paper(payload: Dict[str, Any], db_path: str = DB_PATH) -> Dict[str, Any]:
    """Persist a generated practice question paper and all of its questions in one transaction."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO papers (
                title, course_code, exam_type, difficulty, total_marks, duration,
                source_filenames, source_syllabus, instructions_json, is_starred, engine
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                payload["title"],
                payload.get("course_code", "EXAM-01"),
                payload.get("exam_type", "Mid-Term"),
                payload.get("difficulty", "Balanced"),
                int(payload.get("total_marks", 50)),
                payload.get("duration", "90 Minutes"),
                payload.get("source_filenames", ""),
                payload.get("source_syllabus", ""),
                json.dumps(payload.get("instructions", [])),
                payload.get("engine", "gemini"),
            ),
        )
        paper_id = cur.lastrowid

        saved_questions = []
        for idx, q in enumerate(payload.get("questions", []), start=1):
            q_cur = conn.execute(
                """
                INSERT INTO questions (
                    paper_id, section, q_number, q_type, topic, bloom_level,
                    marks, prompt, options_json, answer_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    paper_id,
                    str(q.get("section", "A")).strip().upper()[:2] or "A",
                    int(q.get("q_number", idx)),
                    str(q.get("q_type", "Short Answer")).strip(),
                    str(q.get("topic", "Core Topic")).strip(),
                    str(q.get("bloom_level", "Understand")).strip(),
                    int(q.get("marks", 2)),
                    str(q.get("prompt", "")).strip(),
                    json.dumps(q.get("options", [])),
                    str(q.get("answer_key", "")).strip(),
                ),
            )
            q_row = conn.execute("SELECT * FROM questions WHERE id = ?", (q_cur.lastrowid,)).fetchone()
            saved_questions.append(_row_to_question(q_row))

        p_row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        return _row_to_paper(p_row, saved_questions)


def list_papers(
    search: str = "",
    exam_type: str = "All",
    starred_only: bool = False,
    db_path: str = DB_PATH,
) -> List[Dict[str, Any]]:
    """Return saved papers ordered newest first, with question counts."""
    clauses = []
    params: List[Any] = []

    if search.strip():
        pat = f"%{search.strip()}%"
        clauses.append("(p.title LIKE ? OR p.course_code LIKE ? OR p.source_syllabus LIKE ? OR p.source_filenames LIKE ?)")
        params.extend([pat, pat, pat, pat])

    if exam_type and exam_type != "All":
        clauses.append("p.exam_type = ?")
        params.append(exam_type)

    if starred_only:
        clauses.append("p.is_starred = 1")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT p.*,
               (SELECT COUNT(*) FROM questions q WHERE q.paper_id = p.id) AS question_count
        FROM papers p
        {where_sql}
        ORDER BY p.created_at DESC, p.id DESC
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [_row_to_paper(r) for r in rows]


def get_paper(paper_id: int, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    """Fetch a single paper along with all its ordered questions."""
    with get_connection(db_path) as conn:
        p_row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not p_row:
            return None
        q_rows = conn.execute(
            "SELECT * FROM questions WHERE paper_id = ? ORDER BY section ASC, q_number ASC, id ASC",
            (paper_id,),
        ).fetchall()
        return _row_to_paper(p_row, [_row_to_question(q) for q in q_rows])


def toggle_star(paper_id: int, db_path: str = DB_PATH) -> Optional[bool]:
    """Toggle bookmarked state for a paper."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT is_starred FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not row:
            return None
        new_val = 0 if row["is_starred"] else 1
        conn.execute("UPDATE papers SET is_starred = ? WHERE id = ?", (new_val, paper_id))
        return bool(new_val)


def delete_paper(paper_id: int, db_path: str = DB_PATH) -> bool:
    """Delete a paper and cascade-delete its linked questions."""
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
        return cur.rowcount > 0


def list_questions(search: str = "", q_type: str = "All", db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    """Return questions across all papers for the searchable Question Bank."""
    clauses = []
    params: List[Any] = []

    if search.strip():
        pat = f"%{search.strip()}%"
        clauses.append("(q.prompt LIKE ? OR q.topic LIKE ? OR q.answer_key LIKE ? OR p.title LIKE ?)")
        params.extend([pat, pat, pat, pat])

    if q_type and q_type != "All":
        clauses.append("q.q_type = ?")
        params.append(q_type)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT q.*,
               p.title AS paper_title,
               p.exam_type AS exam_type
        FROM questions q
        INNER JOIN papers p ON p.id = q.paper_id
        {where_sql}
        ORDER BY q.id DESC
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [_row_to_question(r) for r in rows]


def get_stats(db_path: str = DB_PATH) -> Dict[str, Any]:
    """Return summary metrics for navigation counters and vault header."""
    with get_connection(db_path) as conn:
        p_row = conn.execute(
            """
            SELECT COUNT(*) AS total_papers,
                   SUM(CASE WHEN is_starred = 1 THEN 1 ELSE 0 END) AS starred_papers
            FROM papers
            """
        ).fetchone()
        q_row = conn.execute("SELECT COUNT(*) AS total_questions FROM questions").fetchone()
        return {
            "total_papers": p_row["total_papers"] or 0,
            "starred_papers": p_row["starred_papers"] or 0,
            "total_questions": q_row["total_questions"] or 0,
        }
