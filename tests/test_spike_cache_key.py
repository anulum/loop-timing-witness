# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — Spike build cache key

"""Bind the Spike cache key to the build's own inputs on the actual test workflow."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest

from conftest import REPOSITORY_ROOT
from spike_cache_key import RECIPE_STEPS, main, spike_cache_key

if TYPE_CHECKING:
    from pathlib import Path

    from conftest import RunTool

WORKFLOW = REPOSITORY_ROOT / ".github" / "workflows" / "reusable-tests.yml"
COMPILERS = "gcc (Ubuntu 15.2.0) 15.2.0\ng++ (Ubuntu 15.2.0) 15.2.0"


def _actual() -> str:
    """Return the actual test workflow text.

    Returns
    -------
    str
        The reusable test workflow as committed.
    """
    return WORKFLOW.read_text(encoding="utf-8")


def test_actual_workflow_key_names_the_image_and_two_digests() -> None:
    """The key is the image, a compiler digest prefix and the recipe digest."""
    key = spike_cache_key(_actual(), "ubuntu26", COMPILERS)
    assert re.fullmatch(r"spike-ubuntu26-[0-9a-f]{16}-[0-9a-f]{64}", key)
    assert key == spike_cache_key(_actual(), "ubuntu26", COMPILERS)
    assert key != spike_cache_key(_actual(), "ubuntu24", COMPILERS)
    assert key != spike_cache_key(_actual(), "ubuntu26", COMPILERS.replace("15.2.0", "15.3.0"))


def test_edits_outside_the_build_keep_the_key() -> None:
    """An action update or another step leaves the cached build valid."""
    text = _actual()
    pin = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"
    assert pin in text
    edited = text.replace(pin, "actions/upload-artifact@" + "0" * 40)
    edited = edited.replace("run: make run-uio", "run: make run-uio --keep-going")
    assert edited != text
    assert spike_cache_key(edited, "ubuntu26", COMPILERS) == spike_cache_key(
        text, "ubuntu26", COMPILERS
    )


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("7ab2efd6785e847c6d13d810c0b25b7c9c26bd21", "0" * 40),
        ("libboost-dev=1.90.0.1ubuntu3", "libboost-dev=1.90.0.1ubuntu4"),
        ("build/amp-ci/spike-build\n", "build/amp-ci/spike-build-2\n"),
    ],
)
def test_build_inputs_change_the_key(old: str, new: str) -> None:
    """The pinned commit, a pinned package and the build location each bind the key."""
    text = _actual()
    assert old in text
    edited = text.replace(old, new)
    assert spike_cache_key(edited, "ubuntu26", COMPILERS) != spike_cache_key(
        text, "ubuntu26", COMPILERS
    )


@pytest.mark.parametrize("damage", ["missing", "duplicate", "no-run", "no-shard"])
def test_an_unidentifiable_recipe_refuses(damage: str) -> None:
    """Each recipe step must exist exactly once with a run script in the shard job."""
    text = _actual()
    anchor = "      - name: Check the restored or built Spike simulator"
    if damage == "missing":
        text = text.replace(f"name: {RECIPE_STEPS[1]}", "name: Something else")
    elif damage == "duplicate":
        text = text.replace(anchor, f"      - name: {RECIPE_STEPS[1]}\n        run: echo\n{anchor}")
    elif damage == "no-run":
        text = text.replace(f"name: {RECIPE_STEPS[0]}", "name: Something else")
        uses = f"actions/checkout@{'0' * 40}"
        text = text.replace(
            anchor, f"      - name: {RECIPE_STEPS[0]}\n        uses: {uses}\n{anchor}"
        )
    else:
        text = text.replace("\n  shard:\n", "\n  shards:\n")
    with pytest.raises(ValueError, match="Spike recipe"):
        spike_cache_key(text, "ubuntu26", COMPILERS)


@pytest.mark.parametrize("image", ["", "ubuntu 26"])
def test_an_unnamed_image_refuses(image: str) -> None:
    """A key without a single-word runner image could be shared across images."""
    with pytest.raises(ValueError, match="runner image"):
        spike_cache_key(_actual(), image, COMPILERS)


def test_command_line_prints_the_step_output(run_tool: RunTool) -> None:
    """The command prints ``key=`` for ``GITHUB_OUTPUT`` from the actual workflow."""
    result = run_tool(
        "spike_cache_key",
        "--workflow",
        str(WORKFLOW),
        "--image",
        "ubuntu26",
        "--compilers",
        COMPILERS,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"key={spike_cache_key(_actual(), 'ubuntu26', COMPILERS)}\n"


def test_command_line_refuses_unreadable_or_invalid_workflows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing file, malformed YAML and a duplicate key all exit with two."""
    duplicate = tmp_path / "duplicate.yml"
    duplicate.write_text("jobs: {}\njobs: {}\n", encoding="utf-8")
    malformed = tmp_path / "malformed.yml"
    malformed.write_text("jobs: [\n", encoding="utf-8")
    for path in (tmp_path / "absent.yml", malformed, duplicate):
        arguments = ["--workflow", str(path), "--image", "ubuntu26", "--compilers", COMPILERS]
        assert main(arguments) == 2
    assert capsys.readouterr().err.count("spike-cache-key: FAIL ") == 3
