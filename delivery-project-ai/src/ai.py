import os
import re
from pathlib import Path

def get_openai_api_key():
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if key:
        return key
    try:
        import streamlit as st
        return str(st.secrets.get("OPENAI_API_KEY", "")).strip()
    except Exception:
        return ""


def _openai_generate(prompt, system):
    from openai import OpenAI
    client = OpenAI(api_key=get_openai_api_key())
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    response = client.chat.completions.create(
        model=model,
        messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
        temperature=0.3
    )
    return response.choices[0].message.content

def generate_text(prompt, system="You are a pragmatic management consultant and project delivery advisor."):
    if get_openai_api_key():
        try:
            return _openai_generate(prompt, system)
        except Exception as exc:
            return f"AI provider error: {exc}\n\nPlease verify your API key, model access and network connection."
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
        # Simple paragraph retrieval for the MVP; replace with embeddings/vector search later.
        chunks = [x.strip() for x in re.split(r"\n{1,}|(?<=[.!?])\s+", content) if len(x.strip()) > 30]
        for chunk in chunks:
            overlap = len(q & _tokens(chunk))
            if overlap:
                ranked.append((overlap, d["filename"], chunk))
    ranked.sort(reverse=True)
    context = "\n".join(f"- [{name}] {chunk}" for _,name,chunk in ranked[:8])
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
            "No OpenAI API key is configured, so this is a keyword-based evidence preview rather than an AI-generated answer.\n\n"
            f"**Question:** {question}\n\n**Relevant excerpts:**\n{context}\n\n"
            "Add an OpenAI API key to enable synthesized answers with source-aware reasoning.")
