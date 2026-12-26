<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
Loop Timing Witness — README
-->

<p align="center">
  <img src="docs/assets/loop-timing-witness_header.png" width="1280" alt="Loop Timing Witness: Loop latency, jitter, deadlines and energy">
</p>

# Loop Timing Witness

[![Sponsor](https://img.shields.io/badge/Sponsor-anulum-ea4aaa?logo=github-sponsors)](https://github.com/sponsors/anulum)
[![PyPI](https://img.shields.io/pypi/v/loop-timing-witness.svg)](https://pypi.org/project/loop-timing-witness/)
[![crates.io](https://img.shields.io/crates/v/witness-controller.svg)](https://crates.io/crates/witness-controller)
[![DOI](https://zenodo.org/badge/doi/10.5281%2Fzenodo.24405489.svg)](https://doi.org/10.5281/zenodo.24405489)
[![CI](https://github.com/anulum/loop-timing-witness/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/loop-timing-witness/actions/workflows/ci.yml)
[![Docs](https://github.com/anulum/loop-timing-witness/actions/workflows/docs.yml/badge.svg?branch=main)](https://anulum.github.io/loop-timing-witness/)
[![CodeQL](https://github.com/anulum/loop-timing-witness/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/anulum/loop-timing-witness/actions/workflows/codeql.yml)
[![Pre-commit](https://github.com/anulum/loop-timing-witness/actions/workflows/pre-commit.yml/badge.svg?branch=main)](https://github.com/anulum/loop-timing-witness/actions/workflows/pre-commit.yml)
[![License](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue.svg)](https://github.com/anulum/loop-timing-witness/blob/main/LICENSE)
[![Typed Python](https://img.shields.io/badge/python-typed-blue.svg)](https://github.com/anulum/loop-timing-witness/blob/main/src/loop_timing_witness/py.typed)
[![Codecov](https://codecov.io/gh/anulum/loop-timing-witness/branch/main/graph/badge.svg)](https://app.codecov.io/github/anulum/loop-timing-witness)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/anulum/loop-timing-witness/badge)](https://scorecard.dev/viewer/?uri=github.com/anulum/loop-timing-witness)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/15127/badge)](https://www.bestpractices.dev/projects/15127)

The coverage badge describes Python host/tool reports. Native and RTL proof scopes
are documented in the [coverage guide](https://github.com/anulum/loop-timing-witness/blob/main/docs/CONTROLLER_COVERAGE.md).
Download history and missing-data handling are described in [repository metrics](https://github.com/anulum/loop-timing-witness/blob/main/docs/METRICS.md).

![Loop Timing Witness architecture concept](https://raw.githubusercontent.com/anulum/loop-timing-witness/main/docs/assets/loop-timing-witness.webp)

*Illustrative architecture concept. Hardware qualification and board measurements remain pending.*

An open measurement instrument, in design, that timestamps the events of a real-time control
loop in FPGA fabric and reports latency, jitter, deadline misses, fault response and energy per
control cycle on a PolarFire SoC board — independently of the processor whose software is being
measured.

**Evidence maturity: `architecture_only`.** No board instrument has been built or measured. The
repository contains measurement contracts, fabric timestamp capture, a dual-clock buffer, plants,
references, PID and discrete LQR controllers with bit-exact C/Rust/RTL parity,
a deadline monitor and fault injector tested in RTL simulation, and a host analysis
command that reports simulation provenance separately from
board evidence. The capability and claim inventories remain empty and checked by the manifest
validator.

## The measurement problem

Real-time control on embedded systems-on-chip is usually characterised by software that times
itself on the processor under test: a timer wake-up benchmark, or timestamps logged by the
control task. Those numbers share clock, scheduler and interrupts with the system being
measured, often describe a proxy task rather than the control loop, and rarely come with energy
per cycle or with the effect of latency on control quality. Moving a controller between a Linux
task, a bare-metal core and FPGA logic therefore changes the measurement method along with the
placement.

## What the instrument is designed to do

For one closed control loop on one PolarFire SoC Icicle Kit, the planned instrument:

1. timestamps every sample-ready, sample-read, actuator-write and deadline event in FPGA fabric
   on a 64-bit counter clocked at 100 MHz (10 ns resolution);
2. reports latency and jitter as distributions (median, 95th, 99th and 99.9th percentile,
   maximum) and counts deadline misses in hardware;
3. compares three controller placements under identical plant and controller definitions: Linux
   user space on the U54 application cores, a bare-metal loop on one U54 core in asymmetric
   multiprocessing, and fixed-point logic in fabric;
4. relates latency to the tracking error of an emulated plant in the same run;
5. estimates energy per control cycle from the board's PAC1934 power monitor, with the limits
   stated in [`docs/MEASUREMENT_PROTOCOL.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/MEASUREMENT_PROTOCOL.md);
6. injects faults and measures detection and time to a defined safe actuator state;
7. writes every run as raw event records plus a hashed manifest, so a run can be repeated and
   audited.

A second event profile, `COMPUTE`, applies the same event witness to fabric accelerators: input
write, compute start, compute done, output read and interrupt entry.

## Who it is for

Engineers and researchers who must show measured loop timing instead of estimates: motor,
power-electronics and motion control, laboratory hardware-in-the-loop set-ups, and teams that
place computation in FPGA fabric and need its end-to-end latency on real hardware.

## Evidence boundary and non-claims

- No board latency, jitter, deadline, energy or control-quality number has been measured.
  Functional simulation results and native regression timings are separately labelled.
- No physical board is currently available; development and verification use simulation.
- No statement about PolarFire SoC performance is made before a measured run with its manifest
  and hashes exists.
- No comparison with other vendors or platforms is part of the project.
- The target board has not been used yet; the platform facts in the manifest come from the board
  user guide and are marked `verified_on_hardware: false`.
- Hardware timing measurement from FPGA fabric is established prior work (see below), and so is
  recording a loop's latency together with its energy. The planned contribution is the
  application to complete control-loop events across three placements on one device with control
  quality, energy and fault response in the same run, published as reproducible run records —
  not the idea of measuring from fabric.

## Related work

- Alonso et al., "Interrupt Latency Accurate Measurement in Multiprocessing Embedded Systems by
  Means of a Dedicated Circuit", *Electronics* 13(9), 1626, 2024,
  <https://doi.org/10.3390/electronics13091626> — a fabric circuit that measures the latency
  between two interrupt signals with one clock-cycle resolution and compares hypervisor and
  asymmetric-multiprocessing configurations on Zynq UltraScale+.
- Microchip Technology, "PolarFire SoC FPGA: Interrupt Latency and Data Transfer Throughput
  Measurements", white paper DS60001712B, 2021 — processor-side interrupt latency on the Icicle
  Kit measured with the RISC-V cycle counter.
- Puglisi et al., "Comparative evaluation of embedded platforms for real-time acquisition in
  plasma control and data acquisition systems", *Fusion Engineering and Design* 228, 115769, 2026,
  <https://doi.org/10.1016/j.fusengdes.2026.115769> — bare-metal, FreeRTOS, Linux and FPGA
  placements of one acquisition loop, timed by server-side packet timestamps and an oscilloscope.
- Geier, Brändle, Faller and Chakraborty, "Debugging FPGA-accelerated Real-time Systems", IEEE
  RTAS 2020, 350–363, <https://doi.org/10.1109/RTAS48715.2020.00010> — a trace core in the fabric
  of a Zynq board and an external measurement board record a visual-servoing loop's input-to-output
  latency, its processing phases and the power of at least nine supply rails in one run. It traces
  one implementation of the loop; a bare-metal against Linux comparison is named as future work,
  and no fault is injected.
- Ayad, Saci and Khezzar, "Impact of Digital Control Architecture on IGBT Short-Circuit Protection
  Performance: A Comparative Study of FPGA and Microcontroller Implementations", *Journal Européen
  des Systèmes Automatisés* 59(8), 2139–2148, 2026, <https://doi.org/10.18280/jesa.590802> — one
  protection loop on a microcontroller and on an FPGA with the same analog front end: digital
  latency, peak fault current and dissipated fault energy, on two devices.
- Cuccagna et al., "Dynamic Deployment of Real Time Services in Edge Computing Systems", *IEEE
  Open Journal of the Communications Society* 7, 1163–1185, 2026,
  <https://doi.org/10.1109/OJCOMS.2026.3658832> — latency and throughput of the paths between
  Linux, FreeRTOS and programmable logic on one Zynq-7030; the paths are measured, not a control
  loop.

The instrument complements these classes of tools rather than replacing them:

- Processor-side latency tools, such as
  [`cyclictest`](https://manpages.debian.org/unstable/rt-tests/cyclictest.8.en.html) from rt-tests
  and the kernel's [timerlat tracer](https://docs.kernel.org/trace/timerlat-tracer.html) with
  [`rtla timerlat`](https://docs.kernel.org/tools/rtla/rtla-timerlat.html), wake a thread from a
  periodic timer and report its wake-up latency on the processor's own clock. They characterise
  the operating system under test, not the path from a sample to an actuator command, and do not
  run in a bare-metal or fabric placement.
- Embedded logic analysers make internal fabric signals visible: SmartDebug's
  [live probes](https://onlinedocs.microchip.com/oxy/GUID-7A1C7D25-908D-4003-9212-0CE8E7EF5F1C-en-US-3/GUID-8AEA01DA-9A2B-4E15-94CB-5283D8AA2C8F.html)
  route two internal signals of a PolarFire device to dedicated pins for an oscilloscope, and
  [LiteScope](https://github.com/enjoy-digital/litescope) records triggered sample windows in
  on-chip memory. They show waveforms around a trigger, not a timestamped record of every cycle of
  a run.
- Processor trace, such as the
  [RISC-V processor trace specification](https://github.com/riscv-non-isa/riscv-trace-spec),
  streams a core's instruction flow to a trace sink. It shows where software spends its time, but
  not the fabric side of an access or a controller that runs in fabric.
- Time references such as [IEEE 1588](https://standards.ieee.org/ieee/1588/6825/) and
  [White Rabbit](https://white-rabbit.web.cern.ch/) distribute traceable time. The instrument takes
  such a reference through its pulse-per-second input, and its mirror pins show its own events to
  an external time tagger.
- Control-timing analysis, such as Jitterbug and TrueTime
  ([Cervin, Henriksson, Lincoln, Eker and Årzén, 2003](https://doi.org/10.1109/MCS.2003.1200240)),
  computes the cost of a delay distribution. The instrument measures that distribution, and
  `loop_timing_witness.control_cost` evaluates its cost.
- Runtime monitors synthesised into fabric, such as R2U2
  ([Schumann, Moosbrugger and Rozier, 2015](https://doi.org/10.1007/978-3-319-23820-3_15)) and
  RTLola ([Baumeister, Finkbeiner, Schwenger and Torfah, 2019](https://doi.org/10.1145/3358220)),
  check temporal specifications of signal streams while a system runs. They decide whether a
  property holds; the instrument records each event's time, from which distributions are formed.

## Relation to SC-NeuroCore

Loop Timing Witness is developed as hardware-validation tooling for
[SC-NeuroCore](https://github.com/anulum/sc-neurocore), an open neuromorphic computing library.
The `COMPUTE` profile is designed to measure the memory-mapped write, compute, read and interrupt
path that fabric neuron peripherals use. No SC-NeuroCore code, model or adapter is part of this
repository: adapters that place such peripherals in the instrument's device-under-test slot
belong to the SC-NeuroCore repository and consume this repository's published manifest format and
interface. No SC-NeuroCore latency or energy on PolarFire SoC has been measured.

## Explicit exclusions

- SC-NeuroCore source code, generated neuron peripherals, models or adapters.
- Controllers, plant models or physics from other projects; only textbook PID and discrete LQR
  controllers are in scope.
- Microchip Libero SoC binaries, licensed or encrypted IP cores and redistributed vendor
  reference designs; they are generated by scripts or fetched at a pinned revision.
- Board measurement results and platform performance claims until a measured run exists.
  Labelled simulation evidence and non-isolated native regression records are retained.

## Architecture

The instrument architecture, event record format and verification plan are described in
[`docs/ARCHITECTURE.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/ARCHITECTURE.md). The repository boundary is fixed by
[`docs/adr/0001-repository-boundary.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/adr/0001-repository-boundary.md), the measurement
procedure and its stated limits by [`docs/MEASUREMENT_PROTOCOL.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/MEASUREMENT_PROTOCOL.md),
and the threat model by [`docs/THREAT_MODEL.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/THREAT_MODEL.md). The implemented simulation
and host file contract is in [`docs/HOST_ANALYSIS.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/HOST_ANALYSIS.md).
The source-bound vendor input procedure is in
[`hardware/icicle/README.md`](https://github.com/anulum/loop-timing-witness/blob/main/hardware/icicle/README.md); no Libero or board result is claimed.

The [system block diagram](docs/assets/loop-timing-witness-system-block-diagram.pdf)
illustrates the planned PolarFire SoC Icicle Kit instrument.

The planned contracts are machine-readable in [`measurement-domain.json`](https://github.com/anulum/loop-timing-witness/blob/main/measurement-domain.json)
(schema [`measurement-domain.schema.json`](https://github.com/anulum/loop-timing-witness/blob/main/measurement-domain.schema.json)): timebase, event
record layout, event profiles and the intervals derived from them, event buffer sizing, controller
placements and the run plan. Each run manifest binds a snapshot of this file by SHA-256. The
validator checks their internal consistency, for example that
the event buffer outlasts the slowest permitted drain at the highest sample rate and that the
timebase counter cannot wrap during a repeat.

The RTL stream contract is described in [`docs/FABRIC_WITNESS.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/FABRIC_WITNESS.md); the
integrated plant, monitor and injector are in [`docs/PLANT_WITNESS.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/PLANT_WITNESS.md).
Controller arithmetic, design, native interfaces and simulation limits are in
[`docs/CONTROLLERS.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/CONTROLLERS.md). Dedicated-hart firmware preparation, actual ISA
capture and analysis limits are in [`docs/AMP_SIMULATION.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/AMP_SIMULATION.md).
The IRQ-free Linux AMP logger, mailbox startup and board qualification requirements are in
[`docs/AMP_LINUX.md`](https://github.com/anulum/loop-timing-witness/blob/main/docs/AMP_LINUX.md).

## Repository layout

| Path | Content |
|---|---|
| `measurement-domain.json`, `measurement-domain.schema.json` | identity, boundary and planned measurement contracts |
| `run-manifest.schema.json` | versioned, provenance-bound run input contract |
| `amp-capture.schema.json` | actual dedicated-hart ISA logger receipt and artifact custody |
| `amp-plugin-build.schema.json` | original generation/compilation, native compiler, SDK, source/header and link provenance, and a counted variant's instrumentation |
| `capability-inventory.json` | generated public inventory, empty at `architecture_only` |
| `development-dependency-licences.json` | reviewed licence of every pinned development tool |
| `docs/` | architecture, measurement protocol, threat model, decision records |
| `papers/` | manuscript collection; no manuscript exists yet |
| `rtl/` | fixed-point controllers, plants, monitor, injector, timestamp capture and dual-clock stream |
| `controllers/` | dependency-free C and Rust kernels, streaming CLIs and API documentation |
| `runtime/rtl/` | native process transport through the actual production AXI simulation |
| `runtime/linux/` | UIO transport, native controller and AMP logger entries, bracketed PAC1934 IIO journal; hardware qualification pending |
| `benchmarks/` | matching native workloads, the closed-loop data harness and labelled timing records |
| `tools/` | host analysis, validators, inventory generator, repository guards and preflight runner |
| `tests/` | command-line, file and RTL-simulation tests |
| `.github/` | workflow definitions, workflow inventory and contribution metadata |

## Python package and native interfaces

The source tree's version is `0.4.0`. It is published as the analysis package on PyPI and as
the controller crate on crates.io.
The package installs the typed
`loop_timing_witness` API, packaged JSON schemas and the
`loop-timing-witness-analyze` command. The package analyses existing hash-bound
run records; native simulation, firmware preparation and hardware access remain
separate source tools with the dependencies stated in `VALIDATION.md`.

Install the published host analysis package in a Python 3.15 environment:

```bash
python -m pip install loop-timing-witness==0.4.0
loop-timing-witness-analyze path/to/manifest.json --output-dir report
```

The standalone `no_std` Rust controller is published as
[`witness-controller`](https://crates.io/crates/witness-controller). Version 0.4.0 follows the
project version; its library is unchanged since 0.1.0:

```toml
[dependencies]
witness-controller = "=0.4.0"
```

Its [versioned API reference](https://docs.rs/witness-controller/0.4.0/witness_controller/)
covers the PID state, coefficient validation and LQR step. Native execution and
board adapters remain source tools; the AMP kernel is not a registry crate.

From a source checkout with Python 3.15.3:

```bash
make venv
.venv/bin/loop-timing-witness-analyze path/to/manifest.json --output-dir build/report
```

The analyser reports absolute adjacent-cycle latency jitter
in JSON, summary and pair CSV files, and an SVG comparison. Counts expose missing
pairs; warm-up and missing cycles are never bridged. This addition is new in 0.2.0; the 0.1.0
artefact does not contain it. See the [definition and outputs](docs/HOST_ANALYSIS.md#latency-jitter).

The report writer supports Linux with capability-checked
`renameat2(RENAME_NOREPLACE)` publication. A destination created during staging
is preserved and the write fails. Other OS report publication remains unqualified;
the pure loading and calculation API below is independent of this native binding.
See the [host analysis contract](docs/HOST_ANALYSIS.md).

For programmatic analysis:

```python
from pathlib import Path

from loop_timing_witness.analyze_run import build_report
from loop_timing_witness.run_manifest import load_run

report, cycle_rows = build_report(load_run(Path("path/to/manifest.json")))
```

Both entry points validate schema identifiers, source/file hashes and run
provenance before analysis. A simulation record remains labelled as simulation.
The actual package-consumer check, `make python-package-tests`, builds both wheel
and source archive, installs them into independent environments and analyses
events produced by the real Icarus RTL path.

The [documentation website](https://anulum.github.io/loop-timing-witness/) contains
the source guides and Python, Rust and C/C++ API references. Native interfaces are
documented in the [controller contract](https://github.com/anulum/loop-timing-witness/blob/main/docs/CONTROLLERS.md),
the [Rust crate README](https://github.com/anulum/loop-timing-witness/blob/main/controllers/rust/README.md) and the AMP runtime contracts.
`make documentation-toolchain docs-site` builds the source documentation, Python
`pydoc`, both Rustdoc references and the C/C++ Doxygen declaration reference into
`build/docs-site`. Python has NumPy docstring checks. Rustdoc rejects missing public
items, warnings and broken intra-doc links. Doxygen rejects undocumented public
declarations, structure members and enum values. The site build refuses publication
if any maintained language reference is missing.

## Validation

Every gate and its exact scope are listed in [`VALIDATION.md`](https://github.com/anulum/loop-timing-witness/blob/main/VALIDATION.md). From a clean
checkout with Python 3.15:

```bash
make venv        # .venv from the hashed development lock
make preflight   # every local gate, failing closed on a missing tool
```

## Security

Report vulnerabilities privately as described in [`SECURITY.md`](https://github.com/anulum/loop-timing-witness/blob/main/SECURITY.md).

## Licence

AGPL-3.0-or-later, with a commercial licence available; see [`NOTICE.md`](https://github.com/anulum/loop-timing-witness/blob/main/NOTICE.md) and
[`LICENSES/`](https://github.com/anulum/loop-timing-witness/blob/main/LICENSES/). Licensing metadata follows REUSE 3.x ([`REUSE.toml`](https://github.com/anulum/loop-timing-witness/blob/main/REUSE.toml)).

## Citation

Citation metadata is in [`CITATION.cff`](https://github.com/anulum/loop-timing-witness/blob/main/CITATION.cff).
The [0.1.0 source archive](https://doi.org/10.5281/zenodo.23092361) is published on
Zenodo and binds source commit `1d12e0342d5320f62182fef41709773f3c555b50`.
The [GitHub release](https://github.com/anulum/loop-timing-witness/releases/tag/v0.1.0)
includes the same source ZIP and a provenance manifest with verified artifact hashes.
Published PyPI/crates.io 0.1.0 artifacts retain their original build provenance
and are not replaced by the later source archive.
The [0.2.0 source archive](https://doi.org/10.5281/zenodo.24222960) is a new version of the
same Zenodo record and binds the tagged 0.2.0 release commit; the
[0.2.0 GitHub release](https://github.com/anulum/loop-timing-witness/releases/tag/v0.2.0)
includes its source ZIP and provenance manifest.
The [0.3.0 source archive](https://doi.org/10.5281/zenodo.24263979) is the next version of that
record and binds the tagged 0.3.0 release commit; the
[0.3.0 GitHub release](https://github.com/anulum/loop-timing-witness/releases/tag/v0.3.0)
includes its source ZIP and provenance manifest; PyPI kept the 0.2.0 analysis package then, and
the 0.3.0 controller crate was published to crates.io on 2026-11-16 from commit `7ed2ce5`, whose
crate sources equal those of the 0.3.0 tag.
The [0.4.0 source archive](https://doi.org/10.5281/zenodo.24405489) is the next version of that
record and binds the tagged 0.4.0 release commit; the
[0.4.0 GitHub release](https://github.com/anulum/loop-timing-witness/releases/tag/v0.4.0)
includes its source ZIP and provenance manifest, and PyPI and crates.io carry the 0.4.0 analysis
package and controller crate.
Cite the software version and the commit you inspected. Software version numbers
do not establish physical board qualification or measured platform performance.

Native source-bound simulation capture is available through
[`tools/capture_native_simulation.py`](https://github.com/anulum/loop-timing-witness/blob/main/tools/capture_native_simulation.py); see the
[host analysis contract](https://github.com/anulum/loop-timing-witness/blob/main/docs/HOST_ANALYSIS.md#native-simulation-capture) for configuration,
retained source/binary provenance, the bound parent Python producer context and
observed tracking coverage. Optional
[Linux host load profiles](https://github.com/anulum/loop-timing-witness/blob/main/docs/HOST_ANALYSIS.md#linux-host-load-profiles) retain actual bounded
worker activity and scheduling facts; all captures remain simulation-only.

The source-bound neural verifier is available through the Python API and
`loop-timing-witness-analyze`, and through the standalone
[Rust analysis crate](analysis/rust/README.md) and
`loop-timing-witness-analyze-native`. The [neural analysis contract](docs/HOST_ANALYSIS.md#source-bound-neural-analysis)
defines exact source/runtime admission and independent source, capture,
numerical, completion and clock verdicts. This interface verifies simulated
acquisitions; it does not establish physical device qualification. The crate's
`loop-timing-witness-campaign-native` command analyses repeat campaigns as
`loop-timing-witness-campaign` does.

`make native-sbom` produces and verifies the complete locked native analysis
dependency inventory with `cargo-cyclonedx` 0.5.10. See
[native inventory validation](VALIDATION.md#native-dependency-inventory) for tool
installation, exclusive output directories and the source-package scope.

## Support development

Support the project through [GitHub Sponsors](https://github.com/sponsors/anulum),
[Buy Me a Coffee](https://buymeacoffee.com/anulum),
[Stripe](https://buy.stripe.com/4gM00kbiMdjAberaYz5J601),
[PayPal](https://www.paypal.com/donate?hosted_button_id=4X5F6DNT934HY) or
[TWINT](https://go.twint.ch/1/e/tw?tw=acq.lJTAypb8SL2s8vPg7fL0ubi2C220ajOH0BEQn1aKfEJIiIakLpt8jlEv8XdQ9tCp.).
For commercial licensing, [contact Anulum](https://anulum.li/contact.html).

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/brand/anulum_aaa_transparent.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>
