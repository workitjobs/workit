"""WorkIt Auto Apply's profile is WorkIt's (W11): read at each Start, its files with it, and what the student answers
in Needs you sent back. No profile file and no Test Person: a first launch with neither starts all the same."""

import re
import threading
from datetime import date

import pytest

from apply import asking, cli, essays, home, regenerate, student, writing
from apply import workit as workit_module
from apply.adapters import SetupError
from apply.answer_bank import AnswerBank
from apply.answers_tab import AnswersTab, saving_answers
from apply.model import Question
from apply.profile import ApplicantProfile
from apply.workit import Unreachable

STORY = "# Story bank: Sam\n\n## Sam's own essays\nI built a shelf scanner.\n\n## Acme: Intern (Jun 2026-Aug 2026)\n- Cut the report.\n"


class WorkIt:
    """WorkIt's profile route and file reads, as `apply.workit.WorkIt` answers them."""

    def __init__(self, down: bool = False):
        self.down, self.saved, self.uploaded = down, [], []

    def applicant_profile(self) -> dict:
        if self.down:
            raise Unreachable("api.workitjobs.ai: timed out")
        return {"profile": {"identity": {"legal_first_name": "Sam"}},
                "policies": {"how_heard": {"text": "WorkIt"}, "high_stakes_job_systems": [], "sms_opt_in": False,
                             "cover_letter": "always"},
                "files": {"resume": {"name": "../Sam_Resume.pdf", "uploaded_resume_id": "r1"}},
                "writing": {"story_bank": STORY, "voice": "Short sentences. No dashes."}}

    def profile_file(self, where: dict) -> bytes:
        return b"%PDF resume " + where["uploaded_resume_id"].encode()

    def save_answered(self, answered: dict, facts: dict, removed: list | tuple = ()) -> None:
        if self.down:
            raise Unreachable("api.workitjobs.ai: timed out")
        self.saved.append((answered, facts, *([list(removed)] if removed else [])))

    def upload_profile(self, profile: dict, story_bank: str, voice: str) -> dict:
        self.uploaded.append((profile, story_bank, voice))
        return {"facts": 3, "answered": 1, "samples": 2, "style_card": True}


def test_a_start_reads_the_profile_and_its_files_from_workit(tmp_path, monkeypatch):
    """Fault: the profile or its resume came from the Mac, WorkIt's empty list wiped one of Apply's own, the
    extension's "WorkIt" answered "How did you hear about us?" in place of Apply's own answer, or Apply's default
    `cover_letter: only_when_required` won over the student's Optional Cover Letters switch, on on WorkIt
    (KAN-1075)."""
    monkeypatch.setattr(student, "FILES", tmp_path / "files")
    profile = ApplicantProfile({}, tmp_path, {"high_stakes_job_systems": ["ashby"], "how_heard": {"text": "Company "
                               "careers page"}, "sms_opt_in": True})

    student.profile_from_workit(profile, WorkIt())

    resume = profile.get("files.resume_pdf")
    assert profile.get("identity.legal_first_name") == "Sam"
    assert resume == tmp_path / "files" / "Sam_Resume.pdf" and resume.read_bytes() == b"%PDF resume r1"  # a name only
    assert profile.policy("sms_opt_in") is False and profile.policy("high_stakes_job_systems") == ["ashby"]
    assert profile.policy("how_heard.text") == "Company careers page"
    assert profile.policy("cover_letter") == "always"


def test_a_start_workit_doesnt_answer_says_so_and_changes_nothing(tmp_path):
    profile = ApplicantProfile({"identity": {"legal_first_name": "Before"}}, tmp_path, {})

    with pytest.raises(SetupError, match="didn't come from WorkIt"):
        student.profile_from_workit(profile, WorkIt(down=True))
    assert profile.get("identity.legal_first_name") == "Before"


