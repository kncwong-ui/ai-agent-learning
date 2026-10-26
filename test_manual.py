import os
import pytest
from manual import MANUAL_FILE, clean_text, search_manual, search_manual_text

needs_manual = pytest.mark.skipif(
    not os.path.exists(MANUAL_FILE),
    reason="Manual PDF not present (it's gitignored; download 750-PM101 to run these)",
)


def top_pages(question):
    return [num for num, score, text in search_manual(question)]


# ---- Cleaning: no PDF needed ----

def test_clean_text_fixes_ligatures_and_coded_spaces():
    assert clean_text("conﬁguration/uni00A0mode") == "configuration mode"


# ---- Golden set: answers verified by hand in the PDF ----

@needs_manual
def test_decel_inhibit_finds_page_64():
    assert 64 in top_pages("decel inhibit fault action")


@needs_manual
def test_protection_mode_finds_page_10_first():
    assert top_pages("protection mode")[0] == 10


@needs_manual
def test_unrelated_question_is_not_found():
    assert "No pages" in search_manual_text("warranty period")


@needs_manual
def test_results_cite_source_and_page():
    result = search_manual_text("protection mode")
    assert "750-PM101" in result
    assert "--- Page 10" in result