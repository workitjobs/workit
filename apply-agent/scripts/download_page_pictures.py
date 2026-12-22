"""Take the Download page's pictures of WorkIt for Mac (KAN-1126): the app's real window, drawn by its own page.

    uv run python scripts/download_page_pictures.py      (from apply-agent/, with Google Chrome installed)

It writes two files into the website (frontend/public/download/), which the Download page shows:
- workit-for-mac.webp: the student page (window/, built into STUDENT_PAGE) at 1280 x 770, twice the pixels, on
  Auto Apply's Queue tab with sample jobs, and the Mac's three window buttons where title_bar.py leaves them room;
- app-icon.webp: the app's own icon (assets/app-icon.png, the one the Dock shows) at 256 px.

The page is the real one, so the picture is the app as a student sees it, never a drawing (the user found drawings of
the window AI-made). A fake bridge answers its methods with the marketing site's student, Alex Morgan
(frontend/src/app/(landing)/feature-data.ts), and real employers from the site's other pictures. Run it after a change
to the window's look that the picture shows, after `npm run build` in window/, and commit both files. It runs the
system's Chrome (channel "chrome"), so it needs no Playwright browser download; the logos load from their own hosts.
"""

import base64
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from apply import app_window

APPLY = Path(__file__).resolve().parent.parent
OUT = APPLY.parent / "frontend" / "public" / "download"
ICON = APPLY / "assets" / "app-icon.png"
WIDTH, HEIGHT = 1280, 770  # the window's size in points: four job cards and the gap under the last
QUALITY = 0.9  # WebP's: text stays sharp at twice the pixels, the file a fifth of the PNG's

JOBS = [
    {"company": "Stripe", "domain": "stripe.com", "title": "Software Engineer Intern", "at": "San Francisco, CA",
     "match": 92},
    {"company": "Nike", "domain": "nike.com", "title": "Data Analyst Intern", "at": "Beaverton, OR", "match": 86},
    {"company": "Spotify", "domain": "spotify.com", "title": "Data Science Intern", "at": "New York, NY", "match": 88},
    {"company": "Airbnb", "domain": "airbnb.com", "title": "Software Engineering Intern", "at": "Remote", "match": 84},
]


def link(job: dict) -> str:
    return f"https://jobs.example/{job['company'].lower()}"


def match(job: dict, k: int) -> dict:
    """A job as Bridge.matches and Bridge.up_next name it (window/src/bridge.ts, Match)."""
    return {"id": str(k + 1), "url": link(job), "company": job["company"], "title": job["title"],
            "page": f"/jobs/{k + 1}", "auto_apply": True, "match": job["match"], "location": job["at"],
            "location_label": job["at"], "work_style": "remote" if job["at"] == "Remote" else "onsite",
            "job_type": "internship", "experience_level": "student", "company_domain": job["domain"],
            "logo_url": None, "highlights": None}


def tile(job: dict, k: int, **status) -> dict:
    """A form on the board (window/src/apply.ts, Shown): one filling, one with a question, one ready to submit."""
    return {"id": k, "company": job["company"], "role": job["title"], "posting_url": link(job), "link": link(job),
            "company_domain": job["domain"], "system": "Greenhouse", "since": time.time() - 60 * (k + 2), **status}


STATE = {
    "tiles": [
        tile(JOBS[0], 0, tone="filling", asked=24, filled=15, doing="Filling in your work history"),
        tile(JOBS[1], 1, tone="needs", kind="missing fact"),
        tile(JOBS[2], 2, tone="ready"),
    ],
    "items": [],
    "run": {"mode": "rehearsal", "queued": 1, "open_forms": 4,
            "waiting": [{"link": link(job), "company": job["company"], "title": job["title"]} for job in JOBS[3:]]},
}
ANSWERS = {
    "queue": [{"url": link(job), "company": job["company"], "title": job["title"]} for job in JOBS],
    "up_next": [dict(match(job, k), added_at="2026-12-20T15:00:00Z", open=True, resume=None)
                for k, job in enumerate(JOBS)],
    "applied": [],
    "matches": {"jobs": [match(job, k) for k, job in enumerate(JOBS)], "more": False, "empty_bank": False},
    "usage": {"used": 21000, "cap": 80000, "resets_at": "2026-12-22T05:00:00Z"},
    "status": {"running": True, "said": ""},
    "account": {"name": "Alex Morgan", "email": "alex@example.edu", "signed_in": True},
    "photo": None,  # the account chip's initials
    "notifications": [], "saved_filters": [], "stages": [], "todos": [],
}

