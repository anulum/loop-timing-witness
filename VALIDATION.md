<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
Loop Timing Witness — validation
-->

# Validation

## Per-run latency jitter

`tests/test_latency_jitter.py` exercises the public API and analyser command with real
Icarus-produced CONTROL and COMPUTE streams. It verifies Type-7 quantiles, zero variation,
raw signed/absolute pair reconstruction, unit conversion and provenance across JSON, CSV
and SVG. Hash-bound timestamp and missing-event controls verify decreasing latency,
missing middle and final endpoints, empty samples and warm-up boundaries. Installed wheel
and source-archive consumers also check the jitter artefacts. These are software and
simulation checks; physical jitter and pooled repeated-run qualification remain absent.

## Installed Python distribution

`make python-package-tests` prepares binary runtime wheels using the hashes in
`requirements-runtime.txt`, then runs `tests/test_python_distribution.py`. The test builds the
canonical wheel and source archive through the pinned Flit backend. A wheel rebuilt from the
archive must contain the same files and bytes as the direct wheel. Each artifact is installed
offline into a fresh environment with the complete hashed runtime dependency set.

The consumer runs outside the checkout. Its public `load_run` and `build_report` API and
`loop-timing-witness-analyze` command analyse binary events produced by the real Icarus capture
path and must agree with repository analysis. An altered event digest must fail without creating
a report directory. Installed import origin, packaged schemas and the typing marker are checked.
The CI test job prepares the same hashed wheelhouse before pytest; no package-registry upload is
performed. `WITNESS_PYTHON_WHEELHOUSE` may select an existing wheelhouse for offline verification.

Every gate that exists in this repository, with its exact scope. No board instrument exists, so no
board measurement is validated; these gates validate repository infrastructure, the internal
consistency of the measurement contracts, the RTL-simulation-to-host-analysis path and the
truthfulness of the `architecture_only` state.

## Environment

The [`container/Dockerfile`](container/Dockerfile) definition reproduces this environment away
from the hosted runners: Ubuntu 26.04 pinned by image digest, the exact apt packages the
workflows pin, Python 3.15.2 (python-build-standalone 20261026), Rust 1.100.0 with the CI
components and targets, and Go 1.27.4. Each download is checked against its recorded SHA-256
before use, and `tests/test_container_definition.py` keeps every pin equal to the workflows'.
It runs as the image's unprivileged `ubuntu` user. A run that needs a real-time priority passes
it in, as the hosted step does with `prlimit`:

```bash
docker build -t loop-timing-witness-dev container
docker run --rm --ulimit rtprio=1:1 -v "$PWD":/work loop-timing-witness-dev make venv preflight
```