def test_a_needs_you_answer_goes_to_workit_and_waits_there_when_it_doesnt_answer(tmp_path, monkeypatch):
    """Fault: an answer saved into a profile with no file was lost, or a failed send dropped it."""
    workit = WorkIt(down=True)
    monkeypatch.setattr(student, "WorkIt", lambda: workit)
    profile = ApplicantProfile({}, tmp_path, {}, saver=student.to_workit)

    with pytest.raises(Unreachable):
        profile.save_answered("Which shift?", "Nights")
    profile.set("identity.pronouns", "They/them")
    profile.set("files.resume_pdf", "/Users/sam/r.pdf")
    workit.down = False
    profile.save()

    assert workit.saved == [({"Which shift?": "Nights"}, {"identity.pronouns": "They/them"})]  # never a file's path
    student.profile_from_workit(profile, workit)
    assert profile.answered("Which shift?") is None  # sent: WorkIt's profile holds it from now on


def test_the_answers_page_reads_the_profile_before_any_start_and_a_remove_reaches_workit(tmp_path, monkeypatch):
    """The window's Answers page shows what a form may need, before the first Start too, and its Remove takes a Needs
    you answer out on WorkIt. Fault: the page showed an empty profile until a Start, a failed read said nothing, a
    Remove stayed on the Mac, or one sent with a later answer to the same question took that answer out."""
    monkeypatch.setattr(student, "FILES", tmp_path / "files")
    workit = WorkIt(down=True)
    monkeypatch.setattr(student, "WorkIt", lambda: workit)
    profile = ApplicantProfile({}, tmp_path, {}, saver=student.to_workit)
    tab = AnswersTab(AnswerBank(), profile, read=lambda: student.read_profile(profile))

    down = tab.view()
    workit.down = False
    shown = tab.view()
    profile.save_answered("Which shift?", "Nights")
    tab.remove_answered("Which shift?")
    workit.down = True
    for change in (lambda: profile.save_answered("Remote?", "Yes"), lambda: tab.remove_answered("Remote?"),
                   lambda: profile.save_answered("Remote?", "No")):
        with pytest.raises(Unreachable):
            change()
    workit.down = False
    profile.save()

    assert "didn't come from WorkIt" in down["profile_note"] and down["profile"] == []
    assert shown["profile_note"] == "" and shown["voice"] == "Short sentences. No dashes."
    assert {"section": "identity", "facts": [["legal_first_name", "Sam"]]} in shown["profile"]
    assert workit.saved == [({"Which shift?": "Nights"}, {}), ({}, {}, ["Which shift?"]), ({"Remote?": "No"}, {})]
    assert profile.answered("Which shift?") is None and profile.answered("Remote?") == "No"


def test_a_run_reads_the_profile_after_the_bank_and_before_any_form_opens(tmp_path):
    started = []
    runs = student.Runs(ApplicantProfile({}, tmp_path, {}), AnswerBank(), make=lambda profile, bank: started.append(1),
                        refresh=lambda: (_ for _ in ()).throw(SetupError("Your profile didn't come from WorkIt")))

    with pytest.raises(SetupError, match="profile"):
        runs.run(["https://jobs.lever.co/acme/1"], show=lambda board: None)
    assert started == []


def test_a_first_launch_with_no_profile_and_no_sample_opens(tmp_path, monkeypatch):
    """Fault (found building the app, KAN-833): the app copied Test Person's sample/ into a data folder with no
    profile, and stopped at launch where the build ships no sample/. Without the copy, the first essay stopped
    on a Story bank file that wasn't there."""
    monkeypatch.setattr("apply.home.fill_from_sample", lambda: pytest.fail("Test Person copied"))
    monkeypatch.setattr(student, "AnswerBank", lambda *_: AnswerBank())
    opened = []
    monkeypatch.setattr(student.app_window, "run", lambda board, start, **_: opened.append(start))  # and its accounts tab

    student.app()

    assert len(opened) == 1  # the window opened, and the patched copy above was never made
    # Until the first Start reads WorkIt's, an empty Story bank, never the data folder's file (a Developer's own).
    assert "<story_bank>\n</story_bank>" in essays.sources(ApplicantProfile({}, tmp_path, {}))


