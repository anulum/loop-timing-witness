# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — source documentation and native API website

"""Render publishable Markdown and language-native API documentation for Pages.

Only Git-publishable documents and assets enter the site. Python's own pydoc
renders the installed package; Doxygen and Rustdoc output must already exist.
Missing native documentation refuses the build instead of silently dropping a
maintained language. The website carries the actual source revision and hashes.
Repository paths in Python references are relative to the source tree.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import importlib
import inspect
import json
import os
import pkgutil
import pydoc
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote, urlsplit, urlunsplit

from markdown_it import MarkdownIt

from check_documentation import NOT_SLUG_CHARACTER, audit
from repository_files import candidate_files

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/anulum/loop-timing-witness"
ASSET_SUFFIXES = frozenset({".webp", ".png", ".svg", ".pdf", ".jpg"})


class DocumentationRefusedError(ValueError):
    """A deliberately authored refusal of incomplete documentation input."""


class RepositoryTextDoc(pydoc.TextDoc):
    """Format resolved checkout-local paths before pydoc abbreviates them."""

    def _path_value(self, value: object) -> object:
        """Resolve only absolute defaults when deciding repository containment."""
        if isinstance(value, Path) and value.is_absolute():
            resolved = value.resolve()
            if resolved.is_relative_to(ROOT):
                return resolved.relative_to(ROOT)
        return value

    def repr(self, value: object) -> str:
        """Describe a value with checkout-local paths relative to the repository.

        Parameters
        ----------
        value
            Actual Python API default or module data value.

        Returns
        -------
        str
            Pydoc representation, retaining external paths and other values.
        """
        return super().repr(self._path_value(value))

    def docroutine(
        self,
        value: object,
        name: str | None = None,
        mod: str | None = None,
        cl: object = None,
        homecls: object = None,
    ) -> str:
        """Retain native routine documentation with relative checkout-local defaults.

        Parameters
        ----------
        value
            Actual routine supplied by pydoc's module traversal.
        name
            Display name, or the routine's own name.
        mod
            Owning module name used by pydoc.
        cl
            Class context when documenting a method.
        homecls
            Class which defines the method, when applicable.

        Returns
        -------
        str
            Native pydoc text with only resolved internal Path defaults rebased.
            Unsupported signatures retain pydoc's original fallback text.
        """
        reference = super().docroutine(value, name, mod, cl, homecls)
        if not callable(value):
            return reference
        try:
            signature = inspect.signature(value)
        except TypeError, ValueError:
            return reference
        for parameter in signature.parameters.values():
            default: object = parameter.default
            relative = self._path_value(default)
            if relative is not default:
                reference = reference.replace(repr(default), repr(relative), 1)
        return reference


STYLE = """:root{color-scheme:light dark;
--bg:#fafbfc;
--fg:#172b40;
--muted:#526778;
--line:#dbe3eb;
--link:#12669d}
@media(prefers-color-scheme:dark){:root{--bg:#0b1520;
--fg:#d9e6ef;
--muted:#96acbd;
--line:#263b4c;
--link:#7ecdec}}
*{box-sizing:border-box}
body{margin:0;
background:var(--bg);
color:var(--fg);
font:17px/1.7 system-ui,sans-serif}
header{border-bottom:1px solid var(--line);
padding:1rem max(1rem,calc((100vw - 1050px)/2));
display:flex;
gap:1rem;
flex-wrap:wrap}
header a{font-size:.9rem;
white-space:nowrap}
main{max-width:1050px;
margin:auto;
overflow-wrap:anywhere;
padding:2rem 1.5rem 5rem}
a{color:var(--link);
text-decoration:none}
a:hover{text-decoration:underline}
h1,h2,h3{line-height:1.3}
h1{font-size:2.3rem}
h2{margin-top:2.3rem;
border-bottom:1px solid var(--line);
padding-bottom:.5rem}
img{max-width:100%;
height:auto;
border-radius:12px}
table{border-collapse:collapse;
display:block;
overflow-x:auto}
th,td{border:1px solid var(--line);
padding:.5rem .8rem;
text-align:left}
pre{border:1px solid var(--line);
border-radius:8px;
padding:1.2rem;
overflow:auto;
font-size:.86rem;
line-height:1.6}
code{font-size:.9em}
header img{vertical-align:middle;
border-radius:0}
.brand-logos{display:flex;
flex-wrap:wrap;
gap:1rem;
align-items:center;
margin-bottom:1rem}
.brand-logos img{max-height:64px;
width:auto;
border-radius:0}
footer{color:var(--muted);
border-top:1px solid var(--line);
margin-top:3rem;
padding-top:1rem;
font-size:.8rem}
"""


def destination(relative: str) -> Path:
    """Map a repository Markdown path to its website page.

    Parameters
    ----------
    relative
        Publishable repository-relative Markdown path.

    Returns
    -------
    Path
        Website-relative HTML path; the root README is the landing page.
    """
    return Path("index.html") if relative == "README.md" else Path(relative).with_suffix(".html")


def rewrite_link(target: str, source: Path, documents: set[str]) -> str:
    """Keep fragments and assets while resolving source links to rendered pages.

    Parameters
    ----------
    target
        Original Markdown link or image URL.
    source
        Repository-relative source document.
    documents
        Exact publishable Markdown inventory.

    Returns
    -------
    str
        Website-relative page URL or canonical source URL.
    """
    for prefix in (
        REPOSITORY + "/blob/main/",
        "https://raw.githubusercontent.com/anulum/loop-timing-witness/main/",
    ):
        if target.startswith(prefix):
            target = target.removeprefix(prefix)
            source = Path("README.md")
            break
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or not parts.path:
        return target
    resolved = (ROOT / source.parent / unquote(parts.path)).resolve().relative_to(ROOT).as_posix()
    if resolved in documents:
        page = destination(resolved)
        path = os.path.relpath(page, destination(source.as_posix()).parent)
        return urlunsplit(("", "", path, parts.query, parts.fragment))
    if Path(resolved).suffix in ASSET_SUFFIXES:
        return target
    return urlunsplit(
        (
            "https",
            "github.com",
            "/anulum/loop-timing-witness/"
            + ("tree" if (ROOT / resolved).is_dir() else "blob")
            + "/main/"
            + resolved,
            parts.query,
            parts.fragment,
        )
    )


class SourceRevision(NamedTuple):
    """The commit that a website is built from.

    Attributes
    ----------
    commit
        Full SHA of the commit.
    year
        Year of the commit, the end year of the notice on each page. The same
        source therefore gives the same pages in every later year.
    """

    commit: str
    year: int


def _licence_line(source: SourceRevision) -> str:
    """Return the visible copyright and licence line of every page footer.

    The provenance header of the rendered Markdown sources stays in HTML
    comments, so this footer line is where a reader sees the licence.

    Parameters
    ----------
    source
        Commit whose licence text the line links to, with its year.

    Returns
    -------
    str
        HTML fragment with the copyright holder, the linked licence, the
        commercial licence offer and the contact addresses.
    """
    commit, year = source
    return (
        f"© Concepts 1996–{year} and code 2020–{year} Miroslav Šotek. "
        "All rights reserved. "
        f'Licensed under <a href="{REPOSITORY}/blob/{commit}/LICENSE">AGPL-3.0-or-later</a>; '
        "a commercial licence is available. "
        '<a href="https://www.anulum.li">www.anulum.li</a> | '
        '<a href="mailto:protoscience@anulum.li">protoscience@anulum.li</a>'
    )


def write_page(
    output: Path, relative: Path, title: str, content: str, source: SourceRevision
) -> None:
    """Write a self-contained page with navigation and source provenance.

    Parameters
    ----------
    output
        Exclusive website directory.
    relative
        Page path inside that directory.
    title
        Plain text page title.
    content
        Rendered repository content or escaped native API text.
    source
        Commit that the page is built from.
    """
    prefix = os.path.relpath(Path(), relative.parent)
    links = {
        "Overview": "index.html",
        "Host analysis": "docs/HOST_ANALYSIS.html",
        "AMP simulation": "docs/AMP_SIMULATION.html",
        "Validation": "VALIDATION.html",
        "Python API": "api/python/loop_timing_witness.html",
        "Rust API": "api/rust/witness_controller/index.html",
        "Rust analysis API": "api/rust/witness_analysis/index.html",
        "C/C++ API": "api/c/index.html",
    }
    navigation = " ".join(f'<a href="{prefix}/{url}">{label}</a>' for label, url in links.items())
    brand = (
        f'<a href="{prefix}/index.html" aria-label="Loop Timing Witness overview">'
        f'<img src="{prefix}/docs/assets/anulum_logo.png" alt="Anulum" width="32" height="32"></a>'
    )
    logos = (
        '<div class="brand-logos">'
        f'<img src="{prefix}/docs/assets/anulum_logo_company.jpg" alt="Anulum">'
        f'<img src="{prefix}/docs/assets/fortis_studio_logo.jpg" alt="Fortis Studio"></div>'
    )
    commit = source.commit
    page = output / relative
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{html.escape(title)} — Loop Timing Witness</title><style>{STYLE}</style>"
        f"</head><body><header>{brand} {navigation}</header><main>{content}"
        f'<footer>{logos}Source: <a href="{REPOSITORY}/tree/{commit}">{commit[:12]}</a>. '
        "Simulation software and planned hardware instrument; no board qualification is claimed."
        f"<p>{_licence_line(source)}</p>"
        "</footer></main></body></html>\n",
        encoding="utf-8",
    )


def render_document(
    name: str, documents: set[str], renderer: MarkdownIt, output: Path, revision: SourceRevision
) -> None:
    """Render a publishable document with stable heading anchors and resolved links.

    Parameters
    ----------
    name
        Repository-relative Markdown source path.
    documents
        Exact publishable Markdown inventory.
    renderer
        Configured CommonMark renderer.
    output
        Exclusive website directory.
    revision
        Commit that the page is built from.
    """
    source = Path(name)
    tokens = renderer.parse((ROOT / source).read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for index, token in enumerate(tokens):
        if token.type == "heading_open":
            heading = tokens[index + 1].content.replace("`", "")
            base = NOT_SLUG_CHARACTER.sub("", heading.lower()).replace(" ", "-")
            seen = counts.get(base, 0)
            token.attrSet("id", base if seen == 0 else f"{base}-{seen}")
            counts[base] = seen + 1
        for child in token.children or []:
            for attribute in ("href", "src"):
                target = child.attrGet(attribute)
                if target is not None:
                    child.attrSet(attribute, rewrite_link(str(target), source, documents))
    rendered = renderer.renderer.render(tokens, renderer.options, {})
    write_page(output, destination(name), source.stem, rendered, revision)


def _copy_assets(paths: list[str], output: Path) -> None:
    """Copy every tracked image and PDF asset to the same path in the site.

    Parameters
    ----------
    paths
        Tracked repository paths.
    output
        Site directory.
    """
    for name in paths:
        if Path(name).suffix in ASSET_SUFFIXES:
            asset = output / name
            asset.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, asset)


def _python_reference(output: Path, revision: SourceRevision) -> list[str]:
    """Write one plain-text reference page for every module of the package.

    Parameters
    ----------
    output
        Site directory.
    revision
        Source commit shown on each page.

    Returns
    -------
    list[str]
        Names of the documented modules, the package first.
    """
    package = importlib.import_module("loop_timing_witness")
    modules = [
        package.__name__,
        *(item.name for item in pkgutil.walk_packages(package.__path__, package.__name__ + ".")),
    ]
    reference_renderer = RepositoryTextDoc()
    for name in modules:
        module = importlib.import_module(name)
        reference = pydoc.plain(pydoc.render_doc(module, renderer=reference_renderer)).replace(
            f"\nFILE\n    {ROOT}{os.sep}", "\nFILE\n    "
        )
        content = (
            f"<h1>{html.escape(name)}</h1>"
            "<p>Repository paths are shown relative to the source tree.</p>"
            f"<pre>{html.escape(reference)}</pre>"
        )
        write_page(output, Path("api/python") / (name + ".html"), name, content, revision)
    return modules


def _write_provenance(
    output: Path, revision: str, documents: list[str], modules: list[str]
) -> None:
    """Write the site provenance with the digest of every published file.

    Parameters
    ----------
    output
        Completed site directory.
    revision
        Source commit.
    documents
        Sorted rendered Markdown documents.
    modules
        Documented Python modules.
    """
    manifest = {
        "source_revision": revision,
        "documents": documents,
        "python_api_modules": modules,
        "native_api": ["c", "witness_analysis", "witness_controller", "witness_amp_rust_kernel"],
        "files": {
            str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(output.rglob("*"))
            if path.is_file()
        },
    }
    (output / "site-provenance.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def build(output: Path) -> None:
    """Build all public documents and actual package/native API references.

    Parameters
    ----------
    output
        New exclusive output directory; existing paths are refused.

    Raises
    ------
    DocumentationRefusedError
        If source links are invalid or a required native reference is missing.
    OSError
        If output creation or a source read fails.
    """
    native = ROOT / "build/native-api"
    findings = audit(ROOT)
    if findings:
        message = "invalid source documentation; run tools/check_documentation.py"
        raise DocumentationRefusedError(message)
    required = [
        native / "c/html/index.html",
        native / "rust/doc/witness_analysis/index.html",
        native / "rust/doc/witness_controller/index.html",
        native / "rust/doc/witness_amp_rust_kernel/index.html",
    ]
    if not all(path.is_file() for path in required):
        message = "required C/C++ and Rust API references are missing; run make native-api"
        raise DocumentationRefusedError(message)
    shown = ["git", "show", "--no-patch", "--format=%H %cs", "HEAD"]
    commit, date = subprocess.check_output(shown, cwd=ROOT, text=True).split()
    revision = SourceRevision(commit, int(date[:4]))
    output.mkdir(parents=True, exist_ok=False)
    paths = candidate_files(ROOT)
    documents = {name for name in paths if name.endswith(".md")}
    renderer = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    for name in sorted(documents):
        render_document(name, documents, renderer, output, revision)
    _copy_assets(paths, output)
    modules = _python_reference(output, revision)
    shutil.copytree(native / "c/html", output / "api/c")
    shutil.copytree(native / "rust/doc", output / "api/rust")
    (output / ".nojekyll").write_text("", encoding="utf-8")
    _write_provenance(output, revision.commit, sorted(documents), modules)


def main(argv: list[str] | None = None) -> int:
    """Build the website through its public command line and fail on missing input.

    Parameters
    ----------
    argv
        Explicit arguments or the process arguments.

    Returns
    -------
    int
        Zero on a complete build, one on an input, native-tool or output failure.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new website directory")
    args = parser.parse_args(argv)
    try:
        build(args.output)
    except DocumentationRefusedError as error:
        print(f"documentation-site: FAIL: {error}", file=sys.stderr)
        return 1
    except OSError, ValueError, subprocess.CalledProcessError:
        print("documentation-site: FAIL: could not read inputs or create output", file=sys.stderr)
        return 1
    print(f"documentation-site: PASS: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
