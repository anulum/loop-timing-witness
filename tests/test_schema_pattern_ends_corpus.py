# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — shared corpus of line feeds behind schema patterns

"""Keep the table of documents that a line feed behind one patterned text makes invalid.

Each row takes a valid document of one schema that both analysis implementations
read, puts a line feed behind one text or one member name and records the locations
Python's validator reports. The rows reach every pattern of these schemas that
states an end. The native crate's unit tests read the same committed file and
require the same locations.
"""

from __future__ import annotations

import json
import re
from typing import Any, Final

from test_control_receipt_schema_corpus import HOST_LOAD, NATIVE
from test_control_schema_corpus import apply

from conftest import REPOSITORY_ROOT
from loop_timing_witness.manifest_io import load_json_object
from loop_timing_witness.validate_measurement_domain import schema_findings, schema_locations

CRATE: Final = REPOSITORY_ROOT / "analysis/rust"
CORPUS: Final = CRATE / "tests/data/schema-pattern-ends.json"
DIGEST: Final = "0" * 64
PROGRAM: Final = {"path": "/usr/bin/rustc", "sha256": DIGEST, "version": "1"}
# The rows of each schema: the path of a text, or the path of an object and one of its names.
ROWS: Final[dict[str, list[tuple[list[str | int], str | None]]]] = {
    "amp-capture": [
        (["files"], "events.bin"),
        (["files", "events.bin"], None),
        (["tools", "spike"], None),
    ],
    "amp-firmware-dependency-hashes": [([], "contract.c"), (["contract.c"], None)],
    "amp-plugin-build": [(["plugin_sha256"], None), (["spike_sdk", "revision"], None)],
    "amp-runtime-hashes": [(["/lib/libc.so.6"], None)],
    "amp-rust-toolchain": [
        (["compiler", "sha256"], None),
        (["target_libraries", "/lib/libcore.rlib"], None),
    ],
    "host-load": [(["python_version"], None)],
    "measurement-domain": [
        (["canonical_path"], None),
        (["group"], None),
        (["design_contracts", "power_rails", 0], None),
        (["design_contracts", "event_codes"], "SAMPLE_READ"),
        (["design_contracts", "event_profiles", "CONTROL", "intervals", 0, "name"], None),
    ],
    "native-run": [
        (["artifacts", "events", "sha256"], None),
        (["host_kernel", "release"], None),
        (["host_kernel", "isolated_cpus"], None),
        (["host_kernel", "nohz_full_cpus"], None),
        (["host_kernel", "boot_parameters", 0], None),
        (["trace_stop", "tracefs"], None),
        (["trace_stop", "trace_clock"], None),
    ],
    "neural-step-run": [(["run_id"], None), (["source_files", 0, "sha256"], None)],
    "repeat-campaign": [
        (["campaign_id"], None),
        (["repeats", 0, "run_manifest", "path"], None),
        (["repeats", 0, "run_manifest", "sha256"], None),
    ],
    "run-manifest": [
        (["run_id"], None),
        (["files", "events", "path"], None),
        (["files", "events", "sha256"], None),
    ],
}


def _bases() -> dict[str, dict[str, Any]]:
    """Return one valid document for each schema.

    Returns
    -------
    dict[str, dict[str, Any]]
        Documents by schema name, those of the other shared corpora where one exists.
    """
    data = CRATE / "tests/data"
    return {
        "amp-capture": {
            "schema": "loop-timing-witness.amp-capture.v1",
            "simulation_only": True,
            "physical_verified": False,
            "started_utc": "2026-09-26T00:00:00Z",
            "completed_utc": "2026-09-26T00:00:01Z",
            "completion": {
                **dict.fromkeys(("samples", "events", "misses", "overflow"), 0),
                "safe": False,
                "thermal": False,
            },
            "tools": {"spike": DIGEST, "plugin": DIGEST},
            "files": {"events.bin": DIGEST},
            "runtime": {
                "path": "/usr/bin/spike",
                "sha256": DIGEST,
                "version": "1",
                "runtime_libraries": {"/lib/libc.so.6": DIGEST},
            },
        },
        "amp-firmware-dependency-hashes": {"contract.c": DIGEST},
        "amp-plugin-build": load_json_object(
            REPOSITORY_ROOT / "tests/data/amp-plugin-build-reduced.json"
        ),
        "amp-runtime-hashes": {"/lib/libc.so.6": DIGEST},
        "amp-rust-toolchain": {
            "compiler": dict(PROGRAM),
            "cargo": dict(PROGRAM),
            "verbose_version": "1",
            "target": "riscv64imac-unknown-none-elf",
            "target_libraries": {"/lib/libcore.rlib": DIGEST},
            "runtime_libraries": {"/lib/libc.so.6": DIGEST},
        },
        "host-load": HOST_LOAD,
        "measurement-domain": load_json_object(REPOSITORY_ROOT / "measurement-domain.json"),
        "native-run": NATIVE,
        "neural-step-run": load_json_object(data / "neural-manifest-refusals.json")["base"],
        "repeat-campaign": {
            "schema": "loop-timing-witness.repeat-campaign.v1",
            "campaign_id": "rtl-campaign",
            "repeats": [
                {
                    "repeat_index": 1,
                    "run_manifest": {"path": "repeat-1/manifest.json", "sha256": DIGEST},
                    "rebooted_before_run": True,
                }
            ],
            "operator_notes": "",
        },
        "run-manifest": load_json_object(data / "control-schema-locations.json")["bases"][
            "run control"
        ],
    }