On a host slower than the reference profile, set `WITNESS_HOST_TIMEOUT_SCALE` (see
[Host-derived limits](#host-derived-limits)).

- Python 3.15 in `.venv`, created by `make venv` from `requirements-dev.txt`, which pins every
  development package with its hashes and is installed with `pip install --require-hashes`.
  PyYAML publishes no CPython 3.15 wheel, so it is built from its hashed source distribution
  without build isolation: `make venv` first installs the hash-pinned setuptools of
  `requirements-build.txt`, and `PYYAML_FORCE_LIBYAML=0` builds the same pure-Python package
  on every host.
- Flit Core 4.2.0 is the hash-pinned Python distribution build backend in the same development
  lock, with the current complete-chain upload cut-off recorded in both lock headers.
- Icarus Verilog 12.0 (`iverilog` and `vvp`), Ubuntu 26.04 package `12.0-3`, to compile the
  synthesizable capture and buffered witness modules and produce binary event files consumed by
  the host CLI tests. The reusable test workflow installs that exact package through Ubuntu's signed APT
  repositories and prints both tool versions. A missing simulator fails the tests; simulation
  is not evidence of board acceptance.
- Rust 1.100.0 (Cargo, rustfmt, Clippy and matching LLVM profiling tools), installed explicitly with rustup in native CI jobs.
  The repository's `rust-toolchain.toml` pins the compiler, rustfmt and Clippy in relocated checkouts;
  source enrolment rejects drift between this pin and each maintained crate's Rust version.
  C uses GNU 128-bit integers and strict GCC compilation with all warnings as errors.
  Tool versions are printed by the jobs. The controller kernels have no third-party native dependencies.
- The hosted workflows run on `ubuntu-26.04`. GCC 15.2 (`gcc`, `g++`) builds the native code, and
  the RV64 firmware uses `riscv64-linux-gnu-gcc-15` 15.2.
- Verilator 5.032 (`verilator`), Ubuntu 26.04 package `5.032-1`, builds the native controller
  against the production AXI top. C++17 and Linux headers are required for the native adapters.
  The neural source contracts keep the Verilator 5.020 and g++ 13.3 identities of the acquisitions
  they describe; the runner's toolchain does not change them.
- The [dedicated-hart ISA capture tests](docs/AMP_SIMULATION.md) require actual Spike execution,
  matching original source/generated headers, both production RTL plugins and a publicly built
  RV64 firmware image. The plugin uses C++20; firmware uses the freestanding RV64IMAC/Zicsr/Zifencei
  ABI. Supply `WITNESS_SPIKE`, `WITNESS_SPIKE_SOURCE`, `WITNESS_SPIKE_BUILD`,
  `WITNESS_SPIKE_PLUGIN`, `WITNESS_SPIKE_THERMAL_PLUGIN` and `WITNESS_AMP_IMAGE` explicitly.
  `dtc` compiles the retained original topology. Missing actual dependencies fail these tests.
  Host library paths must expose the selected actual RV64 compiler dependencies. Native Make
  builds retain complete `-MD` source/system/SDK header records and exclusive plugin build
  receipts. Image verification records the actual driver, frontend, collect2, assembler and
  linker identities; source/receipt drift requires a fresh build. The counted plugin variant
  (`AMP_PLUGIN_INSTRUMENTATION=coverage`) is measurement-only. Its receipt records the
  instrumentation, and capture and analysis refuse it.
- Strace 6.19, Ubuntu 26.04 package `6.19+ds-0ubuntu5`, is required for owned-process refusal tests.
  Tests delay syscall entry and retain actual kernel results; they neither substitute return
  values nor modify process memory. Tracing starts with test-owned children and uses existing
  kernel permissions. A missing tracer fails the tests; no security settings are changed.
- OpenSSL 3 headers and `libcrypto` are required for native artifact SHA-256 receipts. The
  reusable test workflow installs `libssl-dev=3.5.5-1ubuntu3.7` and `libssl3t64=3.5.5-1ubuntu3.7`, prints the actual development
  and runtime packages, and links the adapters with `-lcrypto`. Native metadata records both
  header and runtime version numbers. This dependency belongs to the run adapters; it is not
  linked into the standalone C/Rust controller kernels.
- `actionlint` v1.7.12 and `gitleaks` v8.30.1 built with `go install` from their module sources; the
  preflight runner reads each binary's recorded module version and checksum with
  `go version -m` and refuses any other build.
- `typos` 1.53.0, installed from the same lock and checked by its reported version.

The lock is regenerated only with the command recorded in its header, followed by a licence review
of every new or changed package in `development-dependency-licences.json`.

## Host-derived limits

Hang guards in the tests and tools are written for the reference profile: the development hosts and
hosted runners the project runs on today, whose timeout scale is 1. Another host declares its scale
in `WITNESS_HOST_TIMEOUT_SCALE`, a positive finite number, and `loop_timing_witness.host_profile`
multiplies every hang guard by it; any other declared value is refused. A guard that an interface
takes in whole seconds, such as a command-line `--timeout` or a fuzz campaign length, is rounded up.
Waits that a test expects to expire, non-blocking polls and polling intervals keep their values,
because they are the behaviour under test rather than a host assumption.

The tools follow the same scale: toolchain probes, benchmark and capture commands, the native
analysis SBOM check and the load launcher's readiness and cleanup waits. `tools/linux_load.py`
bounds its native command by 120 seconds on the reference profile unless `--timeout` names another
bound, and refuses an invalid declaration before it creates its journal or workspace.

The native crate's integration tests bound their child processes with `timeout(1)` durations from
the same declaration, read by `analysis/rust/tests/support/host_profile.rs`. The corpus
`analysis/rust/tests/data/host-timeout-scales.json`, which the Python tests rebuild from
`loop_timing_witness.host_profile`, holds both readers to the same scales, whole-second rounding and
refusals.

Build parallelism follows the host as well. The Makefile's Verilator builds use `VERILATOR_JOBS`, by
default `nproc` up to the policy limit below, and the tests pass the same bound
(`loop_timing_witness.host_profile.verilator_jobs`); the tests build generated image Makefiles
with as many jobs as the test process has usable processors
(`loop_timing_witness.host_profile.build_jobs`), and the hosted workflow builds Spike and the
image with `make -j"$(nproc)"`. The bound of the Makefile's Yosys proofs,
`SAT_TIMEOUT` (30 seconds), and the fuzz target's per-input bound, `FUZZ_INPUT_TIMEOUT` (10
seconds), are reference-profile values; the tests pass them scaled, and a direct `make` on another
host can override them.

Policy limits are reviewed values, not host assumptions, and the declared scale does not change
them: each hosted workflow job's `timeout-minutes`, which `tools/audit_workflows.py` requires to be
an integer from 1 to 360; the neural checker's sandbox, which limits its worker to 768 MiB of
address space, 30 CPU seconds, 8 MiB per written file and no core file, within a 45-second
wall-clock deadline (an image binding may name at most 300 seconds); the 3600-second maximum
`--timeout` of the capture and load commands; the fuzz target's 512 MB resident memory limit per
input; the 15-second network timeout of the PyPI download statistics request; and at most 8
Verilator build jobs (`VERILATOR_JOB_LIMIT` in the Makefile, `VERILATOR_JOB_LIMIT` in
`loop_timing_witness.host_profile`). Verilator 5.020, the version pinned when the limit was set
and still the Ubuntu 24.04 package on local hosts, can abort after a complete link ("attempted
to destroy locked Thread Pool", upstream issue 4931, fixed in 5.026). On a 24-processor host,
interleaved builds aborted 4 of 220 times at 24 jobs and 0 of 220 times at 8 jobs, at equal build
time; the difference favours the limit without proving that 8 jobs removes the abort (one-sided
Fisher exact test, p = 0.06). The hosted runners now pin Verilator 5.032, which contains the fix.
Reviewed under 5.032 on 2026-11-19 (Ubuntu 26.04 package 5.032-1, 22 processors): 0 of 262 builds
aborted at 22 jobs, and 22 jobs built no faster than 8 (median 12.22 s against 12.34 s one build at
a time, 13.66 s against 13.63 s three at a time; one-sided Mann–Whitney p = 0.27 and 0.41). The
limit therefore stays 8 on every host: it costs no measured time under 5.032 (the build has at most
six compiles to run in parallel) and still prevents the abort where 5.020 runs.

## Native lifecycle profiles

The lifecycle and configuration API tests compile the actual production RTL top and
strict C controller. GCC coverage includes every compiled maintained C++ source
and header, with separate notes and counters for each translation unit and plant.
The fixture excludes Verilator's generated `Vaxi_control_witness` C++ and its
runtime under `share/verilator` from GCC profiling. Standard-library instrumentation
and maintained line, branch, throw-branch and function-instance scopes are retained.
This avoids charging generated model evaluation to the native API profile.

`WITNESS_RTL_COVERAGE=1` separately enables Verilator line coverage of the original
RTL. `WITNESS_LIFECYCLE_BUILD_ROOT` selects an exclusive native build allocation.
Compiler and runtime deadlines remain unchanged. These profiles measure software
execution; they do not qualify physical timing or complete RTL branch coverage.

## Native formatting

clang-format 23.1.8 comes from the development lock as the hash-pinned `clang-format` wheel, so
every host and runner uses the same binary; `make venv` installs it in `.venv/bin`, where the checker
finds it by default. Run `.venv/bin/python tools/preflight.py --only native-format`.
`WITNESS_CLANG_FORMAT` or the formatter command's `--formatter` option can select an
existing private installation. The reported version must match the pin. The
command checks every enrolled C/C++ source and header against the explicit
`.clang-format` file without changing source bytes. Unenrolled or missing source
fails before formatting. The same check runs in the local hook and static CI;
its dedicated tests invoke the real formatter on the original complete cohort.

## Local gates

`python tools/preflight.py` runs every gate below in order and fails if any gate fails or its tool
is missing; `--only NAME` runs one gate and `--list` prints the plan.

Failures to start a gate report the selected command with an authored refusal. Failure to
enumerate publishable files reports `cannot enumerate publishable files`; operating-system
and Git exception text is not forwarded. Started tools retain their gate output and exit status.

The measurement-domain validator also uses authored refusals for unreadable files, malformed
JSON, invalid encodings, decoder limits and invalid schemas. JSON input refusals have an explicit
`JsonInputRefusalError` type; registry and measurement input wrappers preserve those messages.

Native AXI/UIO protocol and run-configuration decimal bounds are checked without forwarding
standard-library conversion exceptions. Oversized tokens retain the authored `argument outside
range` or `configuration integer outside range` refusal. Signed run fields continue to admit
their original explicit positive and negative signs.

| Gate | Command | Scope |
|---|---|---|
| `ruff-check` | `ruff check .` | every Python file; all rule groups enabled, exclusions listed with reasons in `pyproject.toml` |
| `ruff-format` | `ruff format --check .` | every Python file |
| `mypy` | `mypy` | `src/`, `tools/`, `tests/`, `conftest.py`, the RTL capture support and native build support in strict mode |
| `analysis-build` | `make analysis-build` | exact packaged Python worker/schema/profile correspondence, reviewed Cargo archives/notices, strict worker typing, native analysis rustfmt/Clippy/build and rustdoc |
| `analysis-tests` | `make analysis-tests` | actual recorded neural declarations, malformed input, unsupported source refusal and command output integrity; selected complete-acquisition mode additionally verifies real checker execution, report parity and immutable snapshots |
| `controller-build` | `make controller-build` | strict C build, Rust format/Clippy, dependency-free release build and native API documentation |
| `controller-tests` | `make controller-tests` | public C APIs under undefined-behaviour sanitization and Rust public state/refusal tests |
| `controller-fuzz` | `make controller-fuzz` | bounded public C API sequences under ASan/UBSan; retained engine log, corpus and crash inputs, with reproducible controlled defects in the test suite |
| Firmware reader stacked mutations | `.venv/bin/pytest -q tests/test_firmware_reader_mutations.py` | 200 stacked random edits (overwrites and cuts, SplitMix64 with a fixed seed) of each real firmware image and compiled device tree; the committed corpus must equal the Python ELF and device-tree readers' outcomes, and the native analysis's unit tests rebuild the same inputs and require the same outcomes |
| Run input differential fuzzing | `.venv/bin/pytest -q tests/test_run_input_fuzz.py` | real Icarus captures with one bound input (events, tracking, power, measurement domain or manifest) mutated by seeded byte and text changes and its digest re-declared; the Python and Rust analyses must give the same inputs, events, summary and report or the same refusal, with no other exception and no native failure. `WITNESS_FUZZ_CASES` (default 40 per profile), `WITNESS_FUZZ_SEED` and `WITNESS_FUZZ_ARTIFACTS` set the length, seed and the directory for the inputs of a differing case |
| Rust source and instance coverage | `.venv/bin/pytest -q tests/test_amp_rust_branch_coverage.py` | actual C API/CLI, core tests, host panic and a separate Rust consumer of the same release library; complete measured lines, regions, functions, branches and instances of both production Rust sources and the consumer, with strict Rust compilation, rustfmt and Clippy |
| Rust AMP image | `.venv/bin/pytest -q tests/test_amp_rust_image.py` | actual public preparation, strict original RV64 C/assembly and Rust compilation, linking, metadata/final dependency reconciliation, immutable image receipt and offline captured-byte admission; requires dtc, RV64 GCC and the RV64IMAC Rust target |
| Rust toolchain custody | `.venv/bin/pytest -q tests/test_amp_rust_toolchain.py` | actual Rustup proxy/compiler identity and owned real-compiler toolchain refusal when Cargo or RV64 core libraries are missing; requires Rustup and an installed RV64IMAC target |
| Rust original source custody | `.venv/bin/pytest -q tests/test_amp_rust_sources.py` | actual Rust metadata/final dependency records, archive admission, captured source/library bytes and refusal of missing or escaping original source paths; requires the installed RV64IMAC Rust target |
| Rust AMP panic refusal | `.venv/bin/pytest -q tests/test_amp_rust_panic.py` | source-bound fault image exercises the original Rust panic handler and terminal `0x109` refusal through public capture on both mechanical and thermal production plants; requires the CI AMP image, Spike, plugins, RV64 GCC and RV64IMAC Rust target |
| Spike device interface | `.venv/bin/pytest -q tests/test_amp_device_probe.py` | probe plugin including the unchanged device source: public `load`/`store` refusals of requests Spike's bus never forms, the registry device-tree callback, then a complete run of the actual firmware on both plants; requires the CI Spike, SDK, image and plugins |
| Counted plugin variant | `.venv/bin/pytest -q tests/test_amp_plugin_coverage_variant.py` | public Make build of the counted variant with the production SDK; its receipt's instrumentation record and exact flags, counters only in the device object, refusal by production admission, capture and the receipt writer, admission only under the explicit coverage selection, and Make's fixed flags and refusal of an unknown instrumentation; requires the CI Spike SDK, image and plugins |
| Rust package consumer | `.venv/bin/pytest -q tests/test_rust_package_consumer.py` | real Cargo archive extraction, separate dependency client, state/refusal tests, strict Clippy, allocator-free WebAssembly and RV64IMAC builds, and actual RISC-V ELF64 soft-float object checks; requires both installed Rust targets |
| Icicle reference derivation | `.venv/bin/pytest -q tests/test_icicle_reference_derivation.py` | fetches the pinned official reference commit unless `WITNESS_ICICLE_REFERENCE` names a clean local checkout; exercises the public derivation, complete reference-tree receipt, copied RTL hashes and pre-Libero refusal paths; place pytest's base temporary directory on the repository disk |
| `tests` | `pytest --cov --cov-branch --cov-report=term-missing --cov-fail-under=100` | every test; 100 % statement and branch coverage of `src/loop_timing_witness`, `tools/` and native build support, including subprocess runs of the host CLI against event files produced by Icarus RTL simulation |
| `source-gates` | `python tools/check_source_gates.py` | tracked and new non-ignored Python/native sources are enrolled in actual gates; Python lint, strict typing and statement/branch coverage scopes match configuration |
| `native-format` | `python tools/check_native_format.py` | complete enrolled C/C++ and header candidate; clang-format 23.1.8 and the explicit repository style, with missing tool, omitted source and formatting drift refused |
| `measurement-domain` | `python tools/validate_measurement_domain.py` | repeated-key rejection, JSON Schema, cross-field rules, and — where the canonical project registry is present — group and project identity |
| `capability-inventory` | `python tools/generate_capability_inventory.py --check` | committed inventory byte-identical to a fresh generation from a valid manifest |
| `provenance-headers` | `python tools/check_provenance_headers.py` | seven-line provenance header in every publishable file with a comment syntax; Markdown header inside an HTML comment with rendered content after it |
| `documentation` | `python tools/check_documentation.py` | every relative link and image in publishable Markdown reaches a publishable path; every fragment names a heading |
| `dependency-licences` | `python tools/check_dependency_licences.py` | lock pins and licence records match exactly; every licence expression parses and uses allowed identifiers |
| `workflows` | `python tools/audit_workflows.py` | workflow inventory, ownership taxonomy, permissions, triggers, concurrency, timeouts, action and image pinning, checkout credentials, coordinator gate |
| `reuse` | `reuse lint` | REUSE 3.x compliance of the whole tree |
| `zizmor` | `zizmor --offline --persona pedantic --strict-collection .` | workflow, Dependabot and pre-commit configuration security analysis; one audit disabled with its reason in `.github/zizmor.yml` |
| `actionlint` | `actionlint` | every workflow file |
| `typos` | `typos` | every file except the lock, the licence record and the licence texts |
| `secrets` | `gitleaks dir` on a copy of the publishable files | tracked and non-ignored untracked files |

`source-gates.toml` lists native paths individually and the Python roots already covered by the
static and test commands. A new native source or a Python package outside those roots is refused
until its checks are enrolled. Catalogue acceptance establishes path and command membership;
compilation, native coverage and hardware validation still require their own evidence. The
original brand images are byte-bound by the provenance guard and retain adjacent attribution.
Only the two registered originals above 256 KiB are exempt from the generic file-size hook.

The Rust profile collector includes every C, Rust test, panic and public-client binary. The
executed Rust client's map precedes unused cross-language records for the same library
functions; the original object and profile set remains complete. Its state-reset consumer
checks nonzero integral/derivative state, complete clearing and the first measurement after
reset. The compiler emits no branch regions for that consumer; its measured lines, regions,
function and instance must still be fully executed.

Dependency vulnerabilities are checked for both hashed Python locks with
`pip-audit --require-hashes --disable-pip -r requirements-dev.txt` and the corresponding
`requirements-runtime.txt` command. Both Cargo locks are checked with `cargo audit --file`
and cargo-audit 0.23.0, installed with `cargo install cargo-audit --version 0.23.0 --locked`.
`make security` runs the same four lock audits. Registry or advisory database failures
fail the audit; these network checks are separate from the offline preflight. The workflow
policy guard binds all maintained locks to exact unconditional commands and the required
CI security call. New lock ecosystems require an explicit audit before admission.

## Fabric simulation and synthesis

Dedicated RTL tests are `tests/test_clock_reset_release.py`, `tests/test_event_record_fifo.py`
`tests/test_event_witness.py`, `tests/test_control_plant_witness.py` and
`tests/test_control_faults.py`. `tests/test_deadline_monitor.py` additionally checks
warning-fatal compilation and the first-miss, recovery, trip-edge and latched-reset
contracts at limits 1, 2, 3 and 7. Its counters remain 32 bits; the threshold comparison
uses a zero-extended signed 33-bit value to retain the full unsigned range.
The saturation target treats every Verilator warning as fatal.
Controller parity, design, 64,000-sample trajectories and
closed fabric/native replay are exercised by `tests/test_controller_*.py` and
`tests/test_fabric_controller*.py`. They compile the actual modules with Icarus and check public
ports with scoreboards, including the default 16,384-record capacity, clock ratios, queued-data
reset, wrap, overflow and saturation. Buffered binary drain output reaches the host report CLI.
The CI test workflow runs these with the same pinned simulator as the capture tests.

Local RTL review also runs Verilator 5.020 strict `--lint-only --Wall`, and Yosys 0.33 preparation,
memory inference checks and post-optimisation equivalence at a four-record configuration. The
plant integration additionally runs component optimization proofs with
`rtl/check_control_equivalence.ys`, and `make plant-timing-invariants` proves by temporal induction the sample spacing,
held actuator and configuration stability behind the one-edge plant and reference products and
the product identity at reduced width, each with a counterexample to its negation (run by
`tests/test_plant_timing.py`); the controller uses
`rtl/check_controller_equivalence.ys` (2,246 proven cells, zero unproven). Monolithic technology-mapped system equivalence remains
unqualified. The
Yosys proof normalises asynchronous resets with `async2sync` before synthesis; it does not
qualify metastability, Gray-bus physical timing or a board bitstream. See
[`docs/FABRIC_WITNESS.md`](docs/FABRIC_WITNESS.md) for ports and remaining board gates. Python
coverage measures tools, not SystemVerilog; the simulations do not provide a numeric RTL
statement/branch coverage verdict.

The board-facing `icicle_witness` top is also checked against every production RTL source:

```bash
verilator --lint-only --Wall --top-module icicle_witness rtl/*.sv
yosys -Q -T -q -p 'read_verilog -sv rtl/*.sv; hierarchy -check -top icicle_witness; proc; opt; check -assert'
yosys -Q -T -q -s rtl/check_synchroniser_inputs.ys
```

The last command requires that capture quiescence, bank readiness and the reset permission
reach their bus-clock synchronisers straight from capture-clock registers;
`tests/test_synchroniser_inputs.py` runs it and shows that it refuses the earlier
combinational quiescence and permission.

These checks establish source elaboration and obvious structural consistency. They do not
replace the derived Libero project, device-specific DRC, physical CDC review or timing reports.
The [runs of the release derivation](hardware/icicle/README.md#release-derivation-on-both-devices)
for MPFS250T and MPFS250T_ES meet every clock, including the 100 MHz witness capture clock (setup
+2.531 ns and +2.655 ns, hold +0.035 ns and +0.053 ns), with the witness clock-domain crossings
bounded by derived constraints. Earlier runs, before the two-page register map, the event mirror
pins and the pulse-per-second input, are recorded beside them.

## Hooks

`make hooks` installs the hooks in `.pre-commit-config.yaml`:

- before each commit: upstream checks for large files, case conflicts, executable bits, JSON,
  merge markers, TOML, YAML, private keys, final newlines, line endings and trailing whitespace;
  staged secret scan; REUSE; typographical check; and the local gates through
  `tools/preflight.py --only`;
- on the commit message: `tools/check_commit_trailers.py` (conventional subject, seat and
  authorship trailers, no other trailers, no generated-by attribution, no self-applied quality
  terms);
- before each push: maintained source enrolment. Complete test, coverage, build
  and repository-policy checks run in the hosted workflows on the pushed SHA;
  a checkpoint is accepted only after those workflows succeed on that SHA.
- on an allocated runner: the complete preflight through the manual hook stage
  (`pre-commit run preflight --hook-stage manual`). Do not run the complete
  suite on a shared workstation.

Upstream hook repositories are pinned to verified commit objects.

## Workflow definitions

The definitions have run on a hosted platform. This table describes their intended checks, not a
current success verdict: a workflow that has not run on the exact assessed commit is no evidence.
Every action is pinned to a verified commit object.

| Workflow | Purpose | Category |
|---|---|---|
| `ci.yml` | coordinator: calls the three reusable workflows and holds the one required gate | coordinator and required gate |
| `reusable-static-policy.yml` | lint, format, typing, manifest, inventory, headers, licences, workflow policy | static analysis and policy |
| `reusable-tests.yml` | four duration-balanced pytest shards and one instrumented native analysis build; one union holds the 100 % Python statement and branch threshold and one the 100 % native line and branch threshold | unit and component quality |
| `pre-commit.yml` | every pre-commit stage hook on all files | static analysis and policy |
| `codeql.yml` | code scanning of C, Rust, Python and the workflow definitions | security and supply chain |
| `security-audit.yml` | invokes the shared security audit on push, pull request, schedule and manual dispatch | security and supply chain |
| `reusable-security-audit.yml` | full-history secret scan, all lock audits, licences, REUSE, actionlint and zizmor; a dependency of the required CI gate | security and supply chain |
| `controller-fuzz.yml` | bounded sanitizer campaigns on push, pull request and schedule; retains crash inputs and saves corpus only after clean main runs. A second job runs the run input differential campaign: 200 cases per profile on push and pull request, 5,000 with the run's own seed on schedule, keeping the inputs of any differing case | security and supply chain |
| `scorecard.yml` | OpenSSF Scorecard analysis and public project-bound results | security and supply chain |
| `sbom.yml` | CycloneDX inventory of the development lock, kept as a 30-day artefact | security and supply chain |
| `docs.yml` | strict source, Python, C/C++ and Rust API build; Pages deploys only verified main builds | documentation |
| `controller-comparison.yml` | matching native workload measurements and retained runner receipts | performance and benchmarking |
| `publish.yml` | manually dispatched exact-revision validation, real wheel/sdist consumers and PyPI OIDC publication | release and registry publication |
| `publish-rust.yml` | manually dispatched exact-revision validation, independent packaged API consumers and crates.io OIDC publication | release and registry publication |
| `pypi-downloads.yml` | exact-revision green checks, validated official PyPI observations and one CSV on the `metrics` branch | download statistics and repository metrics |

The test workflow plans the shards from the complete discovered module list
(`tools/pytest_shards.py`). Measured module durations from the latest main run
only order the assignment; a missing snapshot gives a deterministic round
robin. A shard that also runs a native coverage gate (the host runtime gate in
shard 2, the Spike plugin gate in shard 4) starts with that gate's measured
time reserved, so it receives fewer modules and every shard finishes at about
the same time. The aggregate job refuses a failed, skipped or missing shard,
checks that the shards ran every discovered module exactly once, combines their
coverage data and applies the 100 % threshold once to the union. The Spike
simulator is restored from a cache keyed by the runner image, the compilers,
the shard job's environment and the text of the package and build steps
(`tools/spike_cache_key.py`), or rebuilt from the pinned commit; an edit
elsewhere in the workflow, such as an action update, keeps the cached build.

The native analysis crate is built once with branch coverage instrumentation
and its own tests run in that job. The shards run the Python parity tests
against the same instrumented registry consumer, so Python and Rust meet every
acquisition, fault and host condition together. The aggregate job merges every
native profile and `tools/rust_coverage_gate.py` requires every line and branch
of every crate source to be covered; a source missing from the summary fails
unless it declares no function.

The native control-run loader is held to the Python analysis twice. Shared
corpora under `analysis/rust/tests/data/` record Python's outcomes for
schema-location mutations of every run variant and the measurement domain,
bounded JSON documents, cross-field domain rules with integral floats,
events blocks with every jitter state, fault pairing and refusal, CSV texts
with CPython's reader errors, series values, counts and exact decimal
operations with half-even ties, tracking, observed tracking and energy series
with every refusal, and schema-location mutations of native-run metadata and
host load receipts; the Python tests rebuild each corpus and require the
committed file, and the crate's unit tests require the same outcomes, with
floats compared bit for bit. `tests/test_control_run_parity.py` loads real RTL
captures through both analyses, including refused declarations, malformed
documents, files read in declaration order, unreadable files, read errors
injected by the kernel, damaged series and complete reports, and requires
identical outcomes. `tests/test_control_command_parity.py` runs the Python and
the native command on real captures of both profiles and on runs without energy,
with a gapped sample and with rail energies that need every `.6g` form, and
requires byte-equal report directories with the same mode and the same printed
lines. It also requires identical refusals for refused manifests, outputs and
documents the dispatcher refuses, for output parents resolved through relative,
absolute, repeated, looping, dangling and unreadable links, for a removed
working directory, and for publication faults: an unwritable parent, a
file-size limit, and a failed directory creation and failed renames injected by
the kernel tracer, with nothing left behind. The shared JSON corpus also holds
Python's analysis choice for every document. `tests/test_campaign_parity.py`
runs the Python and the native repeat campaign command on campaigns of real
captures: complete and incomplete plans, COMPUTE and board repeats, invalid and
refused repeats, gapped cycles, integral floats, a refusal naming an unpaired
surrogate and a pooled duration at the 64-bit tick range. It requires the same
status and lines and byte-equal report directories, and the same refusal for
every schema, order, path, digest, identity, configuration, JSON bound,
unreadable file, pooled-range and publication defect.

Ownership of every job and the omitted categories are declared in
`.github/workflow-inventory.json` and enforced by the `workflows` gate.

The [metrics guide](docs/METRICS.md) describes the observation source, retention
and missing-data rules. The writer uses the `metrics` environment, accepts only
the project CSV and pushes only the `metrics` ref. Public API tests exercise the
importer through actual HTTP/TLS sockets, file imports and separate CLI consumers.

## Native API documentation

`make documentation-toolchain` installs the official Doxygen 1.18.0 Linux binary
archive only after verifying SHA-256
`14fa81bdc34171edb5f1f02b1d60e74802f0439b77fa44e592565d517d72df90`.
Local and hosted builds use that same archive and Rust 1.100.0.
`make native-api` treats Doxygen warnings, undocumented public members and enum
values as errors. All Rust crates deny missing public documentation; Rustdoc
also denies warnings and broken intra-doc links. Tests remove descriptions from
actual C and Rust public fields and require the native builders to refuse them.

`make docs-site` combines those strict native references, installed-package
Python pydoc and every Git-publishable Markdown document. Python references show
repository paths relative to the source tree, including source files and schema
defaults; builder filesystem locations are omitted. It validates source
links, preserves heading fragments, excludes ignored private content and records
the source revision and output hashes in `site-provenance.json`. Hosted PR builds
have read-only source access; the separate Pages job requires a successful build
and the main-branch `github-pages` environment.

Registry workflows run only by manual dispatch on main, require completed green
validation at that exact revision, and exercise the actual package consumers.
PyPI uses the `pypi` environment and a configured trusted publisher. Crates.io
uses the `crates-io` environment and a configured trusted publisher; its first
crate creation requires a separate initial token-authenticated publication
before that trusted publisher can be configured. Neither registry release nor
rendered API documentation establishes physical instrument qualification.

## Native controller coverage and regression

`make controller-tests`, run in the hosted test shard at every push, ends with
`make controller-coverage`. It runs the C API test and the real stream and refusal tests
against GCC-instrumented C programs, and `tools/c_coverage_gate.py` requires every line
and every branch of every `.c` file in `controllers/c` to have run. It then runs
`make controller-rust-coverage`: the Rust crate's tests, one benchmark pass and the same
stream and refusal tests against an LLVM branch-instrumented Rust program, and
`tools/rust_coverage_gate.py --crate controllers/rust` requires every line and branch of
every source in `controllers/rust/src`. The same shard runs `make runtime-coverage`: every
native test corpus, built with counters on the runtime sources only, must execute every line and
branch outcome of the judged host C++ runtime sources (`exclusive_output.h`,
`run_configuration.cpp`, `run_options.h`, `run_output.h`, `run_control.h`, `run_metadata.h`,
`rtl/run_simulation.cpp`, `rtl/simulation.h`, `linux/file_digest.cpp`, `linux/run_policy.h`,
`process_protocol.h`, `rtl/axi_simulator.cpp`, `linux/power_configuration.cpp`) except the
outcomes listed with reasons in `runtime/coverage-review.json`; C++ exception edges are
reported, not required. The scheduling scenarios have the kernel answer system calls through
seccomp in the test's own child.
[`docs/CONTROLLER_COVERAGE.md`](docs/CONTROLLER_COVERAGE.md) describes that gate and
reproduces GCC line/branch and LLVM line/region/function/branch analysis of the kernels
and streaming CLIs.
[`benchmarks/controller_coverage.json`](benchmarks/controller_coverage.json) retains
source and raw-report hashes of that recorded snapshot; its C hashes predate the current
sources. Coverage is host execution evidence; no numeric RTL
coverage or physical timing qualification is inferred. The production Rust compiler
remains 1.100.0; the separate branch analysis pins nightly-2026-08-21.

`make controller-benchmarks` executes matching million-sample native workloads.
[`benchmarks/controller_regression.json`](benchmarks/controller_regression.json)
records five repeats per language/controller from the earlier Rust 1.98.1 build, with
compiler, source/binary hashes, load, affinity and governor. This retained historical
snapshot is not a performance measurement of the current compiler. Non-isolated timings
are local regression evidence only.
C/Rust command checksums must agree; host wall time cannot establish fabric speedup.

## Control-run analysis timing

`tests/test_closed_loop_run.py` builds the closed-loop harness through `make closed-loop-harness`
and holds a generated campaign to its declared stimulus. `tests/test_benchmark_control_runs.py`
times both real analysis commands on such a campaign and exercises every refusal of the timing
tool. To reproduce the recorded measurement, follow
[`HOST_ANALYSIS.md`](docs/HOST_ANALYSIS.md#control-run-analysis-timing). The SHA-256 values of the
generated events, tracking and stimulus files must equal those in
[`control_run_analysis.local.json`](benchmarks/control_run_analysis.local.json). The dispatched
`control-run-benchmark.yml` workflow checks the same equality before it measures on the hosted
runner.

## Native Linux runtime verification

`make run-simulation` compiles the in-process native controller with the actual production
AXI top; `make run-uio` builds the same lifecycle with Linux UIO and the PAC1934 journal.
`make run-amp-uio` builds the separate IRQ-free Linux logger for a dedicated firmware hart,
using the ABI 2 startup handshake and actual firmware run-contract comparison described in
[`docs/AMP_LINUX.md`](docs/AMP_LINUX.md).
`tests/test_amp_uio_run.py` exercises its public command, resource parsing and actual
unavailable-device refusals; `tests/test_amp_architectural_refusals.py` exercises actual
firmware traps and mismatched published contracts through Spike and production RTL.
`tests/test_amp_logger.py` additionally links a real RV64 wrapper around the unchanged production
IRQ handler. Its zero baseline completes both plant models, including 300 samples that
reuse all 256 ring slots; raw cycles, IRQ generations and snapshot timestamps match actual
`SAMPLE_READ` records. Deliberate target RAM writes
exercise full-ring refusal and post-IRQ ABI, cursor, status, reserved-field and trap-state
consistency checks. Invalid sample flags, out-of-range/repeated cycles, regressed snapshot
timestamps and repeated IRQ generations are also refused. Actual child file-size limits exercise header and final-close failures.
These deliberately altered test ELFs run directly in Spike and produce no admitted capture
or measurement manifest.
`tests/test_amp_logger_api.py` links a diagnostic client against hash-verified production
RTL objects and the unchanged logger and transport. Both plants exercise the public lifecycle,
waiting for actual firmware arming, delayed telemetry consumption across the eight-record batch
bound, invalid mailbox addresses, contract mismatch, premature completion, repeated polling and
acquisition callback failures. Public Spike memory stores deliberately damage one real initial
or arming field at a time; the logger refuses each changed word. A source-bound diagnostic ELF
also selects the genuine LQR kernel, with matching published configuration. Successful runs retain the actual ten samples and forty events;
refusals retain native diagnostics. Diagnostic clients produce no capture or measurement manifest.
The AMP logger also compiled with the genuine RV64 compiler and target OpenSSL libraries
listed below; QEMU verified usage and missing-device refusals. Neither those checks nor
the ISA handshake establish successful Linux shared-memory acquisition on a board.
Simulation verifies PID/LQR feedback, real sample/command events, fault handling, reset custody,
final FIFO drain and capture-to-manifest-to-report integration. Real host-file and process tests
exercise exclusive output, write/flush failures, hashing errors, concurrent artifact mutation,
affinity/scheduler requests and metadata refusal. Failed Linux affinity and scheduler
requests report the authored operation and numeric `errno`; locale-dependent libc
error text is not part of the CLI contract. Native commands echo deliberately
authored `RuntimeRefused` and `ArgumentRefused` messages, preserving their standard
exception base classes. Other caught exceptions return status 1 with exactly
`native execution failed`, including real filesystem failures while resolving
an unavailable IIO device. `tests/test_native_refusal.py` exercises that boundary
through both actual Linux commands before any output or hardware acquisition.
The policy API corpus installs a
child-local kernel filter to deny each change syscall with `EACCES`, then checks
the exact refusal and unchanged policy. This tightens the child's restrictions;
successful FIFO execution still requires actual scheduler permission.
The dedicated public API tests are:

- `tests/test_native_lifecycle_api.py` and `tests/test_native_configuration_api.py`;
- `tests/test_native_metadata_api.py` and `tests/test_native_policy_api.py`;
- `tests/test_power_configuration_api.py` and `tests/test_axi_transport_progress.py`.

The compiler profiles and source-bound native lifecycle proofs described in
[`docs/CONTROLLER_COVERAGE.md`](docs/CONTROLLER_COVERAGE.md#native-lifecycle-guard-proof)
retain executable-line and raw-branch counts separately from Python coverage. They do not
establish complete C++ runtime coverage. Actual UIO/IIO identity and unavailable-device refusals
are exercised without invented sysfs nodes. Successful MMIO, IRQ handling, PAC1934 reads and
power worker lifecycle need physical resources and remain unverified. Host builds do not qualify
a U54 target binary, Linux image, bus timing or the board instrument.

The [Linux build targets](docs/HOST_ANALYSIS.md#linux-native-and-rv64-builds) also accept
explicit target compilers, sysroot flags and a separate output directory. A local RV64 Linux
check used Ubuntu GCC 13.3.0 and genuine riscv64 OpenSSL `3.0.13-0ubuntu3.15` headers and
libraries. Both UIO executables and their controller object compiled with the strict warnings
and were checked as RISC-V ELF64 with double-float ABI. The run executable links target
`libcrypto.so.3`. QEMU 8.2.2 user-mode checks exercised both usage refusals and actual missing
UIO sysfs refusal, including configuration hashing before device access; no measurement
outputs were created. These are target build and emulated refusal checks. Successful MMIO,
interrupts, IIO acquisition and compatibility with a particular board image remain unverified.

## Host load capture validation

`tests/test_linux_load_config.py` checks supported profiles, actual inherited CPU affinity
and resource bounds through the public configuration API.
`tests/test_linux_load_channels.py` exercises actual pipe transfers, prompt EOF, early
child-end release, kernel broken-pipe failure cleanup, descriptor-number reuse and real
descriptor exhaustion during second-pipe allocation, with first-pipe cleanup verified.
`tests/test_linux_load_readiness.py` reads actual producer frames through real pipes and
checks complete-line deadlines, incremental chunks, exact field types, EOF and the inclusive
frame-size bound, strict UTF-8 encoding and repeated-member refusal.
`tests/test_linux_load_readiness_launch.py` exercises actual worker pipes
with incomplete, oversized, unterminated, duplicate or mistyped messages and checks that no
native output or completed load receipt is created. Tracing delays actual worker policy
readback to provide a controlled startup window; syscall results are not replaced.
`tests/test_linux_load_worker.py` exercises actual control-pipe EOF, odd-size and maximum UDP
chunks, parent scheduling preservation and exclusive workspace/storage/receipt failures,
plus real UDP peer corruption and concurrent working-file modification.
`tests/test_linux_load_api.py` checks the public launch API against actual invalid paths,
lifetime bounds, executable-format failure, missing worker source and journal write failure.
`tests/test_linux_load.py` exercises all five real host profiles with each production RTL plant,
actual workload counters and readback, parent scheduling preservation and completed process
ownership, bounded native timeout, actual SIGTERM loss, SIGSTOP/kill escalation and
readiness timeout or identity corruption on the actual owned control pipe.
`tests/test_linux_load_trace.py` changes an actual worker to `SCHED_BATCH` before its kernel
scheduler readback and checks refusal without a receipt. It also retains original production
worker receipts, deliberately alters PID, either interval bound or top-level/nested JSON member
names while actual exit is delayed, and checks that the launcher refuses each altered artifact after successful native execution.
The tracer retains owned descendant identities with pidfds and checks live parent relationships
before registering children. Cleanup signals only those retained identities.
`tests/test_host_load_capture.py` exercises frozen producer-to-manifest-to-report
capture and reproducible public analyzer output, retaining source digests and refusing a
contradictory native exit receipt. `tests/test_host_load_receipt.py` validates actual receipts
and rejects altered policy, operation counts, scopes and time brackets. These host workload
checks do not establish board timing or power, NIC traffic, uncached storage access or native
hardware branch coverage.


## Native neural analysis installation

The source-bound analyser is a standalone crate at `analysis/rust`. Its Cargo
lock pins all transitive dependencies. CI fetches those exact archives before
the offline build; archive/licence correspondence and complete third-party
notices are checked by `tools/check_analysis_package.py`. Packaged worker
copies must equal their canonical Python owners. Ruff checks every physical
copy, the analysis build strictly types the copied package, and coverage maps
those identical worker bodies to their complete canonical logical owners.

Default crate tests require fail-closed interpretation of the recorded public
manifest without its absent acquisition referents. They also exercise closed
manifest grammar, complete source populations, unsupported admission and the
actual command's no-output refusal. They do not claim numerical acceptance.
For the selected finite Linux runtime, supply `PUBLIC_NEURAL_MANIFEST` and
`PUBLIC_NEURAL_PYTHON_REPORT` to the `public_api_consumer` target to exercise
fresh full source-owned checks, complete report correspondence and snapshot
isolation. See [the crate](analysis/rust/README.md#verification-fixtures).

### Native dependency inventory

Install the pinned generator with `cargo install cargo-cyclonedx --version 0.5.10 --locked`,
fetch the analysis lock with `cargo fetch --locked --manifest-path analysis/rust/Cargo.toml`,
then run `make native-sbom`. The target stages the complete crate in a new
`build/native-analysis-sbom` directory and generates CycloneDX 1.5 JSON offline for
all dependency targets. Choose a new `NATIVE_SBOM_DIRECTORY` for subsequent runs;
an existing directory is refused before any of its files are replaced.

The output `build/native-analysis-sbom/native-analysis-sbom.cdx.json` includes the
native library and executable target names, every locked registry package with its
original archive SHA-256 and declared SPDX licence expression, and the complete
dependency graph. `tools/check_native_analysis_sbom.py` checks the official
CycloneDX schema, fresh locked offline Cargo metadata, exact package population,
archive identities and graph, after source-copy and reviewed-licence checks.
The generator interprets Cargo's legacy `MIT/Apache-2.0` declaration as
`MIT OR Apache-2.0`. Retained `cargo-metadata.json` and the staged crate permit
inspection of the actual inputs and local package paths.

The SBOM workflow uploads this native inventory alongside both Python inventories.
This is a source-package and logical target inventory; archive hashes identify
registry source packages. It does not attest compiled executable bytes. The owning
tests use the actual pinned generator and public checker, including malformed
files, unavailable Cargo, source drift and inventory or graph contradictions.
