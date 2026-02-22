import os
import re
import json
import sys
from datetime import datetime

#  DOCUMENT --> QUESTION GENERATOR
#  Accepts PDF or TXT, extracts text, generates questions,
#  saves output as questions.txt and questions.json


# Try to import pypdf for PDF support
try:
    from pypdf import PdfReader
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False


# HELPERS 

def print_line(char="=", length=56):
    print(char * length)

def print_header(title):
    print()
    print_line()
    print(f"  {title}")
    print_line()

def info(msg):
    print(f"  [OK]   {msg}")

def warn(msg):
    print(f"  [WARN] {msg}")

def error(msg):
    print(f"  [ERR]  {msg}")


# TEXT EXTRACTION 

def extract_from_txt(filepath):
    """Read plain text file."""
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def extract_from_pdf(filepath):
    """Extract text from all pages of a PDF."""
    if not PDF_SUPPORT:
        error("PDF support not available. Install pypdf: pip install pypdf")
        sys.exit(1)
    reader = PdfReader(filepath)
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n".join(pages)

def extract_text(filepath):
    """Route to the correct extractor based on file extension."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".pdf":
        info(f"Reading PDF: {filepath}")
        return extract_from_pdf(filepath)
    elif ext == ".txt":
        info(f"Reading TXT: {filepath}")
        return extract_from_txt(filepath)
    else:
        error(f"Unsupported file type: {ext}  (use .pdf or .txt)")
        sys.exit(1)


#  TEXT CLEANING 

def clean_text(raw):
    """Remove noise and return a cleaned block of text."""
    # Collapse whitespace and newlines
    text = re.sub(r"\s+", " ", raw)
    # Remove lines that are just numbers (page numbers etc.)
    text = re.sub(r"\b\d{1,4}\b\s*$", "", text, flags=re.MULTILINE)
    return text.strip()

def split_sentences(text):
    """
    Basic sentence splitter. Splits on . ! ? 
    Filters out very short or very long fragments.
    """
    raw_sentences = re.split(r"(?<=[.!?])\s+", text)
    sentences = []
    for s in raw_sentences:
        s = s.strip()
        word_count = len(s.split())
        # Keep sentences that are a reasonable length
        if 6 <= word_count <= 60:
            sentences.append(s)
    return sentences


#  QUESTION GENERATION 

# Mapping of opening words/phrases to question types
WHAT_IS_TRIGGERS = [
    "is", "are", "was", "were", "refers to", "defined as",
    "known as", "called", "means", "stands for",
]

EXPLAIN_TRIGGERS = [
    "because", "therefore", "thus", "due to", "as a result",
    "causes", "leads to", "results in", "enables", "allows",
    "involves", "consists of", "comprises",
]

HOW_TRIGGERS = [
    "works by", "functions by", "operates", "performed by",
    "achieved by", "done by", "carried out",
]

WHY_TRIGGERS = [
    "important", "essential", "critical", "significant",
    "necessary", "required", "needed", "must", "crucial",
]

def extract_subject(sentence):
    """
    Pull out a rough subject phrase from the sentence.
    Strategy: take the first 1-5 words before the main verb.
    """
    words = sentence.split()
    # Cap subject to first 5 words for readability
    subject = " ".join(words[:min(5, len(words))])
    # Strip trailing punctuation from subject
    subject = subject.rstrip(".,;:!?")
    return subject

def generate_questions_from_sentence(sentence):
    """
    Apply rule-based patterns to turn a sentence into 1-2 questions.
    Returns a list of question strings.
    """
    questions = []
    lower = sentence.lower()
    subject = extract_subject(sentence)

    matched = False

    # Rule 1 -- "What is ___?" for definition-style sentences
    for trigger in WHAT_IS_TRIGGERS:
        if trigger in lower:
            questions.append(f"What is {subject}?")
            matched = True
            break

    # Rule 2 -- "Explain ___." for cause/process sentences
    for trigger in EXPLAIN_TRIGGERS:
        if trigger in lower:
            questions.append(f"Explain {subject}.")
            matched = True
            break

    # Rule 3 -- "How does ___ work?" for mechanism sentences
    for trigger in HOW_TRIGGERS:
        if trigger in lower:
            questions.append(f"How does {subject} work?")
            matched = True
            break

    # Rule 4 -- "Why is ___ important?" for importance sentences
    for trigger in WHY_TRIGGERS:
        if trigger in lower:
            questions.append(f"Why is {subject} important?")
            matched = True
            break

    # Rule 5 -- Fallback: generic "What does ___ mean?" for any sentence
    if not matched:
        questions.append(f"What does the following statement mean: \"{sentence}\"")

    return questions

def generate_all_questions(sentences):
    """
    Run question generation across all sentences.
    Deduplicate and number results.
    """
    seen = set()
    results = []
    q_number = 1

    for sentence in sentences:
        qs = generate_questions_from_sentence(sentence)
        for q in qs:
            # Normalise for deduplication
            key = q.lower().strip()
            if key not in seen:
                seen.add(key)
                results.append({
                    "number": q_number,
                    "question": q,
                    "source_sentence": sentence,
                })
                q_number += 1

    return results


#  OUTPUT SAVING 

def save_txt(questions, output_path):
    """Save questions as a numbered plain text file."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("GENERATED QUESTIONS\n")
        f.write("=" * 56 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total questions: {len(questions)}\n")
        f.write("=" * 56 + "\n\n")
        for item in questions:
            f.write(f"Q{item['number']:>3}. {item['question']}\n")
            f.write(f"      [Source] {item['source_sentence']}\n\n")
    info(f"Saved TXT  --> {output_path}")

def save_json(questions, output_path):
    """Save questions as a structured JSON file."""
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_questions": len(questions),
        "questions": questions,
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=4)
    info(f"Saved JSON --> {output_path}")


