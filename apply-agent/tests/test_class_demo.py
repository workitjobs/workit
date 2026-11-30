"""The class demo (`apply app --demo`): which saved forms it queues, and that it keeps no record of its own ends."""

import unittest
from pathlib import Path

from apply import build, not_sent
from apply.plain import demo


class ClassDemo(unittest.TestCase):
    def test_queues_each_saved_forms_real_link_in_order(self):
        links = demo.links()
        self.assertEqual(len(links), len(demo.SHOWCASE) + 1)
        self.assertTrue(all(link.startswith("https://jobs.lever.co/") for link in links[:-1]))
        self.assertTrue(links[-1].startswith("https://jobs.ashbyhq.com/cohere/"))

    def test_writes_what_didnt_go_through_somewhere_of_its_own(self):
        kept = not_sent.LOG
        self.addCleanup(setattr, not_sent, "LOG", kept)
        demo._no_record()
        self.assertNotEqual(not_sent.LOG, kept)
        self.assertEqual(not_sent.LOG.name, kept.name)
        self.assertTrue(str(not_sent.LOG.parent.name).startswith("apply-demo-"))
        self.assertFalse(Path(not_sent.LOG).exists())


if __name__ == "__main__":
    unittest.main()


def test_find_jobs_lists_the_demo_jobs_first_and_a_pick_runs_just_those():
    shown = demo.matches()
    assert [job["company"] for job in shown] == ["Immuta", "Shield AI", "Belvedere Trading", "Hermeus"]
    assert all(job["auto_apply"] and job["company_domain"] for job in shown)
    assert [form for form, _, _ in demo.picked([shown[3]["url"], shown[0]["url"]])] == ["lever-hermeus", "lever-immuta"]
    assert demo.picked(["https://example.com/other"]) == demo.SHOWCASE


def test_find_jobs_shows_only_known_names_internships_in_the_demo():
    assert demo.shows({"company": "Rivian", "title": "Software Engineering Intern - Embedded"})
    assert not demo.shows({"company": "Meow", "title": "Software Engineer Intern"})
    assert not demo.shows({"company": "Nokia", "title": "Optical Engineer"})
    assert not demo.shows({"company": "Keysight Technologies", "title": "Agentic AI PhD Intern"})


def test_the_students_app_leaves_the_demo_out():
    """Fault: student.app imports the demo for `apply app --demo`, so the compile took it, with a developer's own
    essays, into every student's app."""
    assert demo.__name__ in build.DEVELOPER
