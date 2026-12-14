"""The proposal branch takes main's changes to the review files without failing
(KAN-1068). From 2026-11-17 to 2026-12-14 every daily run stopped at its merge
of main: teammates' PRs added checked rows at the end of checked_websites.csv,
where the branch had added its own. Run against local Git, never real GitHub."""

import json
import subprocess
from copy import deepcopy

import pytest

import domain_pr
from workit_scraper import wikidata

HEAD = "# note\nboard,website,company,note\n"


class TestMergedFiles:
    def test_both_sides_rows_are_kept_and_main_wins_a_board(self) -> None:
        base = HEAD + "x/y,y.com,Y,\nold/r,r.com,R,\n"
        # The branch removed a row and proposed two; one note has a comma.
        ours = HEAD + 'x/y,y.com,Y,\nw/a,a.com,A,"Wikidata Q1 (maker, in Ohio)"\nw/b,b.com,B,bot\n'
        # Main added a row, and a person checked board w/b first.
        theirs = base + "t/x,x.com,X,checked\nw/b,b.co,B,checked by a person\n"
        assert domain_pr.merged_rows(base, ours, theirs) == (
            HEAD + "x/y,y.com,Y,\nt/x,x.com,X,checked\nw/b,b.co,B,checked by a person\n"
            'w/a,a.com,A,"Wikidata Q1 (maker, in Ohio)"\n'
        )

    def test_the_ledger_keeps_main_and_the_branch_lookups(self) -> None:
        base = json.dumps({"a": 1, "gone": 1})
        ours = json.dumps({"a": 2, "new": 3})
        theirs = json.dumps({"a": 1, "gone": 1, "main": 4})
        assert json.loads(domain_pr.merged_ledger(base, ours, theirs)) == {
            "a": 2,
            "main": 4,
            "new": 3,
        }
        assert json.loads(domain_pr.merged_ledger("", ours, "")) == {"a": 2, "new": 3}


class Repository:
    """A clone with a bare origin. `gh pr create` fails while `can_open` is
    False, as it did while the repo setting was off."""

    def __init__(self, root, monkeypatch):
        self.root = root
        self.prs = []
        self.can_open = False
        self.real_command = domain_pr.command
        monkeypatch.setattr(domain_pr, "command", self.command)
        monkeypatch.setattr(domain_pr, "pull_requests", lambda *_: deepcopy(self.prs))

    def git(self, *args, cwd=None):
        return self.real_command(["git", *args], cwd or self.root)

    def command(self, args, cwd):
        if args[:3] != ["gh", "pr", "create"]:
            return self.real_command(args, cwd)
        if not self.can_open:
            raise subprocess.CalledProcessError(
                1, args, stderr="GitHub Actions is not permitted to create pull requests"
            )
        branch = args[args.index("--head") + 1]
        self.prs.append(
            {
                "number": len(self.prs) + 1,
                "state": "open",
                "merged_at": None,
                "head": {"ref": branch, "repo": {"full_name": "owner/repo"}},
                "html_url": "https://github.com/owner/repo/pull/1",
            }
        )
        return self.prs[-1]["html_url"]

    def run(self, tmp_path, answers):
        metrics = tmp_path / "metrics.json"
        boards = [{"board": board, "company": company} for board, company, _ in answers]
        metrics.write_text(json.dumps({"boards_without_domain": boards}), encoding="utf-8")
        found = {company: wikidata.Answer(site, "Q1", "a company") for _, company, site in answers}
        return domain_pr.run(
            self.root, "owner/repo", publishing=True, metrics=metrics, look_up=found.__getitem__
        )

    def show(self, ref, name=domain_pr.CHECKED):
        self.git("fetch", "origin", ref)
        return self.git("show", f"FETCH_HEAD:{name}")

    def commit_on(self, ref, change, message):
        """A person's commit on `ref`, pushed: `change` maps the CSV's text."""
        path = self.root.parent / "person"
        self.git("fetch", "origin", ref)
        self.git("worktree", "add", "--detach", str(path), "FETCH_HEAD")
        try:
            target = path / domain_pr.CHECKED
            target.write_text(change(target.read_text(encoding="utf-8")), encoding="utf-8")
            self.git("commit", "-am", message, cwd=path)
            self.git("push", "origin", f"HEAD:refs/heads/{ref}", cwd=path)
        finally:
            self.git("worktree", "remove", "--force", str(path))


@pytest.fixture
def repository(tmp_path, monkeypatch):
    root, origin = tmp_path / "repo", tmp_path / "origin.git"
    (root / "scraper").mkdir(parents=True)

    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("init", "--bare", str(origin))
    git("init", "-b", "main")
    git("config", "user.name", "Test Developer")
    git("config", "user.email", "test@example.com")
    (root / domain_pr.CHECKED).write_text(HEAD + "x/y,y.com,Y,\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "Checked websites")
    git("remote", "add", "origin", str(origin))
    git("push", "-u", "origin", "main")
    return Repository(root, monkeypatch)


def test_rows_added_on_main_never_block_the_proposal_branch(repository, tmp_path):
    repo = repository
    branch = domain_pr.PREFIX + "after-0"
    # The setting is off: the rows reach the branch, the PR does not open.
    with pytest.raises(subprocess.CalledProcessError):
        repo.run(tmp_path, [("w/a", "A", "a.com"), ("w/b", "B", "b.com"), ("w/c", "C", "c.com")])
    first = repo.git("ls-remote", "origin", f"refs/heads/{branch}").split()[0]

    # A reviewer removes one proposal on the branch; two PRs on main add
    # checked rows at the same end of the file, one for a proposed board.
    def without_c(text):
        return "".join(line for line in text.splitlines(True) if not line.startswith("w/c,"))

    repo.commit_on(branch, without_c, "Review")
    repo.commit_on("main", lambda text: text + "t/x,x.com,X,checked\n", "KAN-881")
    repo.commit_on("main", lambda text: text + "w/b,b.co,B,checked by a person\n", "KAN-871")
    main = repo.show("main")

    repo.can_open = True
    assert repo.run(tmp_path, [("w/d", "D", "d.com")]) == 0

    assert [pr["head"]["ref"] for pr in repo.prs] == [branch]
    rows = [line.split(",")[:2] for line in repo.show(branch).splitlines()[2:]]
    assert rows == [
        ["x/y", "y.com"],
        ["t/x", "x.com"],
        ["w/b", "b.co"],
        ["w/a", "a.com"],
        ["w/d", "d.com"],
    ]
    ledger = json.loads(repo.show(branch, domain_pr.LEDGER))
    assert sorted(ledger) == ["w/a", "w/b", "w/c", "w/d"]
    # A normal push: the branch moved forward from the first run's push, and
    # main holds only what people put there.
    head = repo.git("ls-remote", "origin", f"refs/heads/{branch}").split()[0]
    repo.git("fetch", "origin", branch)
    repo.git("merge-base", "--is-ancestor", first, head)
    assert repo.show("main") == main