# ---------- DISPLAY PREVIEW ----------

def preview_questions(questions, limit=10):
    """Print first N questions to the terminal."""
    print_header(f"QUESTION PREVIEW  (showing first {min(limit, len(questions))})")
    for item in questions[:limit]:
        print(f"  Q{item['number']:>3}. {item['question']}")
    if len(questions) > limit:
        print(f"\n  ... and {len(questions) - limit} more in the output files.")


#  MAIN 

def main():
    print_line()
    print("  DOCUMENT --> QUESTION GENERATOR")
    print("  MVP Edition — No AI, pure rule-based logic")
    print_line()

    # --- Get file path ---
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
    else:
        filepath = input("\n  Enter the path to your PDF or TXT file:\n  > ").strip()

    # --- Validate ---
    if not os.path.exists(filepath):
        error(f"File not found: {filepath}")
        sys.exit(1)

    # --- Extract ---
    print_header("STEP 1 -- EXTRACTING TEXT")
    raw_text = extract_text(filepath)
    info(f"Extracted {len(raw_text):,} characters of raw text")

    if not raw_text.strip():
        error("No text could be extracted from this file.")
        sys.exit(1)

    # --- Clean & Split ---
    print_header("STEP 2 -- PROCESSING TEXT")
    cleaned = clean_text(raw_text)
    sentences = split_sentences(cleaned)
    info(f"Found {len(sentences)} usable sentences")

    if not sentences:
        warn("Not enough sentences found to generate questions.")
        warn("Try a file with more complete sentences.")
        sys.exit(1)

    # --- Generate ---
    print_header("STEP 3 -- GENERATING QUESTIONS")
    questions = generate_all_questions(sentences)
    info(f"Generated {len(questions)} unique questions")

    # --- Output paths ---
    base_dir = os.path.dirname(os.path.abspath(filepath))
    txt_out  = os.path.join(base_dir, "questions.txt")
    json_out = os.path.join(base_dir, "questions.json")

    # --- Save ---
    print_header("STEP 4 -- SAVING OUTPUT")
    save_txt(questions, txt_out)
    save_json(questions, json_out)

    # --- Preview ---
    preview_questions(questions, limit=10)

    # --- Done ---
    print()
    print_line()
    print(f"  Done. {len(questions)} questions saved to:")
    print(f"    {txt_out}")
    print(f"    {json_out}")
    print_line()
    print()


if __name__ == "__main__":
    main()
