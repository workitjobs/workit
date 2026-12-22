"""The Linux packages' staging folder (KAN-1098, KAN-1099): what goes in, and what is refused. The packages themselves are built,
installed, upgraded and removed in containers (packaging/test_packages.sh, linux-packages.yml)."""

import importlib.util
import re
from pathlib import Path

import pytest
import stand_in_tarball

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
spec = importlib.util.spec_from_file_location("build_packages", PACKAGING / "build_packages.py")
packages = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packages)

SITE = "https://example.org/linux"


@pytest.fixture
def key(tmp_path):
    path = tmp_path / "key.asc"
    path.write_text("-----BEGIN PGP PUBLIC KEY BLOCK-----\n")
    return path


def staged(tmp_path, key, **kind):
    into = tmp_path / "staged"
    into.mkdir()
    return into, packages.stage(stand_in_tarball.make("1.2.0", tmp_path, **kind), key, SITE, into)


def test_every_file_the_packages_name_is_staged(tmp_path, key):
    into, version = staged(tmp_path, key)
    assert version == "1.2.0"
    config = (PACKAGING / "nfpm.yaml").read_text()
    sources = re.findall(r"- src: ([^/\n].*)", config) + re.findall(r"post(?:install|remove): (.*)", config)
    assert len(sources) >= 7
    assert [source for source in sources if not (into / source).exists()] == []


def test_the_source_names_the_channels_repository_and_its_own_key(tmp_path, key):
    into, _ = staged(tmp_path, key)
    source = (into / "workit-auto-apply.sources").read_text()
    assert f"URIs: {SITE}/deb\n" in source
    keyring = re.search(r"Signed-By: (.*)", source)[1]
    assert f"dst: {keyring}\n" in (PACKAGING / "nfpm.yaml").read_text()
    assert "$source" in (into / "postinst").read_text()  # the scripts' own variables stay


def test_dnf_checks_the_packages_and_the_repository_with_the_shipped_key(tmp_path, key):
    into, _ = staged(tmp_path, key)
    source = (into / "workit-auto-apply.repo").read_text().splitlines()
    assert {f"baseurl={SITE}/rpm", "gpgcheck=1", "repo_gpgcheck=1"} <= set(source)
    keyring = next(line for line in source if line.startswith("gpgkey=")).removeprefix("gpgkey=file://")
    assert f"dst: {keyring}\n" in (PACKAGING / "nfpm.yaml").read_text()


def test_staging_never_shares_a_site_with_production():
    assert len(set(packages.REPOSITORIES.values())) == len(packages.REPOSITORIES)


@pytest.mark.parametrize("kind, said", [
    ({"leave_out": "VERSION"}, "VERSION"),
    ({"leave_out": "share/applications/workit-auto-apply.desktop"}, "desktop"),
    ({"says": "1.3.0"}, "VERSION says 1.3.0"),
])
def test_a_tarball_of_another_shape_is_refused(tmp_path, key, kind, said):
    with pytest.raises(SystemExit, match=re.escape(said)):
        staged(tmp_path, key, **kind)


@pytest.mark.parametrize("text", ["", "-----BEGIN PGP PRIVATE KEY BLOCK-----\n"])
def test_only_a_public_key_goes_in_a_package(tmp_path, key, text):
    key.write_text(text)
    with pytest.raises(SystemExit, match="public key"):
        staged(tmp_path, key)


def test_no_package_builds_before_the_channels_key_is_made(tmp_path):
    with pytest.raises(SystemExit, match="isn't made yet"):
        staged(tmp_path, tmp_path / "production.asc")