def test_a_second_start_opens_no_second_app(tmp_path, monkeypatch):
    """Fault (found on Ubuntu, 2026-12-22): the menu entry pressed again opened a second whole app on the same data
    folder, and closing it removed the app.pid of the first."""
    lock, asked = tmp_path / "app.lock", tmp_path / "come-forward"
    one = student.app_window.only_one
    monkeypatch.setattr(student.app_window, "only_one", lambda: one(lock, asked, "linux"))
    opened = []
    monkeypatch.setattr(student, "_app", lambda: pytest.fail("a second app"))
    asked.touch()  # a crash's: no window comes forward for it

    with one(lock, asked, "linux") as first:
        assert first and not asked.exists()
        student.app()
        assert opened == [] and asked.exists()  # the open window's sign to come forward
    monkeypatch.setattr(student, "_app", lambda: opened.append(1))
    student.app()
    assert opened == [1]


def test_a_launch_opens_the_window_while_the_keyring_waits_for_its_password(tmp_path, monkeypatch):
    """Fault (KAN-1093): on Sway no window opens till the student answers the keyring's prompt, since the clean-up reads
    the secrets first; or a launch before the first sign-in, with nothing kept, asks for a keyring."""
    answered, asked, ran, cleaned = threading.Event(), [], [], []
    monkeypatch.setattr(student, "open_keyring", lambda: asked.append(1) or (answered.wait(10) and ""))
    monkeypatch.setattr(student, "clean_up", lambda: cleaned.append(1))
    monkeypatch.setattr(student, "SECRETS", tmp_path / "secrets.bin")
    monkeypatch.setattr(student, "AnswerBank", lambda *_: AnswerBank())
    monkeypatch.setattr(student.app_window, "KEYRING_GRACE", 0.05)
    monkeypatch.setattr(student.app_window, "run", lambda board, **kw: ran.append((kw["keyring"].wait(0), kw["opened"])))
    (tmp_path / "secrets.bin").write_bytes(b"kept")
    student.app()
    answered.set()
    assert ran == [(False, student.clean_up)] and cleaned == []  # the window runs it once the keyring opens

    (tmp_path / "secrets.bin").unlink()
    monkeypatch.setattr(student.build, "STUDENT", True)
    student.app()
    assert asked == [1] and ran[1] == (True, None) and cleaned == [1]
    # A Developer checkout reads the keyring with no file too: its prompt kept the window closed (Sway, 2026-12-22).
    monkeypatch.setattr(student.build, "STUDENT", False)
    student.app()
    assert asked == [1, 1]


def test_apply_app_copies_no_test_person_and_says_it_runs_as_none(monkeypatch):
    """Fault: a Developer checkout's `apply app` copied Test Person into an empty data folder and said its window
    runs as Test Person ("the window says Sample data"), though the window reads the profile from WorkIt (W11)."""
    monkeypatch.setattr("apply.home.fill_from_sample", lambda: pytest.fail("Test Person copied"))
    monkeypatch.setattr(student, "app", lambda **kw: None)
    monkeypatch.setattr("apply.app_window.line_by_line", lambda: None)

    cli.main(["app"])


def test_a_start_reads_the_story_bank_and_voice_from_workit_and_leaves_the_data_folders_alone(tmp_path, monkeypatch):
    """Fault: an essay read the data folder's story-bank.md or voice.md (a Developer's own, in `apply app`) in place
    of WorkIt's, or a line a fill added went into that file."""
    monkeypatch.setattr(student, "FILES", tmp_path / "files")
    mine = home.STORY_BANK.read_text()
    profile = ApplicantProfile({}, tmp_path, {}, saver=lambda changes: None)

    student.profile_from_workit(profile, WorkIt())
    regenerate.keep_context(Question("q1", "Why Acme?", "textarea"), [], "I ride their trains", "Acme",
                            date(2026, 11, 26))

    assert essays.sources(profile).startswith(f"<story_bank>\n{STORY}")
    assert '- For "Why Acme?" at Acme: I ride their trains (2026-11-26)' in home.story_bank()
    assert writing.style_card() == "Short sentences. No dashes." and "shelf scanner" in writing.samples()
    assert home.STORY_BANK.read_text() == mine


