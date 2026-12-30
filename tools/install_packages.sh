#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# Loop Timing Witness — installation of pinned system packages
#
# Install exact Ubuntu packages and leave a slow download early.
#
# apt-get ends a connection that is idle, but not one that is only slow. The
# packages are therefore fetched first, in up to three attempts with a time
# limit each. A new attempt opens a new connection and keeps the finished
# files. The installation afterwards uses only what was fetched.
set -euo pipefail

usage() {
  echo "usage: install_packages.sh NAME=VERSION..." >&2
  exit 2
}

[ "$#" -gt 0 ] || usage
for package; do
  [[ $package == ?*=?* ]] || usage
done

readonly limit=${PACKAGE_DOWNLOAD_SECONDS:-600}
readonly options=(--no-install-recommends --yes)
for attempt in 1 2 3; do
  if timeout "$limit" apt-get install --download-only "${options[@]}" "$@"; then
    exec apt-get install --no-download "${options[@]}" "$@"
  fi
  echo "install_packages: download attempt $attempt of 3 failed or took longer than $limit s" >&2
done
exit 1
