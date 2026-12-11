"""
The trim of Tectonic's cache (scripts/fetch_tectonic.py, KAN-1061): the
bundle's index and font map cut to the files the cache holds, which every
compile reads whole, and put back whole before a warm-up. On a made-up
cache, so it needs no Tectonic and no network; the render tests compile on
the trimmed cache itself (CI runs the script first).
"""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_tectonic.py"
_spec = importlib.util.spec_from_file_location("fetch_tectonic", SCRIPT)
fetch_tectonic = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fetch_tectonic)

INDEX = """SVNREV 512 6
GITHASH 1536 41
article.cls 2560 100
book.cls 2660 100
cmsy10.pfb 2760 50
my file.sty 2810 40
pdftex.map 2850 400
"""

FONT_MAP = """% a comment

cmsy10 CMSY10 <cmsy10.pfb
cmmi10 CMMI10 <cmmi10-not-held.pfb
ptmr8r Times-Roman "TeXBase1Encoding ReEncodeFont" <[8r.enc <utmr8a.pfb
phvr8r Helvetica
"""


def _cache(tmp_path: Path) -> Path:
    data = tmp_path / "bundles" / "data"
    files = data / "abc123"
    files.mkdir(parents=True)
    for name in ("article.cls", "cmsy10.pfb", "cmmi10.tfm", "8r.enc", "my file.sty"):
        (files / name).write_text("held")
    (files / "pdftex.map").write_text(FONT_MAP, encoding="latin-1")
    (data / "abc123.index").write_text(INDEX, encoding="utf-8")
    return tmp_path


def test_the_index_keeps_only_the_files_the_cache_holds(tmp_path):
    cache = _cache(tmp_path)
    fetch_tectonic.trim(cache)
    index = (cache / "bundles/data/abc123.index").read_text(encoding="utf-8")
    assert index == (
        "SVNREV 512 6\nGITHASH 1536 41\narticle.cls 2560 100\ncmsy10.pfb 2760 50\n"
        "my file.sty 2810 40\npdftex.map 2850 400\n"
    )


def test_the_font_map_keeps_a_font_whose_tfm_or_file_the_cache_holds(tmp_path):
    cache = _cache(tmp_path)
    fetch_tectonic.trim(cache)
    font_map = (cache / "bundles/data/abc123/pdftex.map").read_text(encoding="latin-1")
    # cmsy10 by its .pfb, cmmi10 by its .tfm, ptmr8r by its encoding; the
    # comment, the blank line and a font with no held file go
    assert font_map == (
        "cmsy10 CMSY10 <cmsy10.pfb\n"
        "cmmi10 CMMI10 <cmmi10-not-held.pfb\n"
        'ptmr8r Times-Roman "TeXBase1Encoding ReEncodeFont" <[8r.enc <utmr8a.pfb\n'
    )


def test_trimming_twice_changes_nothing(tmp_path):
    cache = _cache(tmp_path)
    fetch_tectonic.trim(cache)
    once = [p.read_bytes() for p in sorted(cache.rglob("*")) if p.is_file()]
    fetch_tectonic.trim(cache)
    assert [p.read_bytes() for p in sorted(cache.rglob("*")) if p.is_file()] == once


def test_untrim_deletes_the_index_and_map_for_a_warm_up_to_fetch_whole(tmp_path):
    # An online compile downloads both again (checked against Tectonic
    # 0.17.0, 2026-12-11); a trimmed index would hide any new file
    cache = _cache(tmp_path)
    fetch_tectonic.trim(cache)
    fetch_tectonic.untrim(cache)
    assert not (cache / "bundles/data/abc123.index").exists()
    assert not (cache / "bundles/data/abc123/pdftex.map").exists()
    assert (cache / "bundles/data/abc123/article.cls").read_text() == "held"


def test_lines_end_in_a_bare_newline(tmp_path):
    # Windows' text mode would write "\r\n"
    cache = _cache(tmp_path)
    fetch_tectonic.trim(cache)
    assert b"\r" not in (cache / "bundles/data/abc123.index").read_bytes()