# What title_bar.PAGE tells the page on a Mac: the header's height, where the page may start, and that the three
# window buttons are on screen; then the buttons themselves, drawn where macOS puts them.
LIGHTS = """<script>
document.documentElement.style.setProperty('--bar', '52px');
document.documentElement.style.setProperty('--lights', '84px');
document.documentElement.toggleAttribute('data-lights', true);
addEventListener('DOMContentLoaded', () => {
  const lights = document.createElement('div');
  lights.style.cssText = 'position:fixed;top:24px;left:14px;display:flex;gap:8px;z-index:99';
  for (const color of ['#ff5f57', '#febc2e', '#28c840']) {
    const light = document.createElement('span');
    light.style.cssText = `width:12px;height:12px;border-radius:50%;background:${color};` +
      'box-shadow:inset 0 0 0 0.5px rgba(0,0,0,0.12)';
    lights.append(light);
  }
  document.body.append(lights);
});
</script>"""
PYWEBVIEW = """window.pywebview = {api: new Proxy({}, {get: (_, name) => (...args) => window.__bridge(name, args)})};
dispatchEvent(new Event('pywebviewready'));"""
TO_WEBP = """async ([png, side, quality]) => {
  const picture = new Image();
  picture.src = 'data:image/png;base64,' + png;
  await picture.decode();
  const canvas = document.createElement('canvas');
  canvas.width = side ? side : picture.width;
  canvas.height = side ? side : picture.height;
  canvas.getContext('2d').drawImage(picture, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL('image/webp', quality).split(',')[1];
}"""


def bridge(name: str, args: list) -> object:
    """Bridge's methods as the page calls them: /state through request, every other answer from ANSWERS."""
    if name == "request":
        path = args[1]
        if path.startswith("/state"):
            return {"status": 200, "type": "application/json", "base64": False, "body": json.dumps(STATE)}
        return {"status": 204, "type": "text/plain", "base64": False, "body": ""}
    if name == "frames":
        time.sleep(1)  # no tile is live: the page asks again
        return []
    return ANSWERS.get(name, {})  # photo's None stays None: the chip shows initials


def webp(page, png: bytes, side: int | None = None) -> bytes:
    return base64.b64decode(page.evaluate(TO_WEBP, [base64.b64encode(png).decode(), side, QUALITY]))


def main() -> None:
    token = "<script>window.APPLY_TOKEN = 'picture'; window.REPORT_CATEGORIES = [];</script>"
    html = app_window._before_scripts(app_window.STUDENT_PAGE.read_text(encoding="utf-8"),
                                      LIGHTS + app_window.SHIM + token)
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=2)
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.expose_function("__bridge", bridge)
        page.set_content(html, wait_until="domcontentloaded")
        page.evaluate(PYWEBVIEW)
        page.get_by_role("navigation", name="WorkIt").get_by_role("link", name="Auto Apply").first.click(timeout=10000)
        page.get_by_text("Ready to Submit").wait_for(timeout=10000)
        page.wait_for_load_state("networkidle")  # the logos
        page.wait_for_timeout(800)
        if errors:
            raise SystemExit(f"The page failed: {errors[0]}")
        window = page.screenshot(animations="disabled")
        (OUT / "workit-for-mac.webp").write_bytes(webp(page, window))
        (OUT / "app-icon.webp").write_bytes(webp(page, ICON.read_bytes(), 256))
        browser.close()
    for name in ("workit-for-mac.webp", "app-icon.webp"):
        print(f"{OUT / name}: {(OUT / name).stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
