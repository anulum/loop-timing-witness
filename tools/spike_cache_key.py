# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — Spike build cache key

"""Print the cache key of the exact Spike build used by the hosted test shards.

The key binds the runner image, the compilers, the shard job's environment and
the text of exactly the two steps that install the build's packages and build
Spike. An edit elsewhere in the workflow, such as an action update, keeps the
cached build; any change to the build's own inputs replaces it.

The command prints ``key=<key>`` for ``GITHUB_OUTPUT`` and exits with two when
the workflow cannot be read or its recipe steps cannot be identified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from audit_workflows import load_workflow

if TYPE_CHECKING:
    from collections.abc import Sequence

RECIPE_STEPS: Final = (
    "Install pinned RTL, RV64, device-tree, Spike and native dependencies",
    "Build the exact original Spike simulator and SDK",
)


def _recipe(workflow: dict[str, Any]) -> list[object]:
    """Return the shard job's environment and the run script of each recipe step.

    Parameters
    ----------
    workflow
        Parsed test workflow.

    Returns
    -------
    list[object]
        The environment mapping followed by the recipe steps' scripts in order.

    Raises
    ------
    ValueError
        If the shard job is missing or a recipe step is not present exactly
        once with a run script.
    """
    jobs = workflow.get("jobs")
    job = jobs.get("shard") if isinstance(jobs, dict) else None
    steps = job.get("steps") if isinstance(job, dict) else None
    if not isinstance(job, dict) or not isinstance(steps, list):
        message = "The Spike recipe needs the shard job's steps."
        raise ValueError(message)
    recipe: list[object] = [job.get("env", {})]
    for name in RECIPE_STEPS:
        matches = [step for step in steps if isinstance(step, dict) and step.get("name") == name]
        if len(matches) != 1 or not isinstance(matches[0].get("run"), str):
            message = f"The Spike recipe needs exactly one {name!r} step with a run script."
            raise ValueError(message)
        recipe.append(matches[0]["run"])
    return recipe


def spike_cache_key(text: str, image: str, compilers: str) -> str:
    """Return the Spike cache key for one workflow text, runner image and compilers.

    Parameters
    ----------
    text
        Test workflow YAML.
    image
        Runner image identity (``ImageOS``), one word.
    compilers
        Version lines of the C and C++ compilers that build Spike.

    Returns
    -------
    str
        ``spike-<image>-<compiler digest prefix>-<recipe digest>``.

    Raises
    ------
    ValueError
        If the image is not one word, or the recipe cannot be identified.
    """
    if not re.fullmatch(r"[A-Za-z0-9._]+", image):
        message = "The Spike cache key needs a one-word runner image."
        raise ValueError(message)
    recipe = json.dumps(
        _recipe(load_workflow(text)), sort_keys=True, ensure_ascii=False, allow_nan=False
    )
    compiler_digest = hashlib.sha256(compilers.encode("utf-8")).hexdigest()[:16]
    recipe_digest = hashlib.sha256(recipe.encode("utf-8")).hexdigest()
    return f"spike-{image}-{compiler_digest}-{recipe_digest}"


def main(argv: Sequence[str] | None = None) -> int:
    """Print the step output line for one workflow.

    Parameters
    ----------
    argv
        Command arguments; defaults to this process's arguments.

    Returns
    -------
    int
        Zero on success, two when the key cannot be derived.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--compilers", required=True)
    args = parser.parse_args(argv)
    try:
        key = spike_cache_key(args.workflow.read_text(encoding="utf-8"), args.image, args.compilers)
    except (OSError, ValueError) as exc:
        print(f"spike-cache-key: FAIL {exc}", file=sys.stderr)
        return 2
    print(f"key={key}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
