# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — numbers that JSON does not know

"""Hold every writer of JSON to finite numbers.

Python writes ``NaN`` and ``Infinity`` by default. JSON has no such numbers, so another
reader refuses the whole document or reads something else.
"""

from __future__ import annotations

import ast
from typing import Final

from conftest import REPOSITORY_ROOT
from repository_files import candidate_files

RECORDED_WORKER: Final = (
    "analysis/rust/checker_worker/loop_timing_witness/neural_checker_worker.py",
    "src/loop_timing_witness/neural_checker_worker.py",
)
"""The checker worker. Its digest is part of the recorded checker runtimes, so its text stays as it
is; its one record holds text, integers and digests, and no real number."""


def _open_writers(text: str) -> list[int]:
    """Return the lines on which a text writes JSON without refusing non-finite numbers.

    Parameters
    ----------
    text
        Python source.

    Returns
    -------
    list[int]
        Lines of ``json.dump`` and ``json.dumps`` calls without ``allow_nan=False``.
    """
    return [
        node.lineno
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Call)
        and ast.unparse(node.func) in {"json.dump", "json.dumps"}
        and "allow_nan=False" not in map(ast.unparse, node.keywords)
    ]


def test_every_writer_refuses_numbers_that_json_does_not_know() -> None:
    """All sources but the recorded worker name ``allow_nan=False`` at each call."""
    sources = [
        name
        for name in candidate_files(REPOSITORY_ROOT)
        if name.endswith(".py") and not name.startswith("tests/")
    ]
    assert len(sources) > 50
    found = {
        name: lines
        for name in sources
        if (lines := _open_writers((REPOSITORY_ROOT / name).read_text(encoding="utf-8")))
    }
    assert sorted(found) == sorted(RECORDED_WORKER)
    assert {len(lines) for lines in found.values()} == {1}


def test_a_writer_without_the_refusal_is_found() -> None:
    """The search sees both functions, and neither a guarded call nor a reader."""
    text = (
        "import json\n"
        "json.dumps(1)\n"
        "json.dump(1, stream, indent=2)\n"
        "json.dumps(1, allow_nan=False)\n"
        "json.loads('1')\n"
        "json.dumps(1, allow_nan=True)\n"
    )
    assert _open_writers(text) == [2, 3, 6]
