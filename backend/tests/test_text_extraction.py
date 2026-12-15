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


def _pdf(content: bytes) -> bytes:
    """A one-page PDF in Helvetica whose page draws `content`."""
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(612, 792)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)}),
    })
    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject("/Contents")] = writer._add_object(stream)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


SHOWN = b"BT /F1 11 Tf 72 700 Td " + b" ".join(
    b"(Line %d of the experience this student wrote in full) Tj 0 -14 Td" % n for n in range(8)
) + b" ET"


def test_text_drawn_invisible_beside_visible_text_is_left_out():
    from app.services.text_extraction import extract_pdf_text

    # An accessibility tool's second copy of the page, in render mode 3
    hidden = b" BT 3 Tr /F1 11 Tf 72 300 Td (Garbled second copy) Tj ET"
    text = extract_pdf_text(_pdf(SHOWN + hidden))
    assert "Line 7 of the experience" in text
    assert "Garbled" not in text


def test_a_scanned_pages_invisible_text_is_kept():
    from app.services.text_extraction import extract_pdf_text

    # OCR text over a scan is invisible and the page's only text
    ocr = b"BT 3 Tr /F1 11 Tf 72 700 Td (Research Assistant at the lab) Tj ET"
    assert "Research Assistant" in extract_pdf_text(_pdf(ocr))


def test_words_wingdings_bullet_read_as_x_is_a_bullet():
    text = "Intern\nx  Taught math.\nx  Graded tests.\no  Led a club.\nx-ray tech\n"
    assert repair_codes(text) == "Intern\n•  Taught math.\n•  Graded tests.\n•  Led a club.\nx-ray tech\n"
    assert repair_codes("x  Only one line") == "x  Only one line"
