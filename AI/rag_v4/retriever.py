
import json
import re
import unicodedata

from pathlib import Path
from query_expansion import expand_query

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent

KNOWLEDGE_PATH = (
    BASE_DIR
    / "knowledge"
    / "network_knowledge.jsonl"
)

TOP_K = 3
MIN_SCORE = 0.08


# =====================================
# 2. NORMALIZE TEXT
# =====================================

def normalize_text(text):

    text = text.lower().strip()

    text = text.replace("đ", "d")

    text = unicodedata.normalize(
        "NFD", text
    )

    text = "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )

    text = re.sub(
        r"[^a-z0-9\s./:_-]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# =====================================
# 3. KNOWLEDGE RETRIEVER
# =====================================

class KnowledgeRetriever:

    def __init__(
        self,
        knowledge_path=KNOWLEDGE_PATH
    ):

        self.knowledge_path = Path(
            knowledge_path
        )

        self.knowledge = (
            self.load_knowledge()
        )

        self.documents = (
            self.build_documents()
        )

        self.vectorizer = TfidfVectorizer(

            analyzer="word",

            ngram_range=(1, 2),

            token_pattern=(
                r"(?u)\b[\w./:_-]+\b"
            ),

            sublinear_tf=True
        )

        self.document_vectors = (
            self.vectorizer.fit_transform(
                self.documents
            )
        )

        print(
            "Knowledge loaded:",
            len(self.knowledge),
            "items"
        )


    # =================================
    # 4. LOAD KNOWLEDGE
    # =================================

    def load_knowledge(self):

        if not self.knowledge_path.exists():

            raise FileNotFoundError(
                self.knowledge_path
            )

        rows = []

        with self.knowledge_path.open(
            "r",
            encoding="utf-8-sig"
        ) as f:

            for line in f:

                if line.strip():

                    rows.append(
                        json.loads(line)
                    )

        required_keys = {
            "id",
            "category",
            "title",
            "keywords",
            "content",
            "commands"
        }

        seen = set()

        for row in rows:

            if not required_keys.issubset(row):

                raise ValueError(
                    "Invalid knowledge structure"
                )

            if row["id"] in seen:

                raise ValueError(
                    f"Duplicate ID: {row['id']}"
                )

            seen.add(row["id"])

        if not rows:

            raise ValueError(
                "Knowledge base is empty"
            )

        return rows


    # =================================
    # 5. BUILD SEARCH DOCUMENTS
    # =================================

    def build_documents(self):

        documents = []

        for item in self.knowledge:

            keywords = " ".join(
                item["keywords"]
            )

            commands = " ".join(
                item["commands"]
            )

            text = " ".join([

                item["title"],
                item["title"],

                item["category"],

                keywords,
                keywords,

                item["content"],

                commands
            ])

            documents.append(
                normalize_text(text)
            )

        return documents


    # =================================
    # 6. KEYWORD MATCHING
    # =================================

    def keyword_score(
        self,
        query,
        item
    ):

        keywords = item["keywords"]

        matched = 0.0

        for keyword in keywords:

            keyword = normalize_text(
                keyword
            )

            if not keyword:
                continue

            pattern = (
                r"(?<![a-z0-9])"
                + re.escape(keyword)
                + r"(?![a-z0-9])"
            )

            if re.search(pattern, query):

                if " " in keyword:
                    matched += 2.0

                else:
                    matched += 1.0

        return min(
            matched / 4.0,
            1.0
        )


    # =================================
    # 7. SEARCH KNOWLEDGE
    # =================================

    def search(
        self,
        question,
        top_k=TOP_K,
        min_score=MIN_SCORE
    ):

        # Expand the original question
        expanded_question = expand_query(
            question
        )

        # Normalize the expanded question
        query = normalize_text(
            expanded_question
        )

        if not query:

            return []

        query_vector = (
            self.vectorizer.transform(
                [query]
            )
        )

        similarities = cosine_similarity(

            query_vector,

            self.document_vectors

        ).flatten()

        results = []

        for index, item in enumerate(
            self.knowledge
        ):

            tfidf_score = float(
                similarities[index]
            )

            keyword_score = (
                self.keyword_score(
                    query,
                    item
                )
            )

            final_score = (

                0.7 * tfidf_score

                + 0.3 * keyword_score
            )

            if final_score < min_score:

                continue

            results.append({

                "id": item["id"],

                "category": item["category"],

                "title": item["title"],

                "content": item["content"],

                "commands": item["commands"],

                "score": round(
                    final_score, 4
                ),

                "tfidf_score": round(
                    tfidf_score, 4
                ),

                "keyword_score": round(
                    keyword_score, 4
                )
            })

        results.sort(

            key=lambda item: item["score"],

            reverse=True
        )

        return results[:top_k]


    # =================================
    # 8. BUILD RAG CONTEXT
    # =================================

    def build_context(
        self,
        question,
        top_k=TOP_K
    ):

        results = self.search(
            question,
            top_k=top_k
        )

        if not results:

            return ""

        contexts = []

        for item in results:

            commands = (
                "; ".join(item["commands"])
                if item["commands"]
                else "Không có"
            )

            context = (

                f"[{item['id']}] "
                f"{item['title']}\n"

                f"Kiến thức: "
                f"{item['content']}\n"

                f"Câu lệnh: {commands}"
            )

            contexts.append(
                context
            )

        return "\n\n".join(
            contexts
        )


# =====================================
# 9. INTERACTIVE TEST
# =====================================

if __name__ == "__main__":

    print("=" * 60)
    print("NETAI - RAG KNOWLEDGE RETRIEVER V2")
    print("=" * 60)

    retriever = KnowledgeRetriever()

    print("Query Expansion: Enabled")
    print("Retrieval: TF-IDF + Keyword Matching")
    print("Top K:", TOP_K)
    print("Minimum Score:", MIN_SCORE)

    while True:

        question = input(
            "\nNhap cau hoi (exit de thoat): "
        ).strip()

        if question.lower() == "exit":

            print("Program finished.")

            break

        if not question:

            print("Vui long nhap cau hoi.")

            continue

        expanded_question = expand_query(
            question
        )

        print("\nOriginal query:")
        print(question)

        print("\nExpanded query:")
        print(expanded_question)

        results = retriever.search(
            question
        )

        if not results:

            print(
                "Khong tim thay kien thuc phu hop."
            )

            continue

        print("\nTOP KNOWLEDGE RESULTS")
        print("-" * 60)

        for index, item in enumerate(
            results, 1
        ):

            print(
                f"\nTOP {index}"
            )

            print(
                "ID:", item["id"]
            )

            print(
                "Category:", item["category"]
            )

            print(
                "Title:", item["title"]
            )

            print(
                "Score:", item["score"]
            )

            print(
                "TF-IDF Score:",
                item["tfidf_score"]
            )

            print(
                "Keyword Score:",
                item["keyword_score"]
            )

            print(
                "Content:", item["content"]
            )

            print(
                "Commands:",
                ", ".join(item["commands"])
            )

        print("-" * 60)
