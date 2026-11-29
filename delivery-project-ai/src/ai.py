import os
import re
from pathlib import Path


def active_provider():
    """Select the explicitly requested provider, then configured credentials."""
    requested = os.getenv("AI_PROVIDER", "").strip().lower()
    if requested in {"gemini", "google", "google gemini"}:
        return "Google Gemini"
    if requested == "openai":
        return "OpenAI"
    if os.getenv("GEMINI_API_KEY", "").strip():
        return "Google Gemini"
    if os.getenv("OPENAI_API_KEY", "").strip():
        return "OpenAI"
    return "Demo"


def _gemini_generate(prompt, system):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system),
    )
    return response.text or "Gemini returned an empty response."


def _openai_generate(prompt, system):
    from openai import OpenAI

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", "").strip())
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    response = client.responses.create(
        model=model,
        instructions=system,
        input=prompt,
    )
    return response.output_text


def generate_text(prompt, system="You are a pragmatic management consultant and project delivery advisor."):
    provider = active_provider()
    if provider == "Google Gemini":
        try:
            return _gemini_generate(prompt, system)
        except Exception as exc:
            return (f"AI provider error (Google Gemini): {exc}\n\n"
                    "Check GEMINI_API_KEY, GEMINI_MODEL and your Google AI Studio API access.")
    if provider == "OpenAI":
        try:
            return _openai_generate(prompt, system)
        except Exception as exc:
            return f"AI provider error (OpenAI): {exc}\n\nCheck OPENAI_API_KEY, model access and network connection."
    return None


def extract_text(path):
    path = Path(path)
    suffix = path.suffix.lower()
    try:
        if suffix == ".txt":
            return path.read_text(encoding="utf-8", errors="ignore")
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if suffix == ".docx":
            from docx import Document
            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs)
    except Exception as exc:
        return f"Document extraction failed: {exc}"
    return ""


def _tokens(text):
    return set(re.findall(r"[a-zA-Z0-9]{3,}", text.lower()))


def answer_from_documents(question, docs):
    q = _tokens(question)
    ranked = []
    for d in docs:
        content = d["content"]
        chunks = [x.strip() for x in re.split(r"\n{1,}|(?<=[.!?])\s+", content) if len(x.strip()) > 30]
        for chunk in chunks:
            overlap = len(q & _tokens(chunk))
            if overlap:
                ranked.append((overlap, d["filename"], chunk))
    ranked.sort(reverse=True)
    context = "\n".join(f"- [{name}] {chunk}" for _, name, chunk in ranked[:8])
    if not context:
        context = "\n".join(f"- [{d['filename']}] {d['content'][:1200]}" for d in docs[:3])
    prompt = f"""Answer the user's question using only the supplied project-document excerpts.
If the documents do not contain the answer, say so clearly. Cite the filename for each key point.

QUESTION:
{question}

DOCUMENT EXCERPTS:
{context}
"""
    answer = generate_text(prompt, "You are a document analyst. Never invent facts. Clearly distinguish evidence from inference.")
    if answer:
        return answer
    return ("**Demo-mode retrieval results**\n\n"
            "No AI provider is configured, so this is a keyword-based evidence preview rather than an AI-generated answer.\n\n"
            f"**Question:** {question}\n\n**Relevant excerpts:**\n{context}\n\n"
            "Configure Gemini or OpenAI in the .env file to enable synthesized answers.")
