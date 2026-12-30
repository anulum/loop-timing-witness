# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — tests of the provenance header guard

"""Contract tests for the provenance header and rendered-Markdown guard."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import UTC, datetime, timedelta, timezone
from typing import TYPE_CHECKING

import pytest

from check_provenance_headers import (
    BRAND_ASSET_DIGESTS,
    FIRST_END_YEAR,
    TITLE_PREFIX,
    audit,
    header_lines,
    main,
)
from conftest import REPOSITORY_ROOT

if TYPE_CHECKING:
    from pathlib import Path

    from conftest import MakeGitTree, RunTool

HEADER_LINES = header_lines(FIRST_END_YEAR)
LAST_OF_2026 = datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC)
FIRST_OF_2027 = datetime(2027, 1, 1, tzinfo=UTC)


def hash_header(title: str = "test file") -> str:
    """Build a complete hash-comment header.

    Parameters
    ----------
    title
        Description after the project prefix.

    Returns
    -------
    str
        Seven header lines with a trailing newline.
    """
    return "".join(f"# {line}\n" for line in (*HEADER_LINES, f"{TITLE_PREFIX}{title}"))


def slash_header(title: str = "test RTL") -> str:
    """Build a complete native/RTL line-comment header.

    Parameters
    ----------
    title
        Description after the project prefix.

    Returns
    -------
    str
        Seven slash-comment lines with a trailing newline.
    """
    return "".join(f"// {line}\n" for line in (*HEADER_LINES, f"{TITLE_PREFIX}{title}"))


def linker_header(title: str = "test linker script") -> str:
    """Build a syntactically valid complete linker-script provenance comment.

    Parameters
    ----------
    title
        Project-specific seventh line description.

    Returns
    -------
    str
        Complete block comment including its closing delimiter.
    """
    lines = ["/* " + HEADER_LINES[0], *(" * " + line for line in HEADER_LINES[1:])]
    return "\n".join([*lines, " * " + TITLE_PREFIX + title, " */", ""])


def markdown_header(title: str = "test page") -> str:
    """Build a complete Markdown header comment.

    Parameters
    ----------
    title
        Description after the project prefix.

    Returns
    -------
    str
        The HTML comment holding the seven lines, with a trailing newline.
    """
    return (
        "<!--\n"
        + "".join(f"{line}\n" for line in (*HEADER_LINES, f"{TITLE_PREFIX}{title}"))
        + "-->\n"
    )


def test_repository_passes_in_a_subprocess(run_tool: RunTool) -> None:
    """Every publishable file of this repository carries its header."""
    completed = run_tool("check_provenance_headers")
    assert completed.returncode == 0, completed.stdout
    assert completed.stdout.strip() == "provenance-headers: PASS"


@pytest.mark.parametrize("name", sorted(BRAND_ASSET_DIGESTS))
def test_original_brand_image_and_attribution_pass_the_cli(
    name: str, make_git_tree: MakeGitTree, run_tool: RunTool
) -> None:
    """The registered original image and its actual attribution are admitted."""
    root = make_git_tree({})
    image = root / name
    image.parent.mkdir(parents=True)
    original = REPOSITORY_ROOT / name
    shutil.copyfile(original, image)
    shutil.copyfile(
        original.with_name(original.name + ".license"), image.with_name(image.name + ".license")
    )
    result = run_tool("check_provenance_headers", str(root))
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == "provenance-headers: PASS"


@pytest.mark.parametrize(
    ("fault", "finding"),
    [
        ("changed-image", "bytes differ from the registered original brand image"),
        ("missing-image", "original image and UTF-8 attribution sidecar are required"),
        ("missing-attribution", "original image and UTF-8 attribution sidecar are required"),
        ("non-utf8-attribution", "original image and UTF-8 attribution sidecar are required"),
        ("changed-owner", "attribution sidecar lacks the canonical ownership fields"),
        ("general-licence", "attribution sidecar lacks the canonical ownership fields"),
        ("missing-title", "attribution sidecar lacks the canonical ownership fields"),
        ("wrong-title", "header line 7 must read"),
        ("reordered-header", "attribution sidecar lacks the canonical ownership fields"),
    ],
)
def test_brand_custody_fault_is_refused_by_the_cli(
    fault: str, finding: str, make_git_tree: MakeGitTree, run_tool: RunTool
) -> None:
    """A real altered image, missing file or damaged attribution cannot pass."""
    root = make_git_tree({})
    image = root / "docs/assets/anulum_logo.png"
    image.parent.mkdir(parents=True)
    original = REPOSITORY_ROOT / "docs/assets/anulum_logo.png"
    attribution = image.with_name(image.name + ".license")
    shutil.copyfile(original, image)
    shutil.copyfile(original.with_name(original.name + ".license"), attribution)
    if fault == "changed-image":
        content = bytearray(image.read_bytes())
        content[-1] ^= 1
        image.write_bytes(content)
    elif fault == "missing-image":
        image.unlink()
    elif fault == "missing-attribution":
        attribution.unlink()
    elif fault == "non-utf8-attribution":
        attribution.write_bytes(b"\xff")
    elif fault == "missing-title":
        attribution.write_text("\n".join(HEADER_LINES) + "\n")
    elif fault == "general-licence":
        header = [*HEADER_LINES, *attribution.read_text().splitlines()[len(HEADER_LINES) :]]
        attribution.write_text("\n".join(header) + "\n")
    elif fault == "wrong-title":
        text = attribution.read_text()
        attribution.write_text(text.replace(TITLE_PREFIX, "Other project: "))
    elif fault == "reordered-header":
        lines = attribution.read_text().splitlines()
        lines[0], lines[1] = lines[1], lines[0]
        attribution.write_text("\n".join(lines) + "\n")
    else:
        text = attribution.read_text()
        attribution.write_text(re.sub(r"(?m)^© Concepts .*$", "Changed owner", text, count=1))
    result = run_tool("check_provenance_headers", str(root))
    assert result.returncode == 1
    assert finding in result.stdout


# The expected first line of a record is data here, not this file's licence statement.
# REUSE-IgnoreStart
def test_the_marks_of_the_owner_stand_under_their_own_licence() -> None:
    """Every image of the brand names the mark licence, the header image the source licence too."""
    mark = "LicenseRef-Owner-Supplied-Emblem"
    header = "docs/assets/loop-timing-witness_header.png"
    named = {
        name: (REPOSITORY_ROOT / (name + ".license")).read_text(encoding="utf-8").splitlines()[0]
        for name in BRAND_ASSET_DIGESTS
    }
    assert header in named
    assert named == {
        name: "SPDX-License-Identifier: "
        + ("AGPL-3.0-or-later AND " if name == header else "")
        + mark
        for name in BRAND_ASSET_DIGESTS
    }
    assert (REPOSITORY_ROOT / "LICENSES" / (mark + ".txt")).is_file()


# REUSE-IgnoreEnd


def test_the_notice_cites_the_decisions_on_the_marks_of_the_owner() -> None:
    """The paragraph on the marks names the recorded decisions by their digests."""
    paragraphs = (REPOSITORY_ROOT / "NOTICE.md").read_text(encoding="utf-8").split("\n\n")
    first = next(index for index, text in enumerate(paragraphs) if "The owner's marks" in text)
    records = re.findall(
        r"^- Decision record: sha256:([0-9a-f]{64})$", paragraphs[first + 1], flags=re.MULTILINE
    )
    assert len(records) == paragraphs[first + 1].count("\n") + 1 == len(set(records)) == 3


def describing_parts(data: bytes) -> bytes:
    """Return what can describe an image: PNG chunks but pixels, JPEG segments, or a whole SVG.

    Parameters
    ----------
    data
        Complete image file. Compressed pixels are left out: they can spell a name by chance.

    Returns
    -------
    bytes
        The describing bytes.
    """
    if data.startswith(b"\x89PNG"):
        parts, position = [], 8
        while position < len(data):
            end = position + 8 + int.from_bytes(data[position : position + 4])
            if data[position + 4 : position + 8] != b"IDAT":
                parts.append(data[position + 8 : end])
            position = end + 4
        return b"".join(parts)
    if data.startswith(b"\xff\xd8"):
        position = 2
        while data[position + 1] != 0xDA:
            position += 2 + int.from_bytes(data[position + 2 : position + 4])
        return data[:position]
    return data


@pytest.mark.parametrize("name", sorted(BRAND_ASSET_DIGESTS))
def test_no_brand_image_names_the_program_that_wrote_it(name: str) -> None:
    """The metadata of the images names their author and title, never a tool or its vendor."""
    tools = re.compile(
        rb"adobe photoshop|illustrator|inkscape|sodipodi|imagemagick|gimp|figma", re.IGNORECASE
    )
    assert tools.search(describing_parts((REPOSITORY_ROOT / name).read_bytes())) is None


def test_compliant_files_of_every_rule_pass(make_git_tree: MakeGitTree) -> None:
    """Hash-comment, shebang, Markdown, JSON and licence files all comply."""
    root = make_git_tree(
        {
            ".clang-format": hash_header() + "BasedOnStyle: LLVM\n",
            "tool.py": hash_header() + "\nprint('x')\n",
            "script.py": "#!/usr/bin/env python3\n" + hash_header() + "\n",
            "hardware/derive.sh": "#!/usr/bin/env bash\n" + hash_header() + "set -eu\n",
            "hardware/connect.tcl": hash_header() + "puts ready\n",
            "hardware/pins.pdc": hash_header() + "set_io -port_name P -pin_name A6\n",
            "Makefile": hash_header() + "all:\n",
            ".github/CODEOWNERS": hash_header() + "* @owner\n",
            "config.yml": hash_header() + "key: value\n",
            "rtl/witness.sv": slash_header() + "module witness; endmodule\n",
            "rtl/codes.svh": slash_header() + "`define EVENT 1\n",
            "controllers/controller.c": slash_header() + "int main(void) { return 0; }\n",
            "runtime/simulator.cpp": slash_header() + "int main() { return 0; }\n",
            "controllers/controller.h": slash_header() + "void controller(void);\n",
            "controllers/lib.rs": slash_header() + "pub fn controller() {}\n",
            "controllers/Cargo.lock": "# This file is automatically @generated by Cargo.\n"
            "# It is not intended for manual editing.\n" + hash_header() + "version = 4\n",
            "runtime/entry.S": hash_header() + ".text\n",
            "runtime/plugin.mk": hash_header() + "all:\n",
            "runtime/firmware.ld": linker_header() + "ENTRY(_start)\n",
            "tests/platform.dts": slash_header() + "/dts-v1/;\n",
            "rtl/verify.ys": hash_header() + "check -assert\n",
            "README.md": markdown_header() + "\n# Title\n",
            "data.json": "{}\n",
            "LICENSE": "licence text\n",
            "analysis/rust/LICENSE": "licence text\n",
            "LICENSES/AGPL-3.0-or-later.txt": "licence text\n",
        }
    )
    assert audit(root) == []


@pytest.mark.parametrize(
    ("relative", "content", "expected"),
    [
        (
            ".clang-format",
            "BasedOnStyle: LLVM\n",
            ".clang-format: must start with the seven-line '# ' provenance header",
        ),
        (
            "runtime/simulator.cpp",
            "int main() { return 0; }\n",
            "runtime/simulator.cpp: must start with the seven-line '// ' provenance header",
        ),
        (
            "Cargo.lock",
            hash_header(),
            "Cargo.lock: Cargo preamble must precede the seven-line provenance header",
        ),
        (
            "rtl/verify.ys",
            "check -assert\n",
            "rtl/verify.ys: must start with the seven-line '# ' provenance header",
        ),
        (
            "tool.py",
            "print('x')\n",
            "tool.py: must start with the seven-line '# ' provenance header",
        ),
        (
            "hardware/derive.sh",
            "#!/usr/bin/env bash\nset -eu\n",
            "hardware/derive.sh: must start with the seven-line '# ' provenance header",
        ),
        (
            "hardware/connect.tcl",
            "puts ready\n",
            "hardware/connect.tcl: must start with the seven-line '# ' provenance header",
        ),
        (
            "hardware/pins.pdc",
            "set_io -port_name P -pin_name A6\n",
            "hardware/pins.pdc: must start with the seven-line '# ' provenance header",
        ),
        (
            "rtl/witness.sv",
            "module witness; endmodule\n",
            "rtl/witness.sv: must start with the seven-line '// ' provenance header",
        ),
        (
            "short.toml",
            "".join(f"# {line}\n" for line in HEADER_LINES),
            "short.toml: must start with the seven-line '# ' provenance header",
        ),
        (
            "wrong.yml",
            hash_header().replace("Loop Timing Witness — test file", "Other Project — file"),
            "wrong.yml: header line 7 must read 'Loop Timing Witness — <description>'",
        ),
        (
            "blank.cfg.in",
            hash_header("   "),
            "blank.cfg.in: header line 7 must read 'Loop Timing Witness — <description>'",
        ),
        (
            "shebang.sh.txt",
            "#!/bin/sh\n" + hash_header(),
            "shebang.sh.txt: must start with the seven-line '# ' provenance header",
        ),
        (
            "page.md",
            "# Title\n",
            "page.md: must start with the provenance header inside '<!--' and '-->'",
        ),
        (
            "unclosed.md",
            markdown_header().replace("-->\n", "\n"),
            "unclosed.md: must start with the provenance header inside '<!--' and '-->'",
        ),
        (
            "titled.md",
            markdown_header("").replace("— \n", "—\n"),
            "titled.md: header line 7 must read 'Loop Timing Witness — <description>'",
        ),
        (
            "empty.md",
            markdown_header() + "\n\n",
            "empty.md: no rendered content follows the provenance comment",
        ),
        (
            "invalid.ld",
            "ENTRY(_start)\n",
            "invalid.ld: must start with the seven-line linker block-comment provenance header",
        ),
        (
            "unclosed.ld",
            linker_header().replace(" */", ""),
            "unclosed.ld: must start with the seven-line linker block-comment provenance header",
        ),
        (
            "uncommented.ld",
            linker_header().replace(" * Loop Timing", "Loop Timing"),
            "uncommented.ld: must start with the seven-line linker block-comment provenance header",
        ),
        (
            "untitled.ld",
            linker_header(" "),
            "untitled.ld: header line 7 must read 'Loop Timing Witness — <description>'",
        ),
        ("image.png", "binary-looking", "image.png: no provenance rule for this file type"),
    ],
)
def test_each_violation_is_reported(
    make_git_tree: MakeGitTree, relative: str, content: str, expected: str
) -> None:
    """Every rule reports its own finding for the offending file."""
    assert audit(make_git_tree({relative: content})) == [expected]


def test_undecodable_file_is_a_finding(make_git_tree: MakeGitTree) -> None:
    """A file that is not UTF-8 is reported rather than skipped."""
    findings = audit(make_git_tree({"notes.txt": b"\xff\xfe\x00"}))
    assert len(findings) == 1
    assert findings[0].startswith("notes.txt: unreadable as UTF-8 text:")


def test_ignored_files_are_not_checked(make_git_tree: MakeGitTree) -> None:
    """Content ignored by Git is outside the publishable set."""
    root = make_git_tree(
        {".gitignore": hash_header() + "private/\n", "private/notes.md": "no header"}
    )
    assert audit(root) == []


def test_command_line_reports_findings_for_a_given_root(
    make_git_tree: MakeGitTree, capsys: pytest.CaptureFixture[str]
) -> None:
    """The root argument selects the work tree and findings exit 1."""
    root = make_git_tree({"tool.py": "print('x')\n"})
    assert main([str(root)]) == 1
    assert capsys.readouterr().out.strip() == (
        "provenance-headers: FAIL tool.py: must start with the seven-line '# ' provenance header"
    )


def test_directory_outside_git_is_a_finding(tmp_path: Path) -> None:
    """Without a work tree the guard reports the listing failure."""
    findings = audit(tmp_path)
    assert len(findings) == 1
    assert "git ls-files failed" in findings[0]


def json_attribution() -> bytes:
    """Build the required ownership records for the original public JSON fixture.

    Returns
    -------
    bytes
        Canonical header and the standard concepts and code copyright records.
    """
    return (
        "\n".join(
            (
                *HEADER_LINES,
                f"{TITLE_PREFIX}JSON attribution",
                (
                    "SPDX-FileCopyrightText: 1996-2026 Miroslav Šotek "
                    "<protoscience@anulum.li> (concepts)"
                ),
                "SPDX-FileCopyrightText: 2020-2026 Miroslav Šotek <protoscience@anulum.li> (code)",
            )
        )
        + "\n"
    ).encode("utf-8")


@pytest.mark.parametrize("suffix", [".json", ".JSON"])
def test_original_json_attribution_passes_the_public_cli(
    make_git_tree: MakeGitTree, run_tool: RunTool, suffix: str
) -> None:
    """Keep exact public JSON bytes and ownership outside the JSON body.

    Parameters
    ----------
    make_git_tree
        Actual isolated Git candidate factory.
    run_tool
        Production provenance command runner.
    suffix
        Original or case-insensitive JSON filename suffix.
    """
    original = REPOSITORY_ROOT / "measurement-domain.json"
    relative = "measurement-domain" + suffix
    root = make_git_tree(
        {relative: original.read_bytes(), relative + ".license": json_attribution()}
    )
    result = run_tool("check_provenance_headers", str(root))
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == "provenance-headers: PASS\n"
    assert result.stderr == ""
    assert (root / relative).read_bytes() == original.read_bytes()


@pytest.fixture
def json_candidate(make_git_tree: MakeGitTree) -> tuple[Path, bytes]:
    """Track the original public JSON and its valid ownership sidecar.

    Parameters
    ----------
    make_git_tree
        Factory creating an actual isolated Git repository.

    Returns
    -------
    tuple[Path, bytes]
        Tracked candidate root and original ownership bytes before each fault.
    """
    relative = "measurement-domain.json"
    ownership = json_attribution()
    root = make_git_tree(
        {
            relative: (REPOSITORY_ROOT / relative).read_bytes(),
            relative + ".license": ownership,
        }
    )
    subprocess.run(
        ["git", "-C", str(root), "add", "--", relative, relative + ".license"],
        check=True,
        capture_output=True,
    )
    return root, ownership


@pytest.mark.parametrize(
    ("fault", "finding"),
    [
        ("header", "lacks the canonical ownership fields"),
        ("extra", "lacks the canonical ownership fields"),
        ("concepts", "lacks the canonical ownership fields"),
        ("code", "lacks the canonical ownership fields"),
        ("title", "header line 7 must read"),
        ("utf8", "unavailable as UTF-8 text"),
    ],
)
def test_json_attribution_faults_refuse_the_public_candidate(
    json_candidate: tuple[Path, bytes], run_tool: RunTool, fault: str, finding: str
) -> None:
    """Refuse real ownership and file-kind contradictions without changing the run.

    Parameters
    ----------
    json_candidate
        Original tracked JSON and its attribution.
    run_tool
        Maintained provenance command.
    fault
        Actual byte or filesystem contradiction at the JSON/attribution boundary.
    finding
        Required authored explanation instead of native exception details.
    """
    relative = "measurement-domain.json"
    root, ownership = json_candidate
    sidecar = root / (relative + ".license")
    if fault == "header":
        sidecar.write_bytes(ownership.replace(b"AGPL-3.0-or-later", b"MIT"))
    elif fault == "extra":
        sidecar.write_bytes(ownership + b"unexpected ownership record\n")
    elif fault == "concepts":
        sidecar.write_bytes(ownership.replace(b"(concepts)", b"(wrong)"))
    elif fault == "code":
        sidecar.write_bytes(ownership.replace(b"(code)", b"(wrong)"))
    elif fault == "title":
        lines = ownership.decode().splitlines()
        lines[6] = TITLE_PREFIX
        sidecar.write_text("\n".join(lines) + "\n")
    else:
        sidecar.write_bytes(b"\xff")
    result = run_tool("check_provenance_headers", str(root))
    assert result.returncode == 1
    assert relative + ".license: " in result.stdout
    assert finding in result.stdout
    assert result.stderr == ""


@pytest.mark.parametrize(
    "fault",
    [
        "sidecar-link",
        "sidecar-missing",
        "sidecar-directory",
        "sidecar-fifo",
        "json-missing",
        "json-link",
        "json-directory",
    ],
)
def test_json_attribution_file_kinds_refuse_the_public_candidate(
    json_candidate: tuple[Path, bytes], run_tool: RunTool, fault: str
) -> None:
    """Refuse unavailable or nonregular subjects and attribution without blocking.

    Parameters
    ----------
    json_candidate
        Original tracked JSON and its attribution before filesystem changes.
    run_tool
        Production provenance command.
    fault
        Actual filesystem contradiction at the JSON or sidecar pathname.
    """
    root, _ = json_candidate
    relative = "measurement-domain.json"
    is_sidecar = fault.startswith("sidecar-")
    target = root / (relative + ".license" if is_sidecar else relative)
    target.unlink()
    if fault.endswith("link"):
        original = "docs/assets/anulum_logo_company.jpg.license" if is_sidecar else relative
        target.symlink_to(REPOSITORY_ROOT / original)
    elif fault.endswith("directory"):
        target.mkdir()
    elif fault.endswith("fifo"):
        os.mkfifo(target)
    result = run_tool("check_provenance_headers", str(root))
    assert result.returncode == 1
    assert relative + ".license: " in result.stdout
    assert "must be regular original files" in result.stdout
    assert result.stderr == ""


def notice_tree(make_git_tree: MakeGitTree, name: str, concepts: int, code: int) -> Path:
    """Build a tree with one file of a rule, whose notice carries the named end years.

    Parameters
    ----------
    make_git_tree
        Factory creating an actual isolated Git repository.
    name
        File whose rule is exercised.
    concepts
        End year of the concepts line and record.
    code
        End year of the code line and record.

    Returns
    -------
    Path
        Work tree with the file and, for a sidecar, the original it describes.
    """
    brand = "docs/assets/anulum_logo.png"
    texts = {
        "tool.py": hash_header() + "print('x')\n",
        "rtl/witness.sv": slash_header() + "module witness; endmodule\n",
        "runtime/memory.ld": linker_header() + "SECTIONS {}\n",
        "page.md": markdown_header() + "\nText.\n",
        "measurement-domain.json.license": json_attribution().decode("utf-8"),
        brand + ".license": (REPOSITORY_ROOT / (brand + ".license")).read_text(encoding="utf-8"),
    }
    text = texts[name]
    for start, year in (("(?:1996|1998)", concepts), ("2020", code)):
        text, count = re.subn(rf"\b({start}[–-])20\d\d\b", rf"\g<1>{year}", text)
        assert count
    files: dict[str, str | bytes] = {name: text}
    if name.endswith(".license"):
        subject = name.removesuffix(".license")
        files[subject] = (REPOSITORY_ROOT / subject).read_bytes()
    return make_git_tree(files)


RULES = (
    "tool.py",
    "rtl/witness.sv",
    "runtime/memory.ld",
    "page.md",
    "measurement-domain.json.license",
    "docs/assets/anulum_logo.png.license",
)


@pytest.mark.parametrize("name", RULES)
@pytest.mark.parametrize(
    ("now", "year", "accepted"),
    [
        (LAST_OF_2026, 2026, True),
        (LAST_OF_2026, 2027, False),
        (FIRST_OF_2027, 2025, False),
        (FIRST_OF_2027, 2026, True),
        (FIRST_OF_2027, 2027, True),
        (FIRST_OF_2027, 2028, False),
    ],
)
def test_end_year_runs_from_2026_to_the_current_utc_year(
    make_git_tree: MakeGitTree, name: str, now: datetime, year: int, *, accepted: bool
) -> None:
    """Accept an unchanged 2026 notice and one of the running year on both sides of a new year."""
    findings = audit(notice_tree(make_git_tree, name, year, year), now=now)
    assert (findings == []) is accepted
    assert all(finding.startswith(name.removesuffix(".license")) for finding in findings)


@pytest.mark.parametrize("name", RULES)
def test_both_parts_of_a_notice_carry_the_same_end_year(
    make_git_tree: MakeGitTree, name: str
) -> None:
    """Refuse a notice of which only one line was brought to the new year."""
    assert len(audit(notice_tree(make_git_tree, name, 2027, 2026), now=FIRST_OF_2027)) >= 1


@pytest.mark.parametrize("name", RULES[-2:])
def test_copyright_records_carry_the_end_year_of_their_notice(
    make_git_tree: MakeGitTree, name: str
) -> None:
    """Refuse a sidecar whose records stayed behind the notice above them."""
    root = notice_tree(make_git_tree, name, 2027, 2027)
    sidecar = root / name
    lines = sidecar.read_text(encoding="utf-8").replace("-2027 ", "-2026 ")
    sidecar.write_text(lines, encoding="utf-8")
    findings = audit(root, now=FIRST_OF_2027)
    assert findings
    assert all("lacks the canonical ownership fields" in finding for finding in findings)


def test_end_year_is_counted_in_utc(make_git_tree: MakeGitTree) -> None:
    """Refuse the new year while it has begun in one zone only."""
    root = notice_tree(make_git_tree, "tool.py", 2027, 2027)
    early = datetime(2027, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1)))
    assert len(audit(root, now=early)) == 1
    assert audit(root, now=early + timedelta(hours=1)) == []


def test_the_clock_is_read_when_no_time_is_given(
    make_git_tree: MakeGitTree, run_tool: RunTool
) -> None:
    """Accept the running year from the public command and refuse the year after it."""
    year = datetime.now(UTC).year
    current = notice_tree(make_git_tree, "tool.py", year, year)
    assert run_tool("check_provenance_headers", str(current)).returncode == 0
    path = current / "tool.py"
    path.write_text(path.read_text(encoding="utf-8").replace(f"–{year} ", f"–{year + 1} "))
    assert run_tool("check_provenance_headers", str(current)).returncode == 1
