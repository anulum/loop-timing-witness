# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — repository-level contract tests

"""Repository-level contract tests: the scaffold stays complete, pinned and truthful."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
from typing import TYPE_CHECKING, Any, Final

import pytest

from check_commit_trailers import SUPERLATIVE
from check_dependency_licences import locked_pins
from check_provenance_headers import BRAND_ASSET_DIGESTS, EXEMPT_PATHS
from conftest import REPOSITORY_ROOT
from loop_timing_witness.host_profile import scaled
from manifest_io import load_json_object, sha256_of_file
from preflight import ACTIONLINT_MODULE, GITLEAKS_MODULE, TYPOS_VERSION
from repository_files import candidate_files

if TYPE_CHECKING:
    from pathlib import Path

REQUIRED_FILES = (
    ".editorconfig",
    ".gitattributes",
    ".github/CODEOWNERS",
    ".github/FUNDING.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/actionlint.yaml",
    ".github/dependabot.yml",
    ".github/pull_request_template.md",
    ".github/workflow-inventory.json",
    ".github/workflows/ci.yml",
    ".github/workflows/codeql.yml",
    ".github/workflows/controller-fuzz.yml",
    ".github/workflows/docs.yml",
    ".github/workflows/pre-commit.yml",
    ".github/workflows/sbom.yml",
    ".github/workflows/scorecard.yml",
    ".github/workflows/security-audit.yml",
    ".github/workflows/reusable-security-audit.yml",
    ".github/zizmor.yml",
    ".gitignore",
    ".pre-commit-config.yaml",
    ".zenodo.json",
    "ARCHITECTURE.md",
    "CHANGELOG.md",
    "CITATION.cff",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "CONTRIBUTORS.md",
    "GOVERNANCE.md",
    "LICENSE",
    "LICENSES/AGPL-3.0-or-later.txt",
    "Makefile",
    "NOTICE.md",
    "README.md",
    "REUSE.toml",
    "ROADMAP.md",
    "SECURITY.md",
    "SUPPORT.md",
    "VALIDATION.md",
    "capability-inventory.json",
    "development-dependency-licences.json",
    "docs/ARCHITECTURE.md",
    "docs/MEASUREMENT_PROTOCOL.md",
    "docs/THREAT_MODEL.md",
    "docs/adr/0001-repository-boundary.md",
    "measurement-domain.json",
    "measurement-domain.schema.json",
    "papers/README.md",
    "papers/submissions/README.md",
    "pyproject.toml",
    "requirements-dev.in",
    "requirements-dev.txt",
    "tools/preflight.py",
)
FORBIDDEN_PATHS = (
    ".coordination",
    ".env",
    "04_ARCANE_SAPIENCE",
    "AGENTS.md",
    "ARCHIVE",
    "BACKUP",
)
UNEARNED_BADGE_MARKERS = ("api.reuse.software/badge/",)
WORKFLOWS = REPOSITORY_ROOT / ".github" / "workflows"


def publishable_text(relative: str) -> str:
    """Read one publishable repository file as text.

    Parameters
    ----------
    relative
        Path relative to the repository root.

    Returns
    -------
    str
        File content.
    """
    return (REPOSITORY_ROOT / relative).read_text(encoding="utf-8")


@pytest.mark.parametrize("relative", REQUIRED_FILES)
def test_required_file_exists_with_content(relative: str) -> None:
    """Every Tier-0 surface exists as a non-empty, repository-owned regular file."""
    path = REPOSITORY_ROOT / relative
    assert path.is_file(), relative
    assert not path.is_symlink(), relative
    assert path.stat().st_size > 0, relative


@pytest.mark.parametrize("relative", FORBIDDEN_PATHS)
def test_forbidden_path_is_absent(relative: str) -> None:
    """Agent state, backups, archives and environment files never exist in the repository."""
    assert not (REPOSITORY_ROOT / relative).exists(), relative


# A path of the host that made a file, or a name of the private tree beside the repository.
# The patterns are written so that this file does not match them itself.
LOCATION_PATTERNS: Final = (
    re.compile(rb"/(?:home|media|mnt|Users)/[A-Za-z0-9._-]+"),
    re.compile(b"aaa_God_of_the_Math" + b"_Collection"),
    re.compile(rb"[.]coordination/"),
)
# Each exception names one file and the exact text it may hold, with its reason.
LOCATION_EXCEPTIONS: Final = {
    # The container image's own user, not a workstation.
    ("container/Dockerfile", b"/home/" + b"ubuntu"),
    # The ignore rule that keeps the private tree out.
    (".gitignore", b".coordination/"),
    # This file's check of that ignore rule.
    ("tests/test_repository_contract.py", b".coordination/"),
    # The site test's refusal of workstation paths in rendered pages.
    ("tests/test_build_docs_site.py", b"/media/" + b"anulum"),
    ("tests/test_build_docs_site.py", b"/home/" + b"anulum"),
}


def test_publishable_files_name_no_host_path_or_private_tree() -> None:
    """No publishable file holds a path of the host that made it or a name of the private tree.

    Records and generated files name what they ran relative to the repository, so the public
    tree states no workstation layout. Only the listed exceptions, each with its reason, hold
    such text, and only as refusals or as the container's own home.
    """
    found = {
        (relative, match.group(0))
        for relative in candidate_files(REPOSITORY_ROOT)
        for pattern in LOCATION_PATTERNS
        for match in pattern.finditer((REPOSITORY_ROOT / relative).read_bytes())
    }
    unexpected = sorted(found - LOCATION_EXCEPTIONS)
    assert not unexpected, unexpected
    stale = sorted(LOCATION_EXCEPTIONS - found)
    assert not stale, f"exceptions no longer matching their file: {stale}"


def test_ignore_rules_keep_private_and_backup_trees_out() -> None:
    """The ignore file keeps private, backup and native build trees out, without re-includes."""
    lines = {line.strip() for line in publishable_text(".gitignore").splitlines()}
    for required in (
        "/BACKUP/",
        "/ARCHIVE/",
        "/.coordination/",
        "/04_ARCANE_SAPIENCE/",
        "docs/internal/",
        "docs/internal/**",
        ".venv/",
        "/controllers/rust/target/",
        "/analysis/rust/target/",
    ):
        assert required in lines, required
    assert not [line for line in lines if line.startswith("!")]


def test_public_surfaces_carry_no_unearned_evidence_claims() -> None:
    """Published software metadata stays aligned without unearned hardware or DOI claims."""
    readme = publishable_text("README.md")
    for marker in UNEARNED_BADGE_MARKERS:
        assert marker not in readme, marker
    changelog = publishable_text("CHANGELOG.md")
    zenodo = _check_release_metadata(readme, changelog)
    _check_badges(readme, zenodo["doi"])


CRATES: Final = {
    "witness-analysis": "analysis/rust",
    "witness-controller": "controllers/rust",
    "witness-amp-rust-kernel": "runtime/bare_metal/rust_kernel",
}
"""Every Rust package of the repository and its directory."""


def _check_version_parity(version: str) -> None:
    """Require the Python package version in every crate manifest and every lock file entry.

    Each crate declares the release version even when its registry is not updated, and each
    lock file records that version for every repository crate it holds, so a release cannot
    leave one declaration behind.

    Parameters
    ----------
    version
        The Python package version.
    """
    for name, directory in CRATES.items():
        package = tomllib.loads(publishable_text(f"{directory}/Cargo.toml"))["package"]
        assert (package["name"], package["version"]) == (name, version), directory
        locked = tomllib.loads(publishable_text(f"{directory}/Cargo.lock"))["package"]
        for entry in locked:
            if entry["name"] in CRATES:
                assert entry["version"] == version, (directory, entry["name"])
        assert any(entry["name"] == name for entry in locked), directory
    assert f"The source tree's version is `{version}`." in publishable_text("README.md")
    publication = publishable_text(".github/workflows/publish-rust.yml")
    assert set(re.findall(r"witness-controller-([0-9.]+)\.crate", publication)) == {version}


def _check_release_metadata(readme: str, changelog: str) -> dict[str, Any]:
    """Require one version, release date and DOI across the package, crate and citation.

    Parameters
    ----------
    readme
        Published README text.
    changelog
        Published changelog text.

    Returns
    -------
    dict[str, Any]
        Zenodo metadata.
    """
    version = tomllib.loads(publishable_text("pyproject.toml"))["project"]["version"]
    _check_version_parity(version)
    headings = re.findall(r"^## \[(.+?)\]", changelog, flags=re.MULTILINE)
    assert headings[:2] == ["Unreleased", version]
    releases = [tuple(map(int, heading.split("."))) for heading in headings[1:]]
    assert releases == sorted(set(releases), reverse=True)
    citation = publishable_text("CITATION.cff")
    zenodo = load_json_object(REPOSITORY_ROOT / ".zenodo.json")
    assert re.findall(r"^version: (.+)$", citation, flags=re.MULTILINE) == [version]
    released = re.findall(r"^date-released: (.+)$", citation, flags=re.MULTILINE)
    assert released == [zenodo["publication_date"]]
    assert f"## [{version}] - {released[0]}" in changelog
    assert zenodo["version"] == version
    assert re.findall(r"^doi: (.+)$", citation, flags=re.MULTILINE) == [zenodo["doi"]]
    assert re.fullmatch(r"10\.5281/zenodo\.\d+", zenodo["doi"])
    assert f"https://doi.org/{zenodo['doi']}" in readme
    assert "is published on\nZenodo and binds source commit" in readme
    assert "`1d12e0342d5320f62182fef41709773f3c555b50`" in readme
    assert "https://github.com/anulum/loop-timing-witness/releases/tag/v0.1.0" in readme
    assert "No registry release" not in citation
    assert f"| `{version}` | yes" in publishable_text("SECURITY.md")
    return zenodo


def _check_badges(readme: str, doi: str) -> None:
    """Require the README badges, their targets and their image sources.

    Parameters
    ----------
    readme
        Published README text.
    doi
        Zenodo DOI of the release.
    """
    badges = re.findall(r"\[!\[([^]]+)\]\(([^)]+)\)\]\(([^)]+)\)", readme)
    assert [(label, target) for label, _, target in badges] == [
        ("Sponsor", "https://github.com/sponsors/anulum"),
        ("PyPI", "https://pypi.org/project/loop-timing-witness/"),
        ("crates.io", "https://crates.io/crates/witness-controller"),
        ("DOI", f"https://doi.org/{doi}"),
        ("CI", "https://github.com/anulum/loop-timing-witness/actions/workflows/ci.yml"),
        ("Docs", "https://anulum.github.io/loop-timing-witness/"),
        ("CodeQL", "https://github.com/anulum/loop-timing-witness/actions/workflows/codeql.yml"),
        (
            "Pre-commit",
            "https://github.com/anulum/loop-timing-witness/actions/workflows/pre-commit.yml",
        ),
        ("License", "https://github.com/anulum/loop-timing-witness/blob/main/LICENSE"),
        (
            "Typed Python",
            "https://github.com/anulum/loop-timing-witness/blob/main/src/loop_timing_witness/py.typed",
        ),
        ("Codecov", "https://app.codecov.io/github/anulum/loop-timing-witness"),
        (
            "OpenSSF Scorecard",
            "https://scorecard.dev/viewer/?uri=github.com/anulum/loop-timing-witness",
        ),
        ("OpenSSF Best Practices", "https://www.bestpractices.dev/projects/15127"),
    ]
    assert "https://img.shields.io/pypi/v/loop-timing-witness.svg" in readme
    assert "https://img.shields.io/crates/v/witness-controller.svg" in readme
    assert f"https://zenodo.org/badge/doi/{doi.replace('/', '%2F')}.svg" in readme
    assert (
        "https://api.scorecard.dev/projects/github.com/anulum/loop-timing-witness/badge" in readme
    )
    # Record 15127 earned the passing level on 2026-11-20; the badge shows its current level.
    assert "https://www.bestpractices.dev/projects/15127/badge" in readme


def test_manifest_and_inventory_state_architecture_only() -> None:
    """The manifest and its generated inventory agree on an empty, unmeasured state."""
    manifest = load_json_object(REPOSITORY_ROOT / "measurement-domain.json")
    inventory = load_json_object(REPOSITORY_ROOT / "capability-inventory.json")
    assert manifest["evidence_maturity"] == inventory["evidence_maturity"] == "architecture_only"
    assert (
        manifest["capabilities"]
        == manifest["claims"]
        == inventory["capabilities"]
        == inventory["claims"]
        == []
    )
    assert manifest["target_platform"]["verified_on_hardware"] is False
    assert manifest["design_contracts"]["status"] == "planned"
    assert inventory["source"]["manifest_sha256"] == sha256_of_file(
        REPOSITORY_ROOT / "measurement-domain.json"
    )


def test_lock_contains_every_top_level_requirement_with_hashes() -> None:
    """Each top-level pin appears identically in the lock, and every lock entry is hashed."""
    top_level = locked_pins(publishable_text("requirements-dev.in"))
    lock_text = publishable_text("requirements-dev.txt")
    pins = locked_pins(lock_text)
    assert {name: pins.get(name) for name in top_level} == top_level
    entries = re.split(r"^(?=[A-Za-z0-9][A-Za-z0-9._-]*==)", lock_text, flags=re.MULTILINE)[1:]
    assert len(entries) == len(pins)
    assert all("--hash=sha256:" in entry for entry in entries)


def test_workflows_share_one_exact_toolchain_matching_the_local_pins() -> None:
    """Python, Go and Go-built tool versions agree across workflows and the preflight runner."""
    texts = {
        path.name: path.read_text(encoding="utf-8") for path in sorted(WORKFLOWS.glob("*.yml"))
    }
    python_versions = {
        version
        for text in texts.values()
        for version in re.findall(r'python-version: "([^"]+)"', text)
    }
    go_versions = {
        version for text in texts.values() for version in re.findall(r'go-version: "([^"]+)"', text)
    }
    assert python_versions == {"3.15.2"}
    assert go_versions == {"1.27.4"}
    installs = {
        install for text in texts.values() for install in re.findall(r"\bgo install (\S+)", text)
    }
    assert installs == {
        f"github.com/rhysd/actionlint/cmd/actionlint@{ACTIONLINT_MODULE[1]}",
        f"{GITLEAKS_MODULE[0]}@{GITLEAKS_MODULE[1]}",
    }
    pins = locked_pins(publishable_text("requirements-dev.txt"))
    assert f"typos-cli {pins['typos']}" == TYPOS_VERSION
    pre_commit = publishable_text(".pre-commit-config.yaml")
    assert f"# frozen: {GITLEAKS_MODULE[1]}" in pre_commit
    assert f"# frozen: v{pins['typos']}" in pre_commit
    assert f"# frozen: v{pins['reuse']}" in pre_commit


def test_pre_commit_hook_repositories_are_commit_pinned() -> None:
    """Every upstream hook repository is pinned to a 40-hexadecimal commit with its tag recorded."""
    revisions = re.findall(
        r"^\s+rev: (\S+)(.*)$", publishable_text(".pre-commit-config.yaml"), flags=re.MULTILINE
    )
    assert len(revisions) == 4
    for revision, comment in revisions:
        assert re.fullmatch(r"[0-9a-f]{40}", revision), revision
        assert re.fullmatch(r" # frozen: v\d+\.\d+\.\d+", comment), comment


def test_funding_metadata_is_the_ecosystem_payload() -> None:
    """The sponsorship file lists exactly the approved destinations in order."""
    lines = [
        line
        for line in publishable_text(".github/FUNDING.yml").splitlines()
        if line and not line.startswith("#")
    ]
    assert lines == [
        "github: anulum",
        "buy_me_a_coffee: anulum",
        "custom:",
        '  - "https://buy.stripe.com/4gM00kbiMdjAberaYz5J601"',
        '  - "https://www.paypal.com/donate?hosted_button_id=4X5F6DNT934HY"',
        '  - "https://go.twint.ch/1/e/tw?tw=acq.lJTAypb8SL2s8vPg7fL0ubi2C220ajOH0BEQn1aKfEJIiIakLpt8jlEv8XdQ9tCp."',
        '  - "https://anulum.li/contact.html"',
    ]


def test_publishable_text_uses_no_self_applied_quality_terms() -> None:
    """Outward wording stays factual; only the guard that bans the terms and its test name them."""
    exempt = {
        *BRAND_ASSET_DIGESTS,
        *EXEMPT_PATHS,
        "tools/check_commit_trailers.py",
        "tests/test_check_commit_trailers.py",
        "docs/assets/loop-timing-witness.webp",
    }
    offenders = {}
    for relative in candidate_files(REPOSITORY_ROOT):
        if (
            relative in exempt
            or relative.startswith("LICENSE")
            or relative == "requirements-dev.txt"
            or relative.endswith(".pdf")
        ):
            continue
        found = sorted(
            {match.group(0).lower() for match in SUPERLATIVE.finditer(publishable_text(relative))}
        )
        if found:
            offenders[relative] = found
    assert offenders == {}


def test_licence_record_lists_the_lock_files_and_json_is_reuse_annotated() -> None:
    """The licence record names both locks; every JSON document is annotated in REUSE.toml."""
    record = json.loads(publishable_text("development-dependency-licences.json"))
    assert record["lock_files"] == ["requirements-build.txt", "requirements-dev.txt"]
    reuse = tomllib.loads(publishable_text("REUSE.toml"))
    patterns = [_reuse_pattern(item) for entry in reuse["annotations"] for item in entry["path"]]
    json_files = [name for name in candidate_files(REPOSITORY_ROOT) if name.endswith(".json")]
    assert json_files
    for name in json_files:
        assert any(pattern.fullmatch(name) for pattern in patterns), name


def _reuse_pattern(path: str) -> re.Pattern[str]:
    """Translate a REUSE annotation path, where only ``**`` crosses directories.

    Parameters
    ----------
    path
        Literal path or glob from ``REUSE.toml``.

    Returns
    -------
    re.Pattern[str]
        Expression matching the same repository paths.
    """
    parts = (re.escape(part).replace(r"\*", "[^/]*") for part in path.split("**"))
    return re.compile(".*".join(parts))


def test_reuse_globs_follow_the_specification() -> None:
    """A single star stays inside one directory and a double star crosses them."""
    assert _reuse_pattern("data/*.json").fullmatch("data/a.json")
    assert not _reuse_pattern("data/*.json").fullmatch("data/deep/a.json")
    assert _reuse_pattern("data/**.json").fullmatch("data/deep/a.json")
    assert not _reuse_pattern("data/a.json").fullmatch("data/ab.json")


def test_public_wording_guard_rejects_an_actual_bad_readme(tmp_path: Path) -> None:
    """Exercise the normal public test on an isolated Git copy with a rejected claim."""
    root = tmp_path / "repository-contract-control"
    root.mkdir()
    for relative in candidate_files(REPOSITORY_ROOT):
        source = REPOSITORY_ROOT / relative
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        assert (
            hashlib.sha256(source.read_bytes()).digest()
            == hashlib.sha256(target.read_bytes()).digest()
        )
    subprocess.run(["git", "init", "--quiet", str(root)], check=True)
    readme = root / "README.md"
    readme.write_bytes(readme.read_bytes() + b"\n" + b"ground" + b"breaking" + b"\n")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-vv",
            "tests/test_repository_contract.py",
            "-k",
            "test_publishable_text_uses_no_self_applied_quality_terms",
            "--no-cov",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=scaled(30),
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "AssertionError" in result.stdout
    assert "README.md" in result.stdout
    assert "1 failed" in result.stdout
    assert "UnicodeDecodeError" not in result.stdout
