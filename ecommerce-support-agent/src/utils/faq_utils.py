
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FAQ_FILE = PROJECT_ROOT / "data" / "FAQ_Knowledge.xlsx"


def read_faqs():
    """Read FAQ records from the Excel knowledge file."""

    if not FAQ_FILE.exists():
        raise FileNotFoundError(
            f"FAQ knowledge file not found: {FAQ_FILE}"
        )

    df = pd.read_excel(FAQ_FILE, sheet_name="FAQs")

    required_columns = {
        "faq_id",
        "category",
        "question",
        "answer",
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing FAQ columns: {missing_columns}"
        )

    df = df.fillna("")

    return df.to_dict(orient="records")


def search_faq(search_text: str, top_k: int = 3):
    """Search FAQs using simple keyword matching."""

    faqs = read_faqs()

    search_words = set(
        search_text.lower().split()
    )

    results = []

    for faq in faqs:
        searchable_text = (
            f"{faq['category']} "
            f"{faq['question']} "
            f"{faq['answer']}"
        ).lower()

        faq_words = set(searchable_text.split())

        matched_words = search_words.intersection(
            faq_words
        )

        score = len(matched_words)

        if score > 0:
            results.append(
                {
                    "faq_id": faq["faq_id"],
                    "category": faq["category"],
                    "question": faq["question"],
                    "answer": faq["answer"],
                    "score": score,
                }
            )

    results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return results[:top_k]
