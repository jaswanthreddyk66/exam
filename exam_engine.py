"""
AI Question Paper Generator & PDF Text Extractor for ExamForge AI.
Extracts text from uploaded lecture PDFs / TXT files using pypdf, and generates
structured university-grade practice question papers via Google Gemini API
(gemini-3.5-flash-lite) with a deterministic offline topic-based fallback.
"""

import io
import json
import re
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def extract_text_from_upload(filename: str, file_bytes: bytes) -> str:
    """Extract clean readable text from an uploaded PDF or TXT file."""
    lower = filename.lower()
    if lower.endswith(".txt") or lower.endswith(".md"):
        return file_bytes.decode("utf-8", errors="replace").strip()

    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text = []
        for idx, page in enumerate(reader.pages):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages_text.append(txt)
            if idx >= 45:  # Safeguard for very large textbooks
                break
        return "\n\n".join(pages_text).strip()

    raise ValueError(f"Unsupported file format: {filename}. Please upload PDF or TXT files.")


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Parse a JSON object from an LLM response, stripping markdown fences if present."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _blueprint_for_marks(total_marks: int) -> Tuple[int, int, int, int, int, int]:
    """Return (n_mcq, mcq_mark, n_short, short_mark, n_long, long_mark) summing cleanly to total_marks."""
    if total_marks <= 25:
        return (5, 1, 2, 5, 1, 10)   # 5 + 10 + 10 = 25
    if total_marks <= 50:
        return (5, 2, 4, 5, 2, 10)   # 10 + 20 + 20 = 50
    return (10, 2, 5, 6, 5, 10)      # 20 + 30 + 50 = 100


def generate_with_gemini(
    source_text: str,
    title: str,
    course_code: str,
    exam_type: str,
    difficulty: str,
    total_marks: int,
    duration: str,
    api_key: str,
) -> Dict[str, Any]:
    """Generate a complete structured practice question paper using Gemini."""
    from google import genai
    from google.genai import types

    n_mcq, m_mcq, n_short, m_short, n_long, m_long = _blueprint_for_marks(total_marks)
    trimmed_source = source_text[:28000]

    prompt = f"""You are ExamForge, an experienced university professor designing a rigorous, fair practice question paper strictly based on the provided syllabus and/or lecture notes.

Exam Specifications:
- Paper Title: {title or "(Create an appropriate academic exam title based on the material)"}
- Course Code: {course_code}
- Exam Type: {exam_type}
- Difficulty Level: {difficulty}
- Total Marks: {total_marks}
- Duration: {duration}

Exact Section Blueprint (marks MUST sum to {total_marks}):
- Section A (MCQ): {n_mcq} questions × {m_mcq} marks each = {n_mcq * m_mcq} marks. Each MCQ must have exactly 4 options labeled "A) ...", "B) ...", "C) ...", "D) ...".
- Section B (Short Answer): {n_short} questions × {m_short} marks each = {n_short * m_short} marks.
- Section C (Long Answer): {n_long} questions × {m_long} marks each = {n_long * m_long} marks. Include multi-part or applied/analytical prompts.

Rules:
- Ground EVERY question strictly in the concepts, definitions, formulas, and topics found in the source material below.
- Do not repeat questions. Spread coverage evenly across the material.
- Include a concise, accurate `answer_key` (marking scheme / key points) for every question.

Source Syllabus / Lecture Material:
\"\"\"{trimmed_source}\"\"\"

Return strictly valid JSON matching this exact schema:
{{
  "title": "Academic Exam Paper Title",
  "instructions": [
    "Clear exam instruction 1",
    "Clear exam instruction 2",
    "Clear exam instruction 3"
  ],
  "questions": [
    {{
      "section": "A",
      "q_number": 1,
      "q_type": "MCQ",
      "topic": "Short topic name",
      "bloom_level": "Remember | Understand | Apply | Analyze | Evaluate",
      "marks": {m_mcq},
      "prompt": "Question text...",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "answer_key": "Correct option and 1-sentence justification."
    }}
  ]
}}
"""

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=DEFAULT_GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.35,
        ),
    )

    parsed = _extract_json_object(response.text)
    raw_questions = parsed.get("questions") if isinstance(parsed.get("questions"), list) else []
    clean_questions = []
    for idx, q in enumerate(raw_questions, start=1):
        if not isinstance(q, dict) or not q.get("prompt"):
            continue
        q_type = str(q.get("q_type", "Short Answer")).strip()
        options = q.get("options") if isinstance(q.get("options"), list) else []
        clean_questions.append(
            {
                "section": str(q.get("section", "A")).strip().upper()[:2] or "A",
                "q_number": int(q.get("q_number", idx)),
                "q_type": q_type,
                "topic": str(q.get("topic", "Core Concept")).strip(),
                "bloom_level": str(q.get("bloom_level", "Understand")).strip(),
                "marks": int(q.get("marks", 2)),
                "prompt": str(q.get("prompt", "")).strip(),
                "options": [str(o).strip() for o in options if str(o).strip()],
                "answer_key": str(q.get("answer_key", "")).strip(),
            }
        )

    instructions = parsed.get("instructions")
    if not isinstance(instructions, list) or not instructions:
        instructions = [
            "Answer all questions across Sections A, B, and C.",
            "Marks are indicated against each question.",
            "Support your answers with clear diagrams or examples where relevant.",
        ]

    computed_marks = sum(q["marks"] for q in clean_questions) or total_marks

    return {
        "title": str(parsed.get("title", "")).strip() or title or f"{exam_type} Practice Paper",
        "total_marks": computed_marks,
        "instructions": [str(i).strip() for i in instructions if str(i).strip()],
        "questions": clean_questions,
        "engine": "gemini",
    }


