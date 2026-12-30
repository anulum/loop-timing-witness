# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — installation of pinned system packages

"""Run the package installer with the real ``apt-get`` against a slow local archive.

``Debug::pkgDPkgPM`` makes ``apt-get`` print the ``dpkg`` commands instead of
running them, so the tests need no root and change nothing on the host. It writes
them to the standard error.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Final

import pytest

from conftest import REPOSITORY_ROOT

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

SCRIPT: Final = REPOSITORY_ROOT / "tools" / "install_packages.sh"
PACKAGE: Final = "witness-sample_1.0_all.deb"
CONTROL: Final = (
    "Package: witness-sample\nVersion: 1.0\nArchitecture: all\n"
    "Maintainer: Loop Timing Witness <protoscience@anulum.li>\nDescription: sample\n"
)


class Archive(ThreadingHTTPServer):
    """Serve one package index and one package, the package slowly at first.

    Parameters
    ----------
    files
        Content by file name.
    slow
        Number of package requests that receive one byte every 50 ms.
    """

    daemon_threads = True

    def __init__(self, files: dict[str, bytes], slow: int) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.files = files
        self.slow = slow
        self.packages = 0
        self.closing = threading.Event()


class _Handler(BaseHTTPRequestHandler):
    """Answer a request of ``apt-get`` from the archive."""

    server: Archive

    def do_GET(self) -> None:
        """Send a file at once, or byte by byte while the archive is slow."""
        name = self.path.rsplit("/", 1)[-1]
        body = self.server.files.get(name)
        if body is None:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        slow = False
        if name == PACKAGE:
            self.server.packages += 1
            slow = self.server.packages <= self.server.slow
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not slow:
            self.wfile.write(body)
            return
        try:
            for value in body:
                self.wfile.write(bytes([value]))
                self.wfile.flush()
                if self.server.closing.wait(0.05):
                    return
        except OSError:
            return

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:
        """Count nothing and print nothing: the output of the test stays clean.

        Parameters
        ----------
        code
            Status of the answer.
        size
            Size of the answer.
        """
        del code, size


@pytest.fixture
def files(tmp_path: Path) -> dict[str, bytes]:
    """Build the sample package and its index.

    Parameters
    ----------
    tmp_path
        Folder of the test.

    Returns
    -------
    dict[str, bytes]
        Content of the archive by file name.
    """
    tree = tmp_path / "sample"
    (tree / "DEBIAN").mkdir(parents=True)
    (tree / "DEBIAN").chmod(0o755)
    (tree / "DEBIAN" / "control").write_text(CONTROL, encoding="utf-8")
    target = tmp_path / PACKAGE
    subprocess.run(
        ["dpkg-deb", "--build", "--root-owner-group", str(tree), str(target)],
        check=True,
        capture_output=True,
    )
    body = target.read_bytes()
    index = (
        f"{CONTROL}Filename: ./{PACKAGE}\nSize: {len(body)}\n"
        f"SHA256: {hashlib.sha256(body).hexdigest()}\n"
    )
    return {PACKAGE: body, "Packages": index.encode()}


def _environment(folder: Path, address: str) -> dict[str, str]:
    """Return an environment in which ``apt-get`` knows only the local archive.

    Parameters
    ----------
    folder
        Folder for the state of ``apt-get``.
    address
        Address of the local archive.

    Returns
    -------
    dict[str, str]
        Environment with ``APT_CONFIG``.
    """
    for name in ("etc/apt.conf.d", "etc/preferences.d", "etc/sources.list.d", "etc/trusted.gpg.d"):
        (folder / name).mkdir(parents=True)
    for name in ("state/lists/partial", "cache/archives/partial", "log"):
        (folder / name).mkdir(parents=True)
    (folder / "state" / "status").touch()
    (folder / "etc" / "sources.list").write_text(
        f"deb [trusted=yes] {address} ./\n", encoding="utf-8"
    )
    settings = {
        "Dir::Etc": folder / "etc",
        "Dir::State": folder / "state",
        "Dir::State::status": folder / "state" / "status",
        "Dir::Cache": folder / "cache",
        "Dir::Log": folder / "log",
        "Debug::NoLocking": "1",
        "Debug::pkgDPkgPM": "1",
        "Acquire::Languages": "none",
        "APT::Architecture": "amd64",
    }
    configuration = folder / "apt.conf"
    configuration.write_text(
        "".join(f'{name} "{value}";\n' for name, value in settings.items()), encoding="utf-8"
    )
    kept = {key: value for key, value in os.environ.items() if not key.lower().endswith("_proxy")}
    return kept | {"APT_CONFIG": str(configuration), "LC_ALL": "C"}


@pytest.fixture
def archive(files: dict[str, bytes]) -> Iterator[Archive]:
    """Serve the sample package on this host.

    Parameters
    ----------
    files
        Content of the archive.

    Yields
    ------
    Archive
        The running server.
    """
    server = Archive(files, slow=0)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield server
    server.closing.set()
    server.shutdown()
    thread.join()
    server.server_close()


def _install(
    environment: dict[str, str], seconds: int, *packages: str
) -> subprocess.CompletedProcess[str]:
    """Run the installer.

    Parameters
    ----------
    environment
        Environment of the process.
    seconds
        Time limit of one download attempt.
    packages
        Pinned packages.

    Returns
    -------
    subprocess.CompletedProcess[str]
        The finished process.
    """
    return subprocess.run(
        [str(SCRIPT), *packages],
        env=environment | {"PACKAGE_DOWNLOAD_SECONDS": str(seconds)},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def environment(archive: Archive, tmp_path: Path) -> dict[str, str]:
    """Return an environment whose ``apt-get`` has read the index of the archive.

    Parameters
    ----------
    archive
        The local archive.
    tmp_path
        Folder of the test.

    Returns
    -------
    dict[str, str]
        Environment for the installer.
    """
    prepared = _environment(tmp_path / "apt", f"http://127.0.0.1:{archive.server_port}/")
    update = subprocess.run(
        ["apt-get", "update"], env=prepared, capture_output=True, text=True, check=False
    )
    assert update.returncode == 0, update.stderr
    return prepared


def test_a_slow_download_starts_again_and_the_package_is_installed(
    archive: Archive, environment: dict[str, str]
) -> None:
    """A second connection replaces the slow one, and the installation needs no third."""
    archive.slow = 1
    result = _install(environment, 5, "witness-sample=1.0")
    assert result.returncode == 0, result.stderr
    assert archive.packages == 2
    assert "attempt 1 of 3" in result.stderr
    assert "attempt 2 of 3" not in result.stderr
    assert re.search(rf"dpkg .*--unpack .*/{re.escape(PACKAGE)}", result.stderr)


def test_a_download_that_stays_slow_fails_without_an_installation(
    archive: Archive, environment: dict[str, str]
) -> None:
    """Three slow attempts end the step, and ``dpkg`` is never reached."""
    archive.slow = 1000
    result = _install(environment, 1, "witness-sample=1.0")
    assert result.returncode == 1
    assert "attempt 3 of 3" in result.stderr
    assert "dpkg " not in result.stderr


def test_an_unknown_version_is_refused(environment: dict[str, str]) -> None:
    """A pin that the archive does not hold ends the step."""
    result = _install(environment, 60, "witness-sample=2.0")
    assert result.returncode == 1
    assert "'2.0' for 'witness-sample' was not found" in result.stderr


@pytest.mark.parametrize("packages", [(), ("witness-sample",), ("witness-sample=1.0", "other=")])
def test_only_pinned_packages_are_accepted(packages: tuple[str, ...]) -> None:
    """The installer refuses an empty list and a name without a version."""
    result = _install(dict(os.environ), 60, *packages)
    assert result.returncode == 2
    assert "usage: install_packages.sh NAME=VERSION..." in result.stderr