def test_neither_an_essay_facts_answer_nor_a_regenerates_context_goes_to_workit(tmp_path, monkeypatch):
    """Fault: an Essay fact's answer was saved on WorkIt (in the profile, or as a Story bank line every essay's
    prompt carries), or what the student typed for Regenerate went to WorkIt."""
    monkeypatch.setattr(student, "FILES", tmp_path / "files")
    workit = WorkIt()
    monkeypatch.setattr(student, "WorkIt", lambda: workit)
    profile = ApplicantProfile({}, tmp_path, {}, saver=student.to_workit)
    student.profile_from_workit(profile, workit)
    answer = saving_answers(lambda: None, AnswersTab(AnswerBank(), profile))

    regenerate.keep_context(Question("q1", "Why Acme?", "textarea"), [], "I ride their trains", "Acme",
                            date(2026, 11, 26))
    said = answer({"company": "Acme", "posting_url": "https://acme.example/1"}, f"{essays.ASK}What did the report cut?",
                  "Twenty seconds")

    assert said == "Kept for this application only: the essay is written with it next time."
    assert workit.saved == [] and profile.facts().get("answered_questions") is None
    assert essays.TOLD == {"https://acme.example/1": {"What did the report cut?": "Twenty seconds"}}
    assert "Twenty seconds" not in home.story_bank() and "I ride their trains" in home.story_bank()


def test_an_answer_ai_would_have_given_is_kept_on_its_form_alone_and_its_skip_is_forgotten(tmp_path, monkeypatch):
    """Fault: an essay typed for Acme at the usage limit fills Beta's form, with no AI asked; an essay skipped there is
    never asked, or written, again; or an ordinary answer is no longer saved."""
    monkeypatch.setattr(student, "FILES", tmp_path / "files")
    workit = WorkIt()
    monkeypatch.setattr(student, "WorkIt", lambda: workit)
    profile = ApplicantProfile({}, tmp_path, {}, saver=student.to_workit)
    student.profile_from_workit(profile, workit)
    answer = saving_answers(lambda: None, AnswersTab(AnswerBank(), profile))
    why, acme = "Why do you want to work here?", {"company": "Acme", "posting_url": "https://acme.example/1"}
    monkeypatch.setattr(asking, "ONLY_HERE", {acme["posting_url"]: {why, "Cover Letter"}})

    assert answer(acme, why, "I love Acme's rockets.") == "Kept on this application only."
    assert answer(acme, "Cover Letter", "") == "Skipped: this form leaves it blank."
    assert workit.saved == [] and profile.facts().get("answered_questions") is None

    answer(acme, "Notice period", "Two weeks")
    assert profile.facts()["answered_questions"] == {"Notice period": "Two weeks"}
    answer(acme | {"posting_url": "https://beta.example/1"}, why, "Beta is where I learned to code.")  # asked of them there
    assert why in profile.facts()["answered_questions"]


def test_apply_upload_sends_the_data_folders_own_files_and_never_test_persons(monkeypatch, capsys):
    """Fault: `apply upload` left out the Story bank or the voice, or sent Test Person's sample."""
    workit = WorkIt()
    monkeypatch.setattr(cli.workit, "WorkIt", lambda: workit)
    with pytest.raises(SystemExit, match="Test Person"):
        cli.upload()  # the tests' data folder is Test Person's
    profile = ApplicantProfile.load(cli.DEFAULT_PROFILE)
    profile.set("sample_data", False)
    profile.save()

    cli.upload()

    facts, bank, voice = workit.uploaded[0]
    assert facts["identity"]["legal_first_name"] and bank == home.STORY_BANK.read_text()
    assert "files" not in facts  # paths on this Mac, which WorkIt never takes
    assert voice == writing.VOICE.read_text()
    assert "only what it lacked" in capsys.readouterr().out


def _yours() -> None:
    """The tests' data folder as a developer's own: Test Person's files without the sample flag."""
    profile = ApplicantProfile.load(cli.DEFAULT_PROFILE)
    profile.set("sample_data", False)
    profile.save()


