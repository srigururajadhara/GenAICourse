import re
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FAQ_FILE = PROJECT_ROOT / "data" / "FAQ_Knowledge.xlsx"

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did", "can", "could",
    "would", "should", "i", "my", "me", "we", "you", "your", "it", "this", "that",
    "to", "for", "of", "in", "on", "at", "by", "with", "about", "from", "how", "what",
    "when", "where", "who", "why", "have", "has", "be", "if", "or", "and",
}


def _tokenize(text: str) -> set:
    tokens = re.findall(r"[a-z0-9]+", str(text or "").lower())
    filtered = {t for t in tokens if len(t) > 1 and t not in STOPWORDS}
    return filtered or set(tokens)


def read_faqs() -> list:
    if not FAQ_FILE.exists():
        raise FileNotFoundError(f"FAQ knowledge file not found: {FAQ_FILE}")
    df = pd.read_excel(FAQ_FILE, sheet_name="FAQs")
    required_columns = {"faq_id", "category", "question", "answer"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"Missing FAQ columns: {missing}")
    return df.fillna("").to_dict(orient="records")


def search_faq(search_text: str, top_k: int = 3) -> list:
    faqs = read_faqs()
    query_tokens = _tokenize(search_text)
    if not query_tokens:
        return []
    results = []
    for faq in faqs:
        cat_tokens = _tokenize(faq["category"])
        q_tokens = _tokenize(faq["question"])
        a_tokens = _tokenize(faq["answer"])
        all_tokens = cat_tokens | q_tokens | a_tokens
        score = 0.0
        for qt in query_tokens:
            if qt in cat_tokens:
                score += 3.0
            if qt in q_tokens:
                score += 2.5
            if qt in a_tokens:
                score += 1.5
            if len(qt) >= 4 and qt not in all_tokens:
                prefix = qt[:4]
                if any(t.startswith(prefix) or qt.startswith(t[:4]) for t in all_tokens if len(t) >= 4):
                    score += 1.25
        if score > 0:
            results.append({
                "faq_id": faq["faq_id"],
                "category": faq["category"],
                "question": faq["question"],
                "answer": faq["answer"],
                "score": round(score, 2),
            })
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]
