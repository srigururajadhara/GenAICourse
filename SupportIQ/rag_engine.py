
import os

# Set environment limits before importing ML libraries.
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

from pathlib import Path

import faiss
import numpy as np
import torch
from sentence_transformers import SentenceTransformer


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

torch.set_num_threads(1)
torch.set_num_interop_threads(1)

BASE_DIR = Path(__file__).resolve().parent

KNOWLEDGE_BASE_DIR = BASE_DIR / "knowledge_base"
VECTOR_STORE_DIR = BASE_DIR / "vector_store"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_SIZE = 120
CHUNK_OVERLAP = 30
TOP_K = 4


# --------------------------------------------------
# RAG KNOWLEDGE BASE
# --------------------------------------------------

class SupportKnowledgeBase:

    def __init__(self):

        print("Loading sentence embedding model...")

        self.model = SentenceTransformer(
            MODEL_NAME,
            device="cpu"
        )

        self.index = None
        self.chunks = []
        self.metadata = []

        print("Embedding model loaded successfully.")

    # --------------------------------------------------
    # LOAD KNOWLEDGE DOCUMENTS
    # --------------------------------------------------

    def load_documents(self):

        documents = []

        if not KNOWLEDGE_BASE_DIR.exists():
            raise FileNotFoundError(
                f"Knowledge base folder not found: {KNOWLEDGE_BASE_DIR}"
            )

        for file_path in sorted(KNOWLEDGE_BASE_DIR.glob("*.txt")):

            text = file_path.read_text(
                encoding="utf-8"
            ).strip()

            if text:
                documents.append({
                    "filename": file_path.name,
                    "text": text
                })

        if not documents:
            raise ValueError(
                "No readable TXT documents found in knowledge_base."
            )

        print(f"Loaded {len(documents)} knowledge documents.")

        return documents

    # --------------------------------------------------
    # SPLIT DOCUMENTS INTO CHUNKS
    # --------------------------------------------------

    
    def split_into_chunks(self, text):

        import re

        # Detect FAQ-style question headings such as ## Q1.
        faq_pattern = r"(?=^##\s+Q\d+\.)"

        faq_sections = re.split(
            faq_pattern,
            text,
            flags=re.MULTILINE
        )

        # Use question-based chunks when FAQ headings exist.
        if len(faq_sections) > 1:

            chunks = []

            for section in faq_sections:

                section = section.strip()

                if not section:
                    continue

                words = section.split()

                # Keep each FAQ entry together when possible.
                if len(words) <= 250:
                    chunks.append(section)
                else:
                    # Split unusually long FAQ entries safely.
                    start = 0

                    while start < len(words):

                        end = start + CHUNK_SIZE

                        chunks.append(
                            " ".join(words[start:end])
                        )

                        if end >= len(words):
                            break

                        start = end - CHUNK_OVERLAP

            return chunks

        # Fallback chunking for regular documents.
        words = text.split()

        chunks = []
        start = 0

        while start < len(words):

            end = start + CHUNK_SIZE

            chunk = " ".join(words[start:end])

            if chunk.strip():
                chunks.append(chunk)

            if end >= len(words):
                break

            start = end - CHUNK_OVERLAP

        return chunks


    # --------------------------------------------------
    # BUILD FAISS VECTOR INDEX
    # --------------------------------------------------

    def build_index(self):

        documents = self.load_documents()

        self.chunks = []
        self.metadata = []

        for document in documents:

            document_chunks = self.split_into_chunks(
                document["text"]
            )

            for chunk_number, chunk in enumerate(document_chunks):

                self.chunks.append(chunk)

                self.metadata.append({
                    "filename": document["filename"],
                    "chunk_number": chunk_number
                })

        if not self.chunks:
            raise ValueError(
                "No text chunks were generated from the documents."
            )

        print(f"Generated {len(self.chunks)} text chunks.")

        print("Generating embeddings...")

        embeddings = self.model.encode(
            self.chunks,
            batch_size=1,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )

        embeddings = np.asarray(
            embeddings,
            dtype="float32"
        )

        self.index = faiss.IndexFlatIP(
            embeddings.shape[1]
        )

        self.index.add(embeddings)

        VECTOR_STORE_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        index_path = VECTOR_STORE_DIR / "technova.index"

        faiss.write_index(
            self.index,
            str(index_path)
        )

        print(f"FAISS index saved to: {index_path}")
        print(f"Total vectors indexed: {self.index.ntotal}")

    # --------------------------------------------------
    # SEARCH RELEVANT KNOWLEDGE
    # --------------------------------------------------

    def search(self, question, top_k=TOP_K):

        if self.index is None:
            raise RuntimeError(
                "Knowledge index has not been built. "
                "Call build_index() first."
            )

        if not question or not question.strip():
            raise ValueError(
                "Search question cannot be empty."
            )

        query_embedding = self.model.encode(
            [question],
            batch_size=1,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )

        query_embedding = np.asarray(
            query_embedding,
            dtype="float32"
        )

        result_count = min(
            top_k,
            self.index.ntotal
        )

        scores, indices = self.index.search(
            query_embedding,
            result_count
        )

        results = []

        for score, index_position in zip(
            scores[0],
            indices[0]
        ):

            if index_position < 0:
                continue

            results.append({
                "score": float(score),
                "text": self.chunks[index_position],
                "source": self.metadata[index_position]["filename"],
                "chunk_number": self.metadata[index_position]["chunk_number"]
            })

        return results


# --------------------------------------------------
# STANDALONE TEST
# --------------------------------------------------


if __name__ == "__main__":

    knowledge_base = SupportKnowledgeBase()

    print("\nBuilding TechNova knowledge index...\n")
    knowledge_base.build_index()

    test_questions = [
        "What does error code TN-204 mean?",
        "How can I reset my forgotten password?",
        "What are the support operating hours?",
        "How long does support take to respond to critical issues?",
        "Can I share my password with technical support?"
    ]

    for question in test_questions:

        print("\n" + "=" * 70)
        print(f"CUSTOMER QUESTION: {question}")
        print("=" * 70)

        results = knowledge_base.search(question, top_k=3)

        for number, result in enumerate(results, start=1):

            print(f"\nResult {number}")
            print(f"Source: {result['source']}")
            print(f"Similarity: {result['score']:.4f}")
            print(f"Content: {result['text'][:350]}")
