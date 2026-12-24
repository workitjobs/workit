"""The resume header read by rules and the profile it fills (KAN-436):
pure, no database. Every name, address and number here is made up."""

from app.services.header_fill import plan
from app.utils.resume_parser import HeaderReading, TextLink, read_header

EMPTY = {}


def test_a_contact_line_with_a_location_and_a_second_line_of_text():
    header = read_header(
        "Jane Q. Doe\n"
        "Stony Brook, NY | (631) 555-0100 | jane.doe@example.com | linkedin.com/in/janedoe | github.com/janedoe\n"
        "Secret Clearance | Open to relocation\n"
        "Education\nStony Brook University  May 2027\n"
    )
    assert header == HeaderReading(
        email="jane.doe@example.com", phone="(631) 555-0100", location="Stony Brook, NY",
        linkedin="https://linkedin.com/in/janedoe", github="https://github.com/janedoe",
        text=("Secret Clearance", "Open to relocation"),
    )


def test_extra_links_a_street_and_us_citizen():
    # The street is never kept, only its city; "U.S. Citizen" is Application
    # Questions' answer, which the header prints itself
    header = read_header(
        "JOHN SMITH\n"
        "123 Main St, Albany, NY 12203 • john@example.org • +1 518-555-0123\n"
        "https://johnsmith.dev  www.behance.net/jsmith  U.S. Citizen\n"
        "Experience\n"
    )
    assert header.location == "Albany, NY"
    assert header.phone == "+1 518-555-0123"
    assert header.links == ("https://johnsmith.dev", "https://www.behance.net/jsmith")
    assert header.text == ()


def test_an_objective_sentence_above_the_first_heading_is_not_taken():
    header = read_header(
        "Alex Kim\n"
        "alex@example.com 6315550100 github.com/alexk\n"
        "Motivated computer science student seeking a summer internship to apply my skills in backend systems.\n"
        "Seeking a role.\n"
        "Experience\n"
    )
    assert header.text == ()
    assert (header.email, header.phone, header.github) == (
        "alex@example.com", "6315550100", "https://github.com/alexk")


def test_labels_come_off_and_an_abbreviation_is_no_sentence_end():
    header = read_header(
        "Priya Patel\n"
        "Email: priya@example.com   Phone: 212.555.0199   LinkedIn: linkedin.com/in/priya\n"
        "New York, NY · Authorized to work in the U.S. · Eligible for security clearance\n"
        "Skills\n"
    )
    assert header.location == "New York, NY"
    assert header.linkedin == "https://linkedin.com/in/priya"
    assert header.text == ("Authorized to work in the U.S.", "Eligible for security clearance")


def test_no_heading_near_the_top_means_no_header():
    assert read_header("Jane Doe\njane@example.com\n" + "words\n" * 20 + "Experience\n") == HeaderReading()
    assert read_header("") == HeaderReading()


# --- The profile it fills -------------------------------------------------

READ = HeaderReading(
    email="jane.doe@example.com", phone="(631) 555-0100", location="Stony Brook, NY",
    linkedin="https://linkedin.com/in/janedoe", github="https://github.com/janedoe",
    links=("https://janedoe.dev",), text=("Secret Clearance", "Open to relocation"),
)


def test_an_empty_profile_takes_every_field():
    fill = plan(EMPTY, READ, sign_in_email="jane@school.edu")
    assert fill.added == {
        "contact_email": "jane.doe@example.com", "phone_number": "(631) 555-0100",
        "location": "Stony Brook, NY", "linkedin_url": "https://linkedin.com/in/janedoe",
        "github_url": "https://github.com/janedoe", "portfolio_url": "https://janedoe.dev",
        "resume_header_extra": "Secret Clearance | Open to relocation",
    }
    assert fill.offers == [] and not fill.overflow


def test_a_value_is_never_overwritten_and_a_different_one_is_offered():
    profile = {
        "phone_number": "631-555-0100",  # the same number, written another way
        "location": "Albany, NY",
        "linkedin_url": "https://www.linkedin.com/in/janedoe/",  # the same link
        "resume_header_extra": "Open to relocation",
    }
    fill = plan(profile, READ, sign_in_email="jane.doe@example.com")
    assert "phone_number" not in fill.added and "linkedin_url" not in fill.added
    assert "contact_email" not in fill.added  # the sign-in email already says it
    assert "location" not in fill.added and "resume_header_extra" not in fill.added
    assert [(o.field, o.value) for o in fill.offers] == [
        ("location", "Stony Brook, NY"), ("resume_header_extra", "Secret Clearance | Open to relocation")]
    assert fill.added["github_url"] == "https://github.com/janedoe"


def test_a_link_with_no_free_field_joins_the_additional_line():
    profile = {"portfolio_url": "https://old.example.com", "other_url": "https://scholar.example.edu/x"}
    fill = plan(profile, HeaderReading(links=("https://janedoe.dev",), text=("Open to relocation",)))
    assert fill.added == {"resume_header_extra": "Open to relocation | janedoe.dev"}


