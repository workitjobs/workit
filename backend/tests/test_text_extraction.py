"""Text extraction's clean-up of what a PDF stores (app/services/text_extraction.py)."""

from app.services.text_extraction import repair_codes


def test_a_word_pdf_with_glyph_numbers_for_letters_reads_as_text():
    # Calibri through Word's PDF export, as on three career-center samples
    assert repair_codes("Surgery ;Ϯ ŵŽŶƚhƐͿ͕ Sƚ͘ JŽƐeƉh͛Ɛ 761-ϵϯϱϱ") == (
        "Surgery (2 months), St. Joseph’s 761-9355"
    )


def test_a_greek_letter_or_two_stays():
    assert repair_codes("Λ-calculus and ϵ-delta proofs") == "Λ-calculus and ϵ-delta proofs"


def test_shifted_punctuation_is_put_back_only_where_a_word_shows_it():
    assert repair_codes("Children¶s ³Top 100´ 20xx ± Present, Association²Division") == (
        "Children’s “Top 100” 20xx – Present, Association—Division"
    )
    # No letter, pilcrow, letter: a real ± stays
    assert repair_codes("within ± 5% of 10 m²") == "within ± 5% of 10 m²"


def test_a_control_character_where_a_bullet_was_drawn_is_a_bullet():
    assert repair_codes("Radiology: \x99  St. Barnabas") == "Radiology: •  St. Barnabas"