def _schema(name: str) -> dict[str, Any]:
    """Return the schema that the native crate embeds under one name.

    Parameters
    ----------
    name
        Schema name.

    Returns
    -------
    dict[str, Any]
        Decoded schema.
    """
    return load_json_object(CRATE / f"{name}.schema.json")


def _with_line_feed(
    base: dict[str, Any], path: list[str | int], name: str | None
) -> dict[str, object]:
    """Return the change that puts a line feed behind one text or member name.

    Parameters
    ----------
    base
        Valid document.
    path
        Path of the text, or of the object that holds the member.
    name
        Member name, or ``None`` for the text at the path.

    Returns
    -------
    dict[str, object]
        ``{"set": value}`` for the node at the path.
    """
    node: Any = base
    for part in path:
        node = node[part]
    if name is None:
        return {"set": node + "\n"}
    return {"set": {f"{key}\n" if key == name else key: item for key, item in node.items()}}


def corpus() -> dict[str, Any]:
    """Build the table from the committed schemas and valid documents.

    Returns
    -------
    dict[str, Any]
        One valid document per schema, and the rows with Python's locations.
    """
    bases = _bases()
    cases = []
    for schema, rows in ROWS.items():
        for path, name in rows:
            change = _with_line_feed(bases[schema], path, name)
            document = apply(bases[schema], path, change)
            assert isinstance(document, dict)
            locations = schema_locations(document, _schema(schema))
            cases.append({"base": schema, "path": path, "change": change, "locations": locations})
    return {
        "schema": "loop-timing-witness.schema-pattern-ends.v1",
        "bases": bases,
        "cases": cases,
    }


def text() -> str:
    """Return the committed text form of the table.

    Returns
    -------
    str
        Compact sorted JSON and a final newline.
    """
    return json.dumps(corpus(), ensure_ascii=True, separators=(",", ":"), sort_keys=True) + "\n"


def test_committed_corpus_equals_python_locations() -> None:
    """The committed table is exactly what Python reports for every row."""
    assert CORPUS.read_text(encoding="utf-8") == text()
    assert CORPUS.with_name(CORPUS.name + ".license").is_file()


def test_every_row_is_refused_at_its_patterned_text() -> None:
    """The valid documents pass; a line feed is refused at the text, a name at its object."""
    data = json.loads(CORPUS.read_text(encoding="utf-8"))
    assert {path.name.removesuffix(".schema.json") for path in CRATE.glob("*.schema.json")} == set(
        data["bases"]
    )
    for name, document in data["bases"].items():
        assert schema_locations(document, _schema(name)) == []
    for case in data["cases"]:
        path = "/".join(str(part) for part in case["path"]) or "(root)"
        assert case["locations"] == [path], case["base"]


def test_the_rows_reach_every_pattern_that_states_an_end() -> None:
    """Each pattern with a dollar in a schema refuses at least one row of that schema."""
    data = json.loads(CORPUS.read_text(encoding="utf-8"))
    for name, document in data["bases"].items():
        schema = _schema(name)
        written = re.findall(r'"pattern": ("(?:[^"\\]|\\.)*")', json.dumps(schema))
        ended = {pattern for pattern in map(json.loads, written) if "$" in pattern}
        findings: list[str] = []
        for case in (case for case in data["cases"] if case["base"] == name):
            changed = apply(document, case["path"], case["change"])
            assert isinstance(changed, dict)
            findings.extend(schema_findings(changed, schema))
        refusing = {
            pattern
            for pattern in ended
            if any(finding.endswith(f"does not match {pattern!r}") for finding in findings)
        }
        assert refusing == ended, name
