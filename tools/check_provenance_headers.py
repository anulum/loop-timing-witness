# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — provenance header and rendered-Markdown guard

"""Fail closed when a repository file lacks the seven-line provenance header.

The candidate set is every tracked file plus every untracked file that Git
does not ignore, so a new file is checked before it is staged. Each file type
has exactly one rule:

- hash-comment files (Python, TOML, YAML, requirements, citation metadata,
  Makefile, Dockerfile, included Make recipes, assembly, shell, Tcl, Libero pin
  constraints and Git/editor configuration)
  start with the seven header lines,
  each prefixed by ``# ``; Python and shell files may carry a shebang line first;
  Cargo.lock carries Cargo's exact two-line generated preamble before the header;
- C, C++, Rust, device-tree source and SystemVerilog files start with the same seven
  lines prefixed by ``// ``;
- Linker scripts use a C block comment, with each following line prefixed by `` * ``;
- Markdown files start with an HTML comment that holds the seven lines, so the
  rendered page starts with content and never shows a code-style header;
- the owner's marks and the README header image are registered by digest, and the record
  beside each names the licence of the marks;
- JSON and PDF bodies and full licence texts use ``REUSE.toml`` metadata.
  JSON attribution sidecars carry the seven ownership lines and both standard
  copyright records without altering the JSON body.

The end year of a header is any year from 2026 to the current one in UTC, the same
in both of its lines and in the copyright records of a sidecar.

A file type without a rule is itself a finding: the guard never skips a file
it does not understand.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Final

from repository_files import candidate_files

FIRST_END_YEAR: Final = 2026
HEADER_COUNT: Final = 6
TITLE_PREFIX: Final = "Loop Timing Witness — "
HASH_COMMENT_SUFFIXES: Final = frozenset(
    {
        ".cff",
        ".in",
        ".lock",
        ".mk",
        ".pdc",
        ".S",
        ".py",
        ".sh",
        ".tcl",
        ".toml",
        ".txt",
        ".yaml",
        ".yml",
        ".ys",
    }
)
HASH_COMMENT_NAMES: Final = frozenset(
    {
        ".clang-format",
        ".editorconfig",
        ".gitattributes",
        ".gitignore",
        "CODEOWNERS",
        "Dockerfile",
        "Doxyfile",
        "Makefile",
        "py.typed",
    }
)
SLASH_COMMENT_SUFFIXES: Final = frozenset({".c", ".cpp", ".dts", ".h", ".rs", ".sv", ".svh"})
BRAND_ASSET_DIGESTS: Final = {
    "docs/assets/anulum_logo.png": (
        "fe4b3b24226e87045d4aac09284f30ee8a83bd95f9af0509272a063e284067d3"
    ),
    "docs/assets/anulum_logo_company.jpg": (
        "9da6307f95e6873a8cfd832711198585f3c941643ba34e294ecdee75c969ac98"
    ),
    "docs/assets/brand/PROTOSCIENCE.svg": (
        "4e9ce3e8daad06abfd40adaacf6cc1eb0fb9d5de54ce870f6811716f6cba4763"
    ),
    "docs/assets/brand/PROTOSCIENCE_transparent.png": (
        "fecb8c1947c3a766bd444aea120eef3fd86e28d9244943f843d935b727df1e79"
    ),
    "docs/assets/brand/SC-NCS_emblem_black.svg": (
        "c48710c41eb3fd6fb08349c24a24676edd172063aab7076d8f10c8bbd054c2cc"
    ),
    "docs/assets/brand/SC-NCS_emblem_black_2048.png": (
        "3e9978684ebab1cd80a0b28b5d4eb9d13bbd3a4f8998de94b56ef843fbf6109c"
    ),
    "docs/assets/brand/SC-NCS_emblem_white.svg": (
        "2d27586071c1d5047c043f19a30382fbb321f02fd139633dd148e6ae88ea6c5b"
    ),
    "docs/assets/brand/SC-NCS_emblem_white_2048.png": (
        "4ec44bd133ef2e04ab6e4e86e0bc60e04336b95233d551c9380fbc322f856cb1"
    ),
    "docs/assets/brand/SC-NCS_logo_with_title_black.svg": (
        "d09b6ddb592d9462c6fdaf67635b913169d75c8fe6c29fd930ea481bf1414649"
    ),
    "docs/assets/brand/SC-NCS_logo_with_title_black_2048.png": (
        "5191d3383e90a7407dbb60377ab1676306787f286edfdb6496aee2f277ab465f"
    ),
    "docs/assets/brand/SC-NCS_logo_with_title_white.svg": (
        "2a99fdebd4631f83e995414e29feddf5e5c16321fd69ae68af7b365c74ad7754"
    ),
    "docs/assets/brand/SC-NCS_logo_with_title_white_2048.png": (
        "fc7625cbe562c78eb172cc018389ff0775ae0bbc5b150c2354b6a990b929526e"
    ),
    "docs/assets/brand/anulum_aaa.svg": (
        "350b0de8ade43bc49fcc36a3970f9fc6bbcc0e4f263f379d660f88e31cb30115"
    ),
    "docs/assets/brand/anulum_aaa_transparent.png": (
        "2efb1126ed18f5999da8efc4863fd1acc56fe5cdebf809d398887066e7ad39fd"
    ),
    "docs/assets/fortis_studio_logo.jpg": (
        "2ca030309b1c4a8dafcf0cf9de57d2b44fa6ff7725aa915ddb1bdd4718dc9b06"
    ),
    "docs/assets/loop-timing-witness_header.png": (
        "55f60bf9daa0adc6c5e5a2d96273fba9683e3b23a30d3a26b3a743c1a7c519d9"
    ),
    "docs/assets/protoscience_logo.png": (
        "70d26adee2006e47e0596489b57f6448b753c524e3da38a1aff319ca4627b8d2"
    ),
}
HEADER_IMAGE: Final = "docs/assets/loop-timing-witness_header.png"
MARK_LICENCE: Final = "LicenseRef-Owner-Supplied-Emblem"
EXEMPT_SUFFIXES: Final = frozenset({".json", ".pdf"})
EXEMPT_PATHS: Final = frozenset(
    {
        "LICENSE",
        "controllers/rust/LICENSE",
        "analysis/rust/LICENSE",
        "docs/assets/loop-timing-witness.webp",
        "fuzz/corpus/zero.bin",
        "fuzz/corpus/extremes-reset.bin",
        "fuzz/corpus/invalid-coefficients.bin",
    }
)
EXEMPT_DIRECTORIES: Final = frozenset({"LICENSES"})


# The expected header text below is data, not this file's licence statement;
# the REUSE markers keep the licensing tool from reading it as one.
# REUSE-IgnoreStart
def header_lines(year: int) -> tuple[str, ...]:
    """Return the six fixed header lines.

    Parameters
    ----------
    year
        End year of the concepts and code lines.

    Returns
    -------
    tuple[str, ...]
        Header lines without a comment prefix.
    """
    return (
        "SPDX-License-Identifier: AGPL-3.0-or-later",
        "Commercial license available",
        f"© Concepts 1996–{year} Miroslav Šotek. All rights reserved.",
        f"© Code 2020–{year} Miroslav Šotek. All rights reserved.",
        "ORCID: 0009-0009-3560-0851",
        "Contact: www.anulum.li | protoscience@anulum.li",
    )


# REUSE-IgnoreEnd


def _header_year(lines: list[str], years: range) -> int | None:
    """Find the end year of a header without a comment prefix.

    Parameters
    ----------
    lines
        File lines that start with the header.
    years
        Accepted end years.

    Returns
    -------
    int or None
        End year of both lines, or ``None`` when no accepted header is there.
    """
    return next((year for year in years if tuple(lines[:HEADER_COUNT]) == header_lines(year)), None)


def _title_finding(relative: str, line: str) -> str | None:
    """Check the seventh, project-specific header line.

    Parameters
    ----------
    relative
        File path for the finding.
    line
        Seventh header line without its comment prefix.

    Returns
    -------
    str or None
        A finding, or ``None`` when the line names the project and a file
        description.
    """
    if not line.startswith(TITLE_PREFIX) or not line.removeprefix(TITLE_PREFIX).strip():
        return f"{relative}: header line 7 must read '{TITLE_PREFIX}<description>'"
    return None


def _line_comment_finding(relative: str, lines: list[str], marker: str, years: range) -> str | None:
    """Check a hash- or slash-comment provenance header.

    Parameters
    ----------
    relative
        File path for the finding.
    lines
        File lines.
    marker
        ``#`` or ``//``.
    years
        Accepted end years.

    Returns
    -------
    str or None
        A finding, or ``None`` when the header is complete.
    """
    if relative.endswith("Cargo.lock"):
        preamble = [
            "# This file is automatically @generated by Cargo.",
            "# It is not intended for manual editing.",
        ]
        if lines[:2] != preamble:
            return f"{relative}: Cargo preamble must precede the seven-line provenance header"
        lines = lines[2:]
    body = (
        lines[1:]
        if marker == "#"
        and relative.endswith((".py", ".sh"))
        and lines[:1]
        and lines[0].startswith("#!")
        else lines
    )
    accepted = [[f"{marker} {text}" for text in header_lines(year)] for year in years]
    if body[:HEADER_COUNT] not in accepted or len(body) <= HEADER_COUNT:
        return f"{relative}: must start with the seven-line '{marker} ' provenance header"
    return _title_finding(relative, body[HEADER_COUNT].removeprefix(f"{marker} "))


def _linker_finding(relative: str, lines: list[str], years: range) -> str | None:
    """Require the complete seven-line header inside a valid linker-script block comment.

    Parameters
    ----------
    relative
        File path for the finding.
    lines
        Original linker-script lines.
    years
        Accepted end years.

    Returns
    -------
    str or None
        A finding, or None when all provenance lines have valid block-comment syntax.
    """
    accepted = [
        ["/* " + first, *(" * " + line for line in others)]
        for first, *others in map(header_lines, years)
    ]
    if (
        lines[:HEADER_COUNT] not in accepted
        or len(lines) < HEADER_COUNT + 2
        or not lines[HEADER_COUNT].startswith(" * ")
        or lines[HEADER_COUNT + 1] != " */"
    ):
        return f"{relative}: must start with the seven-line linker block-comment provenance header"
    return _title_finding(relative, lines[HEADER_COUNT].removeprefix(" * "))


def _markdown_finding(relative: str, lines: list[str], years: range) -> str | None:
    """Check a Markdown header held inside an HTML comment.

    Parameters
    ----------
    relative
        File path for the finding.
    lines
        File lines.

    Returns
    -------
    str or None
        A finding, or ``None`` when the comment holds the header and content
        follows it.
    """
    if (
        lines[:1] != ["<!--"]
        or _header_year(lines[1:], years) is None
        or len(lines) < HEADER_COUNT + 3
        or lines[HEADER_COUNT + 2] != "-->"
    ):
        return f"{relative}: must start with the provenance header inside '<!--' and '-->'"
    title = _title_finding(relative, lines[HEADER_COUNT + 1])
    if title is not None:
        return title
    if not any(line.strip() for line in lines[HEADER_COUNT + 3 :]):
        return f"{relative}: no rendered content follows the provenance comment"
    return None


def _brand_asset_finding(root: Path, relative: str, years: range) -> str | None:
    """Check original brand bytes and the adjoining attribution record.

    Parameters
    ----------
    root
        Candidate Git work tree.
    relative
        Registered original image path.
    years
        Accepted end years.

    Returns
    -------
    str or None
        An actionable custody finding, or no finding for the original asset.
    """
    path = root / relative
    try:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        attribution = path.with_name(path.name + ".license").read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        return f"{relative}: original image and UTF-8 attribution sidecar are required"
    if digest != BRAND_ASSET_DIGESTS[relative]:
        return f"{relative}: bytes differ from the registered original brand image"
    general = header_lines(FIRST_END_YEAR)[0]
    header = relative == HEADER_IMAGE
    own = f"{general} AND {MARK_LICENCE}" if header else general.split()[0] + " " + MARK_LICENCE
    lines = attribution.splitlines()
    # The marks have a licence of their own; the other lines are those of every header.
    year = _header_year([general, *lines[1:]], years) if lines[:1] == [own] else None
    first = "2020" if header else "1998"
    record = f"SPDX-FileCopyrightText: {first}-{year} Miroslav Šotek <protoscience@anulum.li>"
    if year is None or len(lines) <= HEADER_COUNT or record not in lines:
        return f"{relative}: attribution sidecar lacks the canonical ownership fields"
    return _title_finding(relative + ".license", lines[HEADER_COUNT])


def _json_attribution_finding(root: Path, relative: str, years: range) -> str | None:
    """Validate a JSON sidecar and its original regular-file subject.

    Parameters
    ----------
    root
        Repository containing the original JSON and its attribution.
    relative
        Repository-relative sidecar filename.
    years
        Accepted end years.

    Returns
    -------
    str or None
        Located ownership or file-kind finding, or no finding for valid attribution.
    """
    path = root / relative
    original = root / relative.removesuffix(".license")
    try:
        if (
            path.is_symlink()
            or not path.is_file()
            or original.is_symlink()
            or not original.is_file()
        ):
            return f"{relative}: JSON and attribution sidecar must be regular original files"
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError, UnicodeError:
        return f"{relative}: attribution sidecar is unavailable as UTF-8 text"
    year = _header_year(lines, years)
    records = [
        f"SPDX-FileCopyrightText: 1996-{year} Miroslav Šotek <protoscience@anulum.li> (concepts)",
        f"SPDX-FileCopyrightText: 2020-{year} Miroslav Šotek <protoscience@anulum.li> (code)",
    ]
    if year is None or lines[HEADER_COUNT + 1 :] != records:
        return f"{relative}: JSON attribution sidecar lacks the canonical ownership fields"
    return _title_finding(relative, lines[HEADER_COUNT])


def file_finding(root: Path, relative: str, years: range) -> str | None:
    """Apply the rule for one file's type.

    Parameters
    ----------
    root
        Work-tree root.
    relative
        POSIX path relative to ``root``.
    years
        Accepted end years.

    Returns
    -------
    str or None
        A finding, or ``None`` when the file complies or is exempt.
    """
    if relative in BRAND_ASSET_DIGESTS:
        return _brand_asset_finding(root, relative, years)
    if relative.endswith(".license") and relative.removesuffix(".license") in BRAND_ASSET_DIGESTS:
        return _brand_asset_finding(root, relative.removesuffix(".license"), years)
    if relative.endswith(".license") and relative.removesuffix(".license").lower().endswith(
        ".json"
    ):
        return _json_attribution_finding(root, relative, years)
    path = PurePosixPath(relative)
    if (
        relative in EXEMPT_PATHS
        or path.parts[0] in EXEMPT_DIRECTORIES
        or path.suffix.lower() in EXEMPT_SUFFIXES
    ):
        return None
    try:
        text = (root / relative).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return f"{relative}: unreadable as UTF-8 text: {exc}"
    lines = text.splitlines()
    if path.suffix == ".ld":
        finding = _linker_finding(relative, lines, years)
    elif path.suffix == ".md":
        finding = _markdown_finding(relative, lines, years)
    elif path.suffix in HASH_COMMENT_SUFFIXES or path.name in HASH_COMMENT_NAMES:
        finding = _line_comment_finding(relative, lines, "#", years)
    elif path.suffix in SLASH_COMMENT_SUFFIXES:
        finding = _line_comment_finding(relative, lines, "//", years)
    else:
        finding = f"{relative}: no provenance rule for this file type"
    return finding


def audit(root: Path, *, now: datetime | None = None) -> list[str]:
    """Check every candidate file of one work tree.

    Parameters
    ----------
    root
        Work-tree root.
    now
        Aware instant whose UTC year is the last accepted end year, or
        ``None`` for the current time.

    Returns
    -------
    list[str]
        Findings in path order; empty when every file complies.
    """
    last = (datetime.now(UTC) if now is None else now.astimezone(UTC)).year
    years = range(FIRST_END_YEAR, last + 1)
    try:
        files = candidate_files(root, include_nonregular=True)
    except RuntimeError as exc:
        return [str(exc)]
    inspected = (
        relative
        for relative in files
        if (root / relative).is_file()
        or (
            relative.endswith(".license")
            and relative.removesuffix(".license").lower().endswith(".json")
        )
    )
    return [
        finding
        for relative in inspected
        if (finding := file_finding(root, relative, years)) is not None
    ]


def main(argv: list[str] | None = None) -> int:
    """Run the provenance header guard.

    Parameters
    ----------
    argv
        Argument vector without the program name; ``None`` reads
        ``sys.argv``.

    Returns
    -------
    int
        ``0`` when every file complies, ``1`` otherwise.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[1],
        help="work-tree root (default: the repository containing this tool)",
    )
    args = parser.parse_args(argv)
    findings = audit(args.root)
    for finding in findings:
        print(f"provenance-headers: FAIL {finding}")
    if findings:
        return 1
    print("provenance-headers: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