@pytest.mark.parametrize(("files", "says"), [
    ({}, "there is no applicant-profile.yaml"),
    ({"applicant-profile.yaml": "identity: [unclosed\n"}, "isn't valid YAML at line 2, column 1"),
    ({"applicant-profile.yaml": "- a\n- b\n"}, "holds a list where the profile's sections belong"),
    ({"applicant-profile.yaml": b"identity:\n  legal_first_name: \xff\n"}, "applicant-profile.yaml isn't UTF-8"),
    ({"applicant-profile.yaml": "accounts: {workday_password: x}\n"}, "must not hold secrets: accounts.workday_password"),
    ({"applicant-profile.yaml": "identity: {legal_first_name: Sam}\n", "story-bank.md": b"\xfe\xff"},
     "story-bank.md isn't UTF-8"),
    ({"applicant-profile.yaml": "files: {resume_pdf: r.pdf}\n", "story-bank.md": "", "voice.md": ""},
     "hold nothing to send"),
])
def test_apply_upload_says_what_to_fix_in_a_file_it_cant_send(files, says, monkeypatch):
    """Fault: a broken YAML file, a list, a file that isn't UTF-8 or a secret printed a Python traceback, and an empty
    data folder sent an empty upload, where `apply upload` must say which file to fix (2026-11-28)."""
    monkeypatch.setattr(cli.workit, "WorkIt", lambda: pytest.fail("sent an upload it should have refused"))
    for name in ("applicant-profile.yaml", "story-bank.md", "voice.md"):
        (home.HOME / name).unlink(missing_ok=True)
    for name, text in files.items():
        (home.HOME / name).write_bytes(text if isinstance(text, bytes) else text.encode())
    with pytest.raises(SystemExit, match=re.escape(says)):
        cli.upload()


def test_every_command_says_a_broken_profile_in_one_line(monkeypatch):
    """Fault: a broken profile file printed a Python traceback in every command that read it, not only in upload:
    ApplicantProfile.load says what is wrong (profile.ProfileError), and cli.main prints it as one line."""
    (home.HOME / "applicant-profile.yaml").write_text("identity: [unclosed\n", encoding="utf-8")
    with pytest.raises(SystemExit, match=re.escape("apply: applicant-profile.yaml isn't valid YAML at line 2")):
        cli.main(["mail"])


class _Refuses:
    site = workit_module.LIVE

    def __init__(self, error):
        self.error = error

    def upload_profile(self, profile, story_bank, voice):
        raise self.error


@pytest.mark.parametrize(("error", "says"), [
    (workit_module.NotLoggedIn("no WorkIt login in the keychain"), "aren't signed in"),
    (workit_module.LoginExpired("WorkIt refused the login"), "sign-in has ended"),
    (workit_module.WorkItError("422", 422, {"detail": [{"loc": ["body", "story_bank"],
                                                         "msg": "String should have at most 200000 characters"}]}),
     "story-bank.md: String should have at most 200000 characters"),
    (workit_module.WorkItError("POST /apply-app/profile/upload: 404 Profile not found", 404), "404 Profile not found"),
])
def test_apply_upload_says_why_workit_refused_and_what_to_do(error, says, monkeypatch):
    """Fault: every refusal said "Run `uv run apply login` if you aren't signed in", whatever had failed (2026-11-28):
    only a sign-in to renew says so, a 422 names the file, and anything else gives WorkIt's own words."""
    _yours()
    monkeypatch.setattr(cli.workit, "WorkIt", lambda: _Refuses(error))
    with pytest.raises(SystemExit, match=re.escape(says)):
        cli.upload()


def test_apply_upload_names_what_workit_took_kept_and_never_takes(monkeypatch, capsys):
    """Fault: an upload said only "WorkIt took 0 profile facts", and nothing of the facts WorkIt kept its own value
    for, the files it never takes, or WorkIt's reason the Story bank and voice made no sample or style card
    (2026-11-28)."""
    _yours()
    took = {"facts": 1, "answered": 0, "samples": 0, "style_card": False, "took": ["identity.pronouns"],
            "kept": ["identity.phone", "education.school"], "kept_answers": 2,
            "samples_left_out": "story-bank.md gave no writing samples: your account already has some.",
            "style_card_left_out": "voice.md made no style card: no writing samples to go with it."}
    monkeypatch.setattr(cli.workit, "WorkIt", lambda: type("Took", (), {"site": workit_module.LIVE,
                                                                        "upload_profile": lambda *_: took})())
    cli.upload()

    out = capsys.readouterr().out
    assert "took 1 profile fact (identity.pronouns), 0 answers and 0 writing samples" in out
    assert "kept its own value for 2 facts (identity.phone, education.school)" in out
    assert "already had an answer for 2 questions" in out and "Not sent: files.resume_pdf" in out
    assert took["samples_left_out"] in out and took["style_card_left_out"] in out
