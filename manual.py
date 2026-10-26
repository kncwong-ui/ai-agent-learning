import logging
import re
import unicodedata
from pypdf import PdfReader
import math
from collections import Counter

MANUAL_FILE = "750-pm101_-en-p.pdf"

# Hide pypdf's repeated warnings; real errors still show
logging.getLogger("pypdf").setLevel(logging.ERROR)

def clean_text(text):
    """Condition the raw PDF text so searches match normal words."""
    text = text.replace("/uni00A0", " ")          # coded spaces -> real spaces
    text = unicodedata.normalize("NFKC", text)     # ligatures like 'ﬁ' -> 'fi'
    text = re.sub(r"[ \t]+", " ", text)            # squeeze repeated spaces
    return text.strip()
def load_pages():
    """Return a list of (page_number, text) for every page in the manual."""
    reader = PdfReader(MANUAL_FILE)
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            text = clean_text(page.extract_text() or "")
        except Exception as err:
            # One bad page shouldn't stop the whole manual
            print(f"Page {i + 1}: could not read text ({type(err).__name__}), skipped")
            text = ""
        pages.append((i + 1, text))
    return pages

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "be",
    "it", "this", "that", "with", "as", "by", "at", "from", "what", "how", "do",
    "does", "i", "my", "can", "when", "which", "if", "not", "you", "your", "see",
}


def words(text):
    """Lowercase words and numbers, without filler words."""
    return [w for w in re.findall(r"[a-z0-9]+", text.lower())
            if w not in STOPWORDS and len(w) > 1]


_index = None  # built once, then reused


def get_index():
    """Read the manual once and count the words on every page."""
    global _index
    if _index is None:
        pages = []
        doc_freq = Counter()  # how many pages each word appears on
        for num, text in load_pages():
            counts = Counter(words(text))
            pages.append((num, text, counts))
            doc_freq.update(counts.keys())
        _index = (pages, doc_freq)
    return _index


def search_manual(query, top_n=3):
    """Return the top pages for a question as (page_number, score, text)."""
    pages, doc_freq = get_index()
    total = len(pages)
    query_words = set(words(query))

    results = []
    for num, text, counts in pages:
        score = sum(counts[w] * math.log(total / doc_freq[w])
                    for w in query_words if counts[w])
        if score > 0:
            results.append((score, num, text))

    results.sort(reverse=True)
    return [(num, round(score, 1), text) for score, num, text in results[:top_n]]
MIN_SCORE = 5
MANUAL_NAME = "PowerFlex Drives with TotalFORCE Control Programming Manual (750-PM101)"


def search_manual_text(question):
    """Search the manual and format the results for the agent."""
    hits = [hit for hit in search_manual(question) if hit[1] >= MIN_SCORE]

    if not hits:
        return (f"No pages in {MANUAL_NAME} scored above the minimum for: {question!r}. "
                "Do not guess. Tell the user the manual doesn't seem to cover this.")

    parts = [f"Source: {MANUAL_NAME}. Page numbers are PDF viewer page numbers."]
    for num, score, text in hits:
        parts.append(f"\n--- Page {num} (score {score}) ---\n{text[:2500]}")
    return "\n".join(parts)
# Test section: runs only when you run this file directly
if __name__ == "__main__":
    for question in ["decel time", "bus regulator", "motor overload", "protection mode"]:
        print(f"\n=== {question} ===")
        for num, score, text in search_manual(question):
            print(f"  page {num} (score {score}): {text[:100]!r}")