# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — schema validation up to the end of a text

"""Hold every schema reader of the package and the tools to patterns that end with the text."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

import pytest
from amp_plugin_inputs import PluginBuild
from amp_plugin_preparation import verified_preparation
from native_simulation_manifest import native_metadata
from test_control_receipt_schema_corpus import NATIVE

from conftest import REPOSITORY_ROOT, RunTool
from loop_timing_witness.amp_image_dependencies import dependency_index
from loop_timing_witness.amp_runtime_snapshot import runtime_index
from loop_timing_witness.amp_rust_receipt import validate_rust_preparation_snapshot
from loop_timing_witness.amp_rust_vectors import TARGET
from loop_timing_witness.amp_simulation_manifest import compiler_libraries
from loop_timing_witness.manifest_io import load_json_object
from loop_timing_witness.neural_run_receipt_io import FILE, decode_actual_receipt
from loop_timing_witness.schema_validator import SchemaValidator

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

DIGEST: Final = "0" * 64
PLUGIN: Final = load_json_object(REPOSITORY_ROOT / "tests/data/amp-plugin-build-reduced.json")
SCHEMAS: Final = sorted(
    path
    for folder in (REPOSITORY_ROOT, REPOSITORY_ROOT / "analysis/rust")
    for path in folder.glob("*.schema.json")
)


@pytest.mark.parametrize(
    ("pattern", "text", "valid"),
    [
        ("^[a-z]+$", "run", True),
        ("^[a-z]+$", "run\n", False),
        ("^[a-z]+$", "run\n\n", False),
        ("^(/|contract\\.c$)", "contract.c", True),
        ("^(/|contract\\.c$)", "contract.c\n", False),
        ("^(/|contract\\.c$)", "/usr/include/stdio.h\n", True),
        ("^a$|^b$", "a\n", False),
        ("^a\\n$", "a\n", True),
        ("^a\\$", "a$", True),
        ("^a\\$", "a$\n", True),
        ("^a\\\\$", "a\\", True),
        ("^a\\\\$", "a\\\n", False),
        ("^[$]", "$\n", True),
        ("^[^$]", "a", True),
        ("^[]$]", "$", True),
        ("^[\\]$]", "$", True),
        ("[a-z]", "run\n", True),
    ],
)
def test_a_pattern_ends_where_the_text_ends(pattern: str, text: str, *, valid: bool) -> None:
    """A bare dollar is the end of the text; an escaped one and one in a class are characters.

    Parameters
    ----------
    pattern
        Pattern of a schema.
    text
        Validated text.
    valid
        Whether the text satisfies the pattern.
    """
    assert SchemaValidator({"pattern": pattern}).is_valid(text) is valid


def test_a_refusal_names_the_pattern_as_the_schema_writes_it() -> None:
    """The refusal quotes the published pattern, and a pattern concerns only texts."""
    validator = SchemaValidator({"pattern": "^[a-z]+$"})
    assert [error.message for error in validator.iter_errors("run\n")] == [
        "'run\\n' does not match '^[a-z]+$'"
    ]
    assert validator.is_valid(1)


@pytest.mark.parametrize("path", SCHEMAS, ids=lambda path: f"{path.parent.name}/{path.name}")
def test_no_committed_schema_leaves_the_validator(path: Path) -> None:
    """A subschema names no dialect, so the package's validator descends into every one.

    ``jsonschema`` validates a subschema with a ``$schema`` member by the
    validator registered for that dialect.

    Parameters
    ----------
    path
        Committed schema file.
    """
    schema = load_json_object(path)
    schema.pop("$schema", None)
    text = json.dumps(schema)
    assert '"$schema"' not in text
    assert '"$ref": "#"' not in text


def _image_name(end: str, _directory: Path) -> object:
    """Read an image dependency whose name has a text behind it.

    Parameters
    ----------
    end
        Text behind the name.
    _directory
        Unused owned directory.

    Returns
    -------
    object
        The reader's index.
    """
    return dependency_index({f"contract.c{end}": DIGEST})


def _image_digest(end: str, _directory: Path) -> object:
    """Read an image dependency whose digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    _directory
        Unused owned directory.

    Returns
    -------
    object
        The reader's index.
    """
    return dependency_index({"contract.c": DIGEST + end})


def _runtime_digest(end: str, _directory: Path) -> object:
    """Read a runtime library whose digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    _directory
        Unused owned directory.

    Returns
    -------
    object
        The reader's index.
    """
    return runtime_index({"/lib/libc.so.6": DIGEST + end})


def _compiler_digest(end: str, _directory: Path) -> object:
    """Read a compiler identity whose driver digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    _directory
        Unused owned directory.

    Returns
    -------
    object
        The compiler's runtime libraries.
    """
    identity = PLUGIN["compilers"]["c"]
    driver = identity["driver"]
    return compiler_libraries({**identity, "driver": {**driver, "sha256": driver["sha256"] + end}})


def _toolchain_digest(end: str, directory: Path) -> None:
    """Read a Rust preparation whose compiler digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    directory
        Owned directory without the captured sources; the reader refuses the
        absent commands of a valid toolchain.
    """
    program = {"path": "/usr/bin/rustc", "sha256": DIGEST, "version": "1"}
    toolchain = {
        "compiler": {**program, "sha256": DIGEST + end},
        "cargo": program,
        "verbose_version": "1",
        "target": TARGET,
        "target_libraries": {"/lib/libcore.rlib": DIGEST},
        "runtime_libraries": {"/lib/libc.so.6": DIGEST},
    }
    preparation = {"schema": "loop-timing-witness.rust-preparation.v1", "toolchain": toolchain}
    validate_rust_preparation_snapshot(directory, preparation)


def _receipt_digest(end: str, _directory: Path) -> object:
    """Decode a receipt whose file digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    _directory
        Unused owned directory.

    Returns
    -------
    object
        The decoded receipt.
    """
    receipt = {"stdout": {"path": "stdout.log", "sha256": DIGEST + end, "byte_length": 1}}
    return decode_actual_receipt(json.dumps(receipt).encode(), "completion", {"stdout": FILE})


def _native_digest(end: str, directory: Path) -> object:
    """Read native metadata whose event digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    directory
        Owned run directory without the captured files.

    Returns
    -------
    object
        The metadata; the reader refuses the absent files of a valid document.
    """
    artifacts: dict[str, Any] = NATIVE["artifacts"]
    events = {**artifacts["events"], "sha256": artifacts["events"]["sha256"] + end}
    document = {**NATIVE, "artifacts": {**artifacts, "events": events}}
    (directory / "native_metadata.json").write_text(json.dumps(document), encoding="utf-8")
    return native_metadata(directory)


def _preparation_digest(end: str, directory: Path) -> object:
    """Read a plugin preparation whose generation digest has a text behind it.

    Parameters
    ----------
    end
        Text behind the digest.
    directory
        Owned build directory without the generation receipt.

    Returns
    -------
    object
        The preparation; the reader refuses the absent receipt of a valid document.
    """
    preparation = PLUGIN["preparation"]
    document = {**preparation, "generation_sha256": preparation["generation_sha256"] + end}
    (directory / "compilation.json").write_text(json.dumps(document), encoding="utf-8")
    build = PluginBuild(directory, directory, directory, "gcc", "g++", 0)
    return verified_preparation(build, {})


def _refusal(read: Callable[[str, Path], object], end: str, directory: Path) -> str:
    """Return the refusal of one reader.

    Parameters
    ----------
    read
        Reader of a document.
    end
        Text behind the value that a pattern governs.
    directory
        Owned directory.

    Returns
    -------
    str
        The refusal, empty when the reader accepts the document.
    """
    try:
        read(end, directory)
    except (OSError, ValueError) as error:
        return str(error)
    return ""


@pytest.mark.parametrize(
    ("read", "refusal"),
    [
        (_image_name, "AMP original firmware dependency identities are invalid"),
        (_image_digest, "AMP original firmware dependency identities are invalid"),
        (_runtime_digest, "AMP runtime library identities are invalid"),
        (_compiler_digest, "AMP captured original compiler identity is invalid"),
        (
            _toolchain_digest,
            "Rust captured preparation or original toolchain identity is invalid",
        ),
        (_receipt_digest, "Invalid complete actual receipt: completion."),
        (_native_digest, "native metadata invalid: "),
        (_preparation_digest, "AMP plugin preparation invalid: "),
    ],
)
def test_a_line_feed_behind_a_text_is_refused_by_its_schema(
    read: Callable[[str, Path], object], refusal: str, tmp_path: Path
) -> None:
    """The schema admits the text alone and refuses it with a line feed behind it.

    Parameters
    ----------
    read
        Reader of a document whose text gets an end.
    refusal
        First words of the reader's schema refusal.
    tmp_path
        Owned directory.
    """
    assert not _refusal(read, "", tmp_path).startswith(refusal)
    assert _refusal(read, "\n", tmp_path).startswith(refusal)


def test_the_measurement_domain_command_refuses_a_line_feed(
    run_tool: RunTool, tmp_path: Path
) -> None:
    """A power rail with a line feed behind it is one finding that quotes the schema's pattern.

    Parameters
    ----------
    run_tool
        Runner of the repository's tools.
    tmp_path
        Owned directory.
    """
    domain = load_json_object(REPOSITORY_ROOT / "measurement-domain.json")
    domain["design_contracts"]["power_rails"][0] += "\n"
    path = tmp_path / "domain.json"
    path.write_text(json.dumps(domain), encoding="utf-8")
    result = run_tool("validate_measurement_domain", str(path))
    assert result.returncode == 1
    printed = result.stdout + result.stderr
    assert "design_contracts/power_rails/0: 'VDD\\n' does not match '^[A-Z][A-Z0-9]*$'" in printed