def _extract_topics_offline(source_text: str) -> List[str]:
    """Pull clean topic phrases from pasted syllabus bullets or lecture headings for offline fallback."""
    candidates: List[str] = []
    for raw_line in source_text.splitlines():
        line = re.sub(r"^[\-\*\•\d\.\)\s]+", "", raw_line).strip()
        if not line:
            continue
        # Split comma/colon separated syllabus items
        line = re.sub(r"^(unit|module|chapter|week|topic)\s*\d*[:\-]?\s*", "", line, flags=re.IGNORECASE)
        for part in re.split(r"[,;•|]+", line):
            phrase = part.strip().rstrip(".")
            if 3 <= len(phrase) <= 65 and phrase.lower() not in [c.lower() for c in candidates]:
                candidates.append(phrase)
            if len(candidates) >= 16:
                break
        if len(candidates) >= 16:
            break

    if not candidates:
        candidates = ["Core Principles", "System Architecture", "Key Algorithms", "Practical Applications", "Performance Analysis"]
    return candidates


def generate_offline(
    source_text: str,
    title: str,
    course_code: str,
    exam_type: str,
    difficulty: str,
    total_marks: int,
    duration: str,
) -> Dict[str, Any]:
    """Deterministic offline practice paper builder using extracted syllabus topics."""
    topics = _extract_topics_offline(source_text)
    n_mcq, m_mcq, n_short, m_short, n_long, m_long = _blueprint_for_marks(total_marks)

    questions: List[Dict[str, Any]] = []
    q_num = 1

    # Section A: MCQs
    for i in range(n_mcq):
        t = topics[i % len(topics)]
        questions.append(
            {
                "section": "A",
                "q_number": q_num,
                "q_type": "MCQ",
                "topic": t,
                "bloom_level": "Understand",
                "marks": m_mcq,
                "prompt": f"Which of the following statements most accurately characterizes the primary purpose of {t}?",
                "options": [
                    f"A) It provides a structured foundation for solving core problems in {t}.",
                    "B) It is only used after system deployment and never during design.",
                    "C) It eliminates the need for verification or edge-case testing.",
                    "D) None of the above.",
                ],
                "answer_key": f"A) Correct — review your lecture notes on '{t}' for exact definitions and constraints.",
            }
        )
        q_num += 1

    # Section B: Short Answer
    short_verbs = [
        ("Define and explain", "Understand"),
        ("Compare and contrast key trade-offs in", "Analyze"),
        ("Illustrate with a concise example how", "Apply"),
        ("Identify two common pitfalls when working with", "Evaluate"),
    ]
    for i in range(n_short):
        t = topics[(i + n_mcq) % len(topics)]
        verb, bloom = short_verbs[i % len(short_verbs)]
        questions.append(
            {
                "section": "B",
                "q_number": q_num,
                "q_type": "Short Answer",
                "topic": t,
                "bloom_level": bloom,
                "marks": m_short,
                "prompt": f"{verb} {t}. Highlight the essential properties covered in the syllabus.",
                "options": [],
                "answer_key": f"Key points expected: clear definition of {t}, core mechanism/rules, and one concrete example from the lecture material.",
            }
        )
        q_num += 1

    # Section C: Long Answer
    for i in range(n_long):
        t1 = topics[(i * 2) % len(topics)]
        t2 = topics[(i * 2 + 1) % len(topics)]
        questions.append(
            {
                "section": "C",
                "q_number": q_num,
                "q_type": "Long Answer",
                "topic": f"{t1} & {t2}",
                "bloom_level": "Evaluate",
                "marks": m_long,
                "prompt": (
                    f"(a) Provide a detailed explanation of {t1} with a neat diagram or step-by-step walkthrough. "
                    f"(b) Analyze how {t1} interacts with or differs from {t2} in a real-world scenario."
                ),
                "options": [],
                "answer_key": (
                    f"Marking scheme: 50% for structured breakdown and diagram of {t1}; "
                    f"50% for comparative analysis linking {t1} and {t2} with practical justification."
                ),
            }
        )
        q_num += 1

    clean_title = title.strip() or f"{course_code} — {exam_type} Practice Paper"
    return {
        "title": clean_title,
        "total_marks": sum(q["marks"] for q in questions),
        "instructions": [
            f"All three sections (A, B, and C) are compulsory. Time allowed: {duration}.",
            "Write concise, structured answers with labeled diagrams wherever appropriate.",
            "Generated in Local Fallback Mode — add a free Gemini API key in API Settings for deep syllabus-specific questions.",
        ],
        "questions": questions,
        "engine": "offline_fallback",
    }


def run_exam_generation(
    source_text: str,
    title: str = "",
    course_code: str = "CS-101",
    exam_type: str = "Mid-Term",
    difficulty: str = "Balanced",
    total_marks: int = 50,
    duration: str = "90 Minutes",
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Route paper generation through Gemini when an API key is provided, otherwise use offline fallback."""
    cleaned_key = (api_key or "").strip()
    if cleaned_key:
        try:
            return generate_with_gemini(
                source_text=source_text,
                title=title,
                course_code=course_code,
                exam_type=exam_type,
                difficulty=difficulty,
                total_marks=total_marks,
                duration=duration,
                api_key=cleaned_key,
            )
        except Exception as exc:
            raise RuntimeError(f"Gemini API request failed: {exc}") from exc

    return generate_offline(
        source_text=source_text,
        title=title,
        course_code=course_code,
        exam_type=exam_type,
        difficulty=difficulty,
        total_marks=total_marks,
        duration=duration,
    )