def test_more_text_than_the_line_holds_is_left_for_the_header_panel():
    long = HeaderReading(text=("Active TS/SCI clearance with polygraph", "Open to relocation anywhere in the US",
                               "Available from June 2027"))
    fill = plan(EMPTY, long)
    assert fill.added == {} and fill.overflow


def test_a_value_my_profile_would_refuse_is_left_out():
    fill = plan(EMPTY, HeaderReading(phone="1" * 40, links=("https://bad host.com",)))
    assert fill.added == {} and fill.offers == []


# --- links behind the header's words (KAN-896) -----------------------------------

LINKED_HEADER = (
    "Jordan Rivera\n"
    "jordan@example.com | GitHub | LinkedIn | Portfolio\n"
    "Education\nRiverside State University  May 2026\n"
    "Projects\nGitlytics | GitHub  June 2025\n"
)
CONTACT = "jordan@example.com | GitHub | LinkedIn | Portfolio"


def _linked(url: str, words: str, line: str = CONTACT) -> TextLink:
    return TextLink.of(url, words, line)


def test_a_linked_word_in_the_header_is_its_link_and_no_free_text():
    links = [
        _linked("https://github.com/jordanrivera-demo", "GitHub"),
        _linked("https://www.linkedin.com/in/jordanrivera-demo", "LinkedIn"),
        _linked("https://jordanrivera.dev", "Portfolio"),
        # A project's "GitHub" is on its own line, not the header's
        _linked("https://github.com/jordanrivera-demo/gitlytics", "GitHub", "Gitlytics | GitHub June 2025"),
    ]
    # Before: the words alone, as free text for the Additional line
    assert read_header(LINKED_HEADER).text == ("GitHub", "LinkedIn", "Portfolio")
    header = read_header(LINKED_HEADER, links)
    assert header == HeaderReading(
        email="jordan@example.com", github="https://github.com/jordanrivera-demo",
        linkedin="https://www.linkedin.com/in/jordanrivera-demo", links=("https://jordanrivera.dev",),
    )
    assert plan(EMPTY, header).added == {
        "contact_email": "jordan@example.com", "linkedin_url": "https://www.linkedin.com/in/jordanrivera-demo",
        "github_url": "https://github.com/jordanrivera-demo", "portfolio_url": "https://jordanrivera.dev",
    }


def test_a_profile_link_is_never_overwritten_by_a_linked_word():
    header = read_header(LINKED_HEADER, [_linked("https://github.com/jordanrivera-demo", "GitHub")])
    fill = plan({"github_url": "https://github.com/someone-else"}, header)
    assert "github_url" not in fill.added
    assert [(o.field, o.value) for o in fill.offers] == [("github_url", "https://github.com/jordanrivera-demo")]


def test_an_address_the_text_shows_and_links_is_read_once():
    text = "Jordan Rivera\njordanrivera.dev | github.com/jordanrivera-demo\nEducation\n"
    line = "jordanrivera.dev | github.com/jordanrivera-demo"
    links = [_linked("https://www.jordanrivera.dev/", "jordanrivera.dev", line),
             _linked("https://github.com/jordanrivera-demo/", "github.com/jordanrivera-demo", line)]
    assert read_header(text, links) == read_header(text)


def test_a_mailto_link_gives_the_email_only_when_the_text_shows_none():
    text = "Jordan Rivera\nEmail | (555) 555-0142\nEducation\n"
    line = "Email | (555) 555-0142"
    header = read_header(text, [_linked("mailto:jordan@example.com", "Email", line)])
    assert (header.email, header.text) == ("jordan@example.com", ())
    shown = read_header(LINKED_HEADER, [_linked("mailto:other@example.com", "jordan@example.com")])
    assert shown.email == "jordan@example.com"


def test_an_icon_link_with_no_words_counts_by_its_line_and_the_name_can_be_a_link():
    text = "Jordan Rivera\n  jordan@example.com\nEducation\n"
    links = [_linked("https://github.com/jordanrivera-demo", "", " jordan@example.com"),
             _linked("https://jordanrivera.dev", "Jordan Rivera", "Jordan Rivera")]
    header = read_header(text, links)
    assert (header.github, header.links) == ("https://github.com/jordanrivera-demo", ("https://jordanrivera.dev",))


def test_only_web_and_email_addresses_are_links():
    assert TextLink.of("tel:5550142", "Call", "Call") is None
    assert TextLink.of("javascript:void(0)", "x", "x") is None
    assert TextLink.of("#page=2", "x", "x") is None
    assert TextLink.of("https://example.com/" + "a" * 500, "x", "x") is None
    assert TextLink.of(b"www.jordanrivera.dev", " Portfolio ", "a  b").url == "https://www.jordanrivera.dev"
    assert TextLink.of("https://jordanrivera.dev", " My   Site ", "a  b") == TextLink(
        "https://jordanrivera.dev", "My Site", "a b")
