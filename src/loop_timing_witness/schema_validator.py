# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — schema validator whose patterns end where the text ends

r"""Validate JSON Schema Draft 2020-12 with a ``$`` that is only the end of the text.

Python's ``re`` also lets ``$`` match before one final line feed, so
``jsonschema`` accepts ``"run-1\n"`` for ``^[a-z0-9-]+$``. JSON Schema patterns
follow ECMA-262, where ``$`` is the end of the text. :data:`SchemaValidator`
reads the published patterns in that sense; the schema files and the refusals,
which quote the pattern, keep their text.

A subschema with its own ``$schema`` member leaves this validator, because
``jsonschema`` then selects the one registered for that dialect.
"""

from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING, Any, Final

from jsonschema import Draft202012Validator, ValidationError
from jsonschema.validators import create

if TYPE_CHECKING:
    from collections.abc import Iterator

    from jsonschema.protocols import Validator

# An escaped character, a bracketed class, or a dollar that is an anchor.
_TOKEN: Final = re.compile(r"\\.|\[\^?\]?(?:\\.|[^\]\\])*\]|\$", re.DOTALL)


@functools.lru_cache(maxsize=64)
def _compiled(pattern: str) -> re.Pattern[str]:
    r"""Compile a schema pattern with every anchor ``$`` read as ``\Z``.

    Parameters
    ----------
    pattern
        Pattern as the schema writes it.

    Returns
    -------
    re.Pattern[str]
        Compiled pattern.
    """
    return re.compile(_TOKEN.sub(lambda token: r"\Z" if token[0] == "$" else token[0], pattern))


def _pattern(
    _validator: Validator, pattern: str, instance: object, _schema: object
) -> Iterator[ValidationError]:
    """Check the ``pattern`` keyword.

    Parameters
    ----------
    _validator
        Validator that reads the schema.
    pattern
        Pattern as the schema writes it.
    instance
        Validated value.
    _schema
        Schema that holds the keyword.

    Yields
    ------
    ValidationError
        The refusal of a text without a match, in the words of ``jsonschema``.
    """
    if isinstance(instance, str) and _compiled(pattern).search(instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


_KEYWORDS: Final[dict[str, Any]] = {**Draft202012Validator.VALIDATORS, "pattern": _pattern}
SchemaValidator: Final = create(meta_schema=Draft202012Validator.META_SCHEMA, validators=_KEYWORDS)
