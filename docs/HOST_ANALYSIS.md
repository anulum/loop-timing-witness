<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
Loop Timing Witness — host analysis contract
-->

# Host analysis contract

`tools/analyze_run.py` accepts one versioned run manifest and writes a report directory. The
event-capture RTL and its testbench produce binary input in simulation. No board measurement or
instrument acceptance has been performed; a simulation report has `evidence_status:
simulation_only` and cannot be cited as a PolarFire SoC result.

```bash
.venv/bin/python tools/analyze_run.py path/to/manifest.json --output-dir path/to/new-report
```

The Python distribution is named `loop-timing-witness` and requires Python 3.15 or later since
0.2.0; the earlier 0.1.0 release accepts Python 3.13.
Its installed command runs the same analysis implementation:

```bash
loop-timing-witness-analyze path/to/manifest.json --output-dir path/to/new-report
```

The public Python API loads and verifies the manifest before calculating a report:

```python
from pathlib import Path

from loop_timing_witness import build_report, load_run

inputs = load_run(Path("path/to/manifest.json"))
report, cycle_rows = build_report(inputs)
```

The wheel includes the analysis dependency closure, JSON contracts and `py.typed` marker.
It does not require a source checkout to analyse a retained capture. Schemas shipped inside the
package are checked against the repository contracts; each run still supplies its own hash-bound
measurement-domain snapshot. Firmware preparation, capture execution and vendor-tool projects
remain repository build surfaces. Local distribution verification does not establish publication
on PyPI or qualify a board instrument.

Report-directory publication, since 0.2.0 and in locally built Python distributions,
is supported on Linux with an available `renameat2(RENAME_NOREPLACE)` native binding, kernel and
target filesystem. The writer resolves this binding lazily and exercises it in a disposable
sibling capability directory before staging report artefacts. An unavailable binding or failed
capability probe refuses publication; there is no check-then-rename fallback. Other operating
systems require explicit activation and equivalent native publication tests before support is
claimed. The pure `load_run` and `build_report` APIs do not use this publication binding; the
package and its portable wheel tag do not imply a report-writing guarantee on another OS.

The output path must not exist, including as a dangling symlink. The tool validates the JSON and
every referenced SHA-256, decodes the binary events, analyses the series, writes all outputs to
a sibling temporary directory and atomically publishes it only after every write succeeds.
The native no-replacement operation refuses a destination created during staging, preserving
the competing path and removing the staged report. An invalid run can still
produce a report: `valid: false` and `invalid_reasons` retain the reason. Malformed inputs fail
without a report. The source and hardware artefacts are checked as files, not accepted merely as
hash strings. The tool accepts relative paths within the run directory only. Every run input is
opened non-blocking and judged on the opened descriptor: a directory is refused as `open` refuses
it, and a FIFO is refused with `EINVAL` instead of stalling the reader; a device such as
`/dev/null` reads as a file does. Inputs have no size limit beyond the memory of the analysing host.

## Inputs

[`run-manifest.schema.json`](../run-manifest.schema.json) is the Draft 2020-12 schema for
`loop-timing-witness.run-manifest.v1`. The manifest declares the UTC start, source kind and tool,
profile, placement, controller coefficients, plant and fixed-point format, sample period, run
length and warm-up (the run length at most 2^32 cycles, the most the event record's 32-bit `cycle`
field can number), load case, fault schedule, file paths and SHA-256 values, instrument state and
operator notes. It includes a hash-bound copy of `measurement-domain.json` in the run directory;
the host interprets event codes, rails and interval definitions from that verified copy. A board
declaration additionally requires the hashed bitstream, firmware, Linux image and controller
binary files, a complete power file, an instrument floor, four acceptance flags, room
temperature and board-only supply. CONTROL board declarations also require complete tracking;
COMPUTE declarations require tracking to be `null`. Those declarations cannot substitute
for actual board acceptance records; independent board qualification remains a separate gate.
A report from such a declaration is labelled `board_declaration_unverified` until external
qualification verifies the board evidence.

JSON input rejects nonfinite tokens (`NaN`, `Infinity` and `-Infinity`) and
decimal or exponent values that overflow to a nonfinite number. This applies
inside nested objects and arrays, including worker readiness and receipts.
Finite numeric values and quoted strings naming those tokens remain valid.

A run manifest that breaks its schema is refused with the first failing document
location, for example `run manifest files/events: does not satisfy the run manifest
schema`. A run-bound measurement domain that breaks its schema is refused with every
distinct failing location, in document order. Neither refusal repeats the schema
validator's own wording.

A `$` in a schema pattern is the end of the text, as in ECMA-262, in both analyses.
Python's `re` also lets it match before one final line feed; the package does not, so
a digest, name or identifier with a line feed behind it is refused at its location.

`started_utc` must be one RFC 3339 date-time in UTC: `YYYY-MM-DDTHH:MM:SS`, optional
fractional seconds of any length, then `Z`, `+00:00` or `-00:00`. `T` and `Z` may be
lower case. The date and time must name a real instant, so a leap second or
30 February is refused, as is any other offset; the refusal is
`started_utc must be an RFC 3339 date-time in UTC`. Parsing does not rewrite
`started_utc`: the original value is retained in the loaded manifest and report.

The 16-byte event record is little-endian: `event_type` u8, zero reserved byte u8, zero reserved
word u16, `cycle` u32 and `timebase_ticks` u64. The repository
[`measurement-domain.json`](../measurement-domain.json) defines the current event codes and
intervals; each run keeps its own verified snapshot. The decoder refuses partial records,
nonzero reserved fields, unknown or wrong-profile codes, events outside the declared
cycle range, non-monotonic cycle or tick order, and duplicate event kinds in one cycle. Its
capture-module source and Icarus simulation testbench are under [`rtl/`](../rtl/) and
[`tests/rtl/`](../tests/rtl/).

The optional tracking CSV has the exact header `cycle,reference,output` and one finite decimal
observation per analysed control cycle. `reference` and `output` have the unit named by
`plant.tracking_unit`. The optional power CSV has the exact header
`timebase_ticks,rail,voltage_v,current_a,energy_j`; energy is a cumulative joule counter, and all
four rails from the measurement-domain contract must occur at each fabric tick. Voltage, current
and energy are finite and nonnegative. Every series value is written in one plain form: ASCII,
an optional sign, digits with an optional decimal point and an optional exponent, with at most 28
significant digits and a magnitude of zero or from 10^-99 up to 10^100. Cycle and tick counts are
ASCII decimal integers below 2**64. Within these bounds every sum, product and quotient in the
default 28-digit decimal context is exact or correctly rounded, and every result converts to a
finite float. The run manifest may declare either auxiliary file as `null` for an incomplete
simulation run. A CONTROL board run requires both files. A COMPUTE
board run requires power and declares tracking as `null`. Missing data remains
`unavailable` in the report; it is never substituted.

A run may also declare `files.kernel_trace`, the kernel trace that a
[trace stop](PLANT_WITNESS.md#kernel-trace-stop) ended, with its SHA-256. The analysis does not
read the trace; it verifies its digest like every declared file and reports it among the input
hashes, so the trace stays bound to the run whose deadline miss stopped it.

## Native simulation capture

```bash
.venv/bin/python tools/capture_native_simulation.py configuration.txt \
  --output-dir path/to/new-native-run --thermal 0
```

The command freezes the Makefile, controller C sources, native runtime and production RTL,
then compiles and executes that snapshot. The complete configuration format is documented in
[`PLANT_WITNESS.md`](PLANT_WITNESS.md). `--thermal 1` compiles the thermal plant; zero selects
the mechanical plant. Each run retains the executable, compiler versions, build and native logs,
original binary events, raw controller trace and
[`native-run.schema.json`](../native-run.schema.json) metadata. The metadata records the actual
controller coefficients, reference, full fault duration, overload work and completion counters.
The producer checks event count, missed deadlines and run length against the decoded capture.
Failed runs retain their artifacts; an existing output directory is refused.

### Linux real-time context

The native metadata also records `host_kernel`, the Linux real-time context the run started
under, read once by [`kernel_context.h`](../runtime/linux/kernel_context.h) before the run
acquires its device or outputs. It is a record of the host, not a timing qualification:

| Field | Source | Meaning |
|---|---|---|
| `release`, `version` | `uname(2)` | Kernel release and build string; the build string names the preemption model, for example `PREEMPT_DYNAMIC` or `PREEMPT_RT`. |
| `realtime` | `/sys/kernel/realtime` | True when the file reads `1` (a PREEMPT_RT kernel); false when it is absent. |
| `isolated_cpus` | `/sys/devices/system/cpu/isolated` | CPUs isolated from the scheduler at boot, as a CPU list; empty when none. |
| `nohz_full_cpus` | `/sys/devices/system/cpu/nohz_full` | CPUs in full dynamic tick mode; empty when none, null when the kernel has no full dynamic tick. |
| `boot_parameters` | `/proc/cmdline` | The boot parameters with the keys `isolcpus`, `nohz`, `nohz_full`, `rcu_nocbs`, `rcu_nocb_poll`, `irqaffinity`, `kthread_cpus`, `preempt`, `threadirqs`, `skew_tick`, `idle`, `cpuidle.off`, `processor.max_cstate`, `intel_idle.max_cstate`, `nosoftlockup`, `nowatchdog`, `nmi_watchdog`, `clocksource`, `tsc` and `mitigations`, in boot order. |
| `locked_memory_kib` | `VmLck` of `/proc/self/status` | Memory the run process had locked before the run. |
| `cpu_dma_latency_us` | `/dev/cpu_dma_latency` | The current CPU latency PM QoS target in microseconds; null when the device cannot be opened, which is normal without root. Opening it adds a request at the default value, so reading constrains nothing. |

The isolated CPU list, the command line and the process status must exist. Every source except
the CPU latency device must be readable when it exists, and each must have its kernel format. A
missing required source, an unreadable one, a malformed one, or recorded text outside printable
ASCII or containing `"`, `\`, `[`, `]` or `^` refuses the run before it starts. The member is
optional in the schema, so metadata written before it was added stays valid.
Each capture also freezes the actual loaded parent project tools, Python package
and packaged JSON contracts. Their original paths, resolved locations and SHA-256
values are recorded in `producer_context.json`, alongside the Python interpreter,
platform and runtime dependency versions. The manifest binds that document and
every retained source member through `source.files`. The producer verifies both
original and frozen bytes after native execution and before writing its report;
changed source locations, source bytes or context metadata refuse acceptance.
The Python `capture_simulation` API also rejects plant modes outside zero/one and FIFO
address widths outside one/fourteen before allocating a run. A native failure remains a
failure even if event, trace and metadata files were completed; only the documented FIFO
overflow exit produces an invalid report with retained observations.

Native runs declare `tracking_sampling: observed`. Their tracking rows correspond exactly to
captured `SAMPLE_READ` cycles, including the warm-up prefix. Dropped reads are never filled.
The analyzer reports observed sample count, expected cycle count, missing cycles and coverage
fraction. Partial coverage remains invalid for a complete run; its RMS and peak describe only
observed cycles and may be biased by missing samples. A header-only series is accepted only
when the capture has no sample reads, and produces no error metric. Omitting `tracking_sampling`
or declaring `complete` retains the original requirement for every analyzed cycle.

These runs remain `simulation_only` and contain no power series or hardware acceptance claims.
The command forwards optional native `--cpu N`, `--scheduler normal|fifo` and
`--priority N`. The hash-bound metadata records the actual startup policy and allowed
CPU mask; see [native scheduling](PLANT_WITNESS.md#native-linux-scheduling).
Host controller calculation does not advance model time; explicitly configured modeled overload
advances it separately. They establish native/RTL integration, not physical processor latency.

### Linux host load profiles

```bash
.venv/bin/python tools/capture_native_simulation.py configuration.txt \
  --output-dir path/to/new-loaded-run --thermal 0 \
  --load-profile memory --load-cpu 2 --load-working-set-bytes 1048576
```

Select a CPU from the launching process's actual allowed affinity. `--load-profile` and
`--load-cpu` must occur together. Worker CPU selection is independent of the native
`--cpu` option: select the same CPU for shared CPU contention, or separate allowed CPUs
for those requested placements. No automatic native CPU isolation is applied. The five profiles are `idle`, `cpu`, `memory`, `network`
and `storage`; without these options capture creates no extra worker. Buffers and working
files are bounded between 4096 and 16777216 bytes; loopback UDP datagrams are limited to
60000 bytes. CPU arithmetic and idle do not allocate the requested buffer. The worker uses
`SCHED_OTHER`, priority zero and the explicit CPU, and records kernel policy readback.
It reports readiness after one completed workload chunk, runs while the native process
executes, and is stopped and reaped before capture completes. It does not change the
launching process's scheduling or affinity.

Memory work reads and modifies one byte per 64-byte stride. Network work sends and verifies
private loopback UDP datagrams; it is not NIC traffic. Storage work writes, fsyncs and reads
back an exclusive bounded working file; this does not establish uncached block-device load.
The owned file and worker log remain in `host_load_workspace/`. Resource and native failures
retain their artifacts and remain failures. The standalone
[`linux_load.py`](../tools/linux_load.py) CLI can wrap an explicitly selected absolute native
executable with the same profiles, exclusive `--journal` and `--workspace` paths and a
bounded `--timeout`, by default 120 seconds on the reference profile multiplied by the
executing host's declared timeout scale; see
[Host-derived limits](../VALIDATION.md#host-derived-limits).

The launcher owns both control and readiness pipes through
[`worker_channels`](../tools/linux_load_channels.py). It closes its child-end copies after
process creation and the control writer when stopping the worker, so EOF does not depend on
garbage collection. Process groups are stopped and reaped before remaining pipe resources
are released. An already released descriptor is never closed again after its number is reused.

Readiness must be a complete UTF-8 JSON line within ten seconds on the reference profile,
scaled for the executing host, and at most 4096 bytes including its newline. The reader uses
one deadline across all pipe chunks, requires Boolean `true` and a positive integer PID, and
verifies that PID against the owned worker. Partial lines, early EOF, oversized frames, repeated
JSON member names and numeric substitutes for these fields are refused before native execution.
The completed worker receipt uses the same strict JSON decoder, including repeated-member refusal
inside nested counter objects.

Loaded captures freeze the host load implementation, including the worker, configuration,
launcher, readiness reader, pipe ownership, process cleanup and shared strict JSON decoder
sources. The parent package copy includes the actual JSON decoder implementation
behind the compatibility shim; the worker keeps its separate frozen source copy.
The manifest binds `host_load.json`, the worker receipt/log and optional storage data by SHA-256. The
receipt follows [`host-load.schema.json`](../host-load.schema.json), preserves actual
native return code and PIDs, policy, operation totals and monotonic time brackets. The
analyzer rejects inconsistent counters, resource scopes, CPU binding, run profile and
native completion status. It copies the validated receipt to `report.host_load` and retains
its digest. Counters cover the entire worker span, including work before and after the
enclosed native interval. They do not establish uninterrupted activity or operation totals
restricted to that interval. Host monotonic timestamps are not fabric event timestamps;
fixed simulation clocks still establish no physical processor timing or power result.

The Python capture API accepts `CaptureOptions(fifo_address_bits=8, host_load=...)` for
build capacity and optional `LoadConfiguration`. Invalid options are rejected before output
allocation. The C/Rust/RTL controller arithmetic is unchanged; this workload lifecycle is
implemented by the host Python tools.

### Native completion and FIFO loss

Native captures declare an optional hash-bound `native_metadata` file in the run manifest.
The analyzer validates its schema, source kind, controller coefficients, plant, cycle count
and sample period against the run. The native fault kind, cycle and delay duration must
also match the declared fault schedule, including an empty schedule for an unfaulted run.
`native_completion` preserves the program's final live
sample/record/miss/overflow/safe counters. The event file's record count, reference records
included, and the overflow must always agree with the receipt, as the native drain and the AMP
logger count every record they take from the fabric. With zero overflow, full-run deadline count, misses, sample reads and safe state must
agree too. This check includes the warm-up prefix even when reported metrics exclude it. Existing
manifests without a native receipt retain their original analysis path.

With declared overflow, captured-event misses can differ from live misses: losing `ACT_WRITE`
can make an on-time command appear absent, and losing `DEADLINE` removes its observation.
The report retains both values, states this inference limit and remains invalid. The receipt
does not fill events or establish missing intervals. Malformed events, missing observed read
records, or a lost declared fault anchor can still prevent report construction; the original
artifacts remain available for diagnosis.

```bash
.venv/bin/python tools/capture_native_simulation.py configuration.txt \
  --output-dir path/to/new-overflow-run --fifo-address-bits 1
```

`--fifo-address-bits` selects the actual compiled FIFO capacity, from 2 to 16384 records;
the default is 256. The source-bound `build_parameters.json` and build log retain the selected
capacity, group queue, period and plant. The copied measurement-domain file retains the
repository architecture contract; these experimental compile parameters describe the simulated
instance. A confirmed overflow returns failure while retaining its manifest and invalid report
when the surviving records can be analyzed. A failed native run without a valid completion
receipt is not converted into a successful capture. No buffer experiment qualifies board
acceptance or advances an instrument acceptance flag.

## Closed-loop benchmark data

Campaign-scale benchmark data come from the production closed loop
[`control_plant_witness`](../rtl/control_plant_witness.sv): plant, reference generator,
deadline monitor, fault injector, event capture and dual-clock FIFO, unchanged. A Verilator
harness, [`benchmarks/closed_loop_harness.cpp`](../benchmarks/closed_loop_harness.cpp), clocks
it at the minimum declared period of 5000 ticks with the production FIFO depth. A simulated
service stands in for an interrupt-driven bare-metal loop. It reads each sample and writes
each command at offsets drawn from a seeded SplitMix64 sequence, and it computes the command
with the production C PID kernel. The offsets are a declared stimulus, not processor
execution time.

```bash
make closed-loop-harness
.venv/bin/python tools/closed_loop_run.py --output path/to/new-campaign \
  --cycles 1000000 --repeats 5 --seed 1
```

Each repeat directory holds:

- the drained 16-byte events (`events.bin`);
- the raw Q8.24 plant trajectory (`trajectory.csv`) and the tracking series derived from it;
- `stimulus.json`, which records every harness argument and the RTL build parameters;
- the harness summary, the measurement domain and the run manifest;
- a snapshot of the RTL, the harness, the controller sources, the Makefile and the harness
  binary.

All of these are bound by SHA-256. `campaign.json` orders the repeats; repeat `i` uses
seed `seed + i - 1`. Repeats run in parallel up to `--jobs`, which defaults to the host's
CPU count.

The stimulus is deterministic: the same seed reproduces every data byte. One write in every
97 cycles is withheld, which gives a single deadline miss below the trip limit. One delay
fault of three periods, eight cycles before the end, trips the deadline monitor, so the last
cycles run in the safe state. The command checks the harness's withheld writes and deadline
misses against these rules and refuses a run that differs. The harness refuses an event FIFO
loss, a trajectory without one row per cycle, an interrupt off the declared period, and any
unknown, missing or out-of-range argument. A failed repeat keeps its evidence; an existing
output directory is refused. Each harness run has a policy hang guard of 100 000 simulated
ticks per second, scaled by `WITNESS_HOST_TIMEOUT_SCALE`.

RTL simulation has no power monitor, so `files.power` is `null`. Every report therefore
states `power series unavailable` and is invalid as measurement evidence, and a campaign of
these repeats is reported `INCOMPLETE` with no pooled repeat. The data exercise the event,
interval, jitter, fault and tracking analysis at scale; they are not a physical timing claim.
The [native simulation capture](#native-simulation-capture) remains the integration path for
the native runtime; it advances the AXI model every simulated nanosecond, which is too slow for
10⁶-cycle repeats.

## Control-run analysis timing

[`tools/benchmark_control_runs.py`](../tools/benchmark_control_runs.py) times both published
analysis implementations on a closed-loop campaign. The Python commands run as
`python -m loop_timing_witness.analyze_run` and `python -m loop_timing_witness.analyze_campaign`,
the modules behind `loop-timing-witness-analyze` and `loop-timing-witness-campaign`. The native
commands are `loop-timing-witness-analyze-native` and `loop-timing-witness-campaign-native`.

The measurement runs one warm-up pass and five measured passes:

- Each pass analyses every repeat run, then the campaign, once with each backend.
- Each child is pinned to one CPU with `taskset`.
- The wall time runs from process creation to reaping. It includes interpreter or program
  start-up, input verification and report publication, which is what a user of the command
  waits for.
- Peak resident memory and CPU time come from the child's own `wait4` record.
- Every pass requires both backends to exit with the same status, print the same text and
  publish byte-identical report files. A difference refuses the measurement, as does any change
  to the producers, the native commands or the inputs.
- Percentiles are inclusive and linearly interpolated.

```bash
make closed-loop-harness
.venv/bin/python tools/closed_loop_run.py --output build/control-run-campaign \
  --cycles 200000 --repeats 5 --seed 1
cargo build --release --offline --locked --message-format=json \
  --manifest-path analysis/rust/Cargo.toml \
  --bin loop-timing-witness-analyze-native --bin loop-timing-witness-campaign-native
# copy the two executables that Cargo reports into build/native-commands
.venv/bin/python tools/benchmark_control_runs.py --campaign build/control-run-campaign/campaign.json \
  --native build/native-commands --output build/control_run_analysis.local.json \
  --cpu 0 --label local
```

The campaign holds five repeats of 2·10⁵ cycles, 10⁶ cycles in all. Its events, tracking and
stimulus files are deterministic. The workstation and ML350 produced identical SHA-256 values,
which the artefact records. The workflow
[`control-run-benchmark.yml`](../.github/workflows/control-run-benchmark.yml) regenerates the
campaign on the fixed hosted runner. It refuses data that differ from the committed local
artefact, measures with `--label ci` and uploads the result with a runner receipt.

Recorded measurements, side by side:

- hosted: [`control_run_analysis.json`](../benchmarks/control_run_analysis.json), workflow run
  44889469582 at the release commit `5fc0873` (tag `v0.4.0`), on the GitHub-hosted `ubuntu-26.04`
  runner (AMD EPYC 7763, 4 logical CPUs, load average 1.3–2.5);
- local: [`control_run_analysis.local.json`](../benchmarks/control_run_analysis.local.json), base commit
  `30db584` (weakly-hard deadline metrics and the reference timebase in every report), on ML350:
  two Intel Xeon E5-2640 processors, 24 logical CPUs, `schedutil` governor, child pinned to CPU 16.
  Other jobs ran on the other CPUs, with a load average of 15.6 at the start and 13.0 at the end,
  so the local evidence is non-isolated. From `30db584` to the release commit the analysis code
  changed only in the crate's version, so both records measure the same analysis.

| Command | Cycles | Backend | Hosted P50 | Hosted P95 | Hosted mean | Hosted peak memory | Local P50 | Local P95 | Local mean | Local peak memory |
|---|---|---|---|---|---|---|---|---|---|---|
| run | 2·10⁵ | Python | 17.49 s | 17.87 s | 17.49 s | 766 MiB | 24.02 s | 29.37 s | 24.75 s | 764 MiB |
| run | 2·10⁵ | native | 0.75 s | 0.76 s | 0.75 s | 201 MiB | 1.82 s | 2.18 s | 1.84 s | 201 MiB |
| campaign | 10⁶ | Python | 59.55 s | 59.81 s | 59.44 s | 997 MiB | 61.85 s | 65.64 s | 62.07 s | 983 MiB |
| campaign | 10⁶ | native | 2.35 s | 2.94 s | 2.50 s | 395 MiB | 5.48 s | 6.25 s | 5.60 s | 395 MiB |

The native speed-up of the mean is 23.3× hosted and 13.5× local for a run, and 23.8× hosted and 11.1×
local for a campaign. Hosted runners are assigned per job and their processors differ between runs.
The previous hosted record measured `c87b3e3`, before this release's analysis changes, on an
`ubuntu-24.04` AMD EPYC 9V74 runner: 21.7× and 25.0×, native run peak memory 237 MiB. Earlier
dispatches measured the in-memory tables before `14f67b8`: an AMD EPYC 9V45 runner at `c0936da`
(3.9× and 25.9×, native run peak memory 1.60 GiB), an AMD EPYC 9V74 runner at `2d5cd26` (4.0× and
24.5×) and an Intel Xeon 6975P-C runner at `5d67140` (4.2× and 20.8×). Compare figures only with
the host each artefact records.

The run command publishes per-cycle interval and jitter tables, 37.7 MB and 75.2 MB for one
repeat. The native run command writes them row by row, as they are formed, and peaks at about 0.26
times Python's memory on the hosted runner and on ML350; until `14f67b8` it built them in memory
first and peaked at about 2.1 times Python's. The numbers time host analysis of RTL simulation
data. They are not controller, processor or hardware timing.

## Calculations

Same-cycle event intervals are differences of captured fabric ticks. For `CONTROL`, a deadline
is missed when no `ACT_WRITE` precedes that cycle's `DEADLINE`; a write at the deadline is late.
Fault-detection latency is `FAULT_DETECTED − FAULT_INJECTED`. Time to safe state is measured from
the first consecutive missed deadline to `SAFE_STATE`. A fault schedule must match the captured
injection cycles. The event file is invalid for a complete run if a cycle anchor is absent or
the FIFO overflow count is nonzero.

A profile's reference events, the `CONTROL` profile's `PPS` (code 18), are decoded apart from the
cycle events. The fabric writes a pulse-per-second record into a write slot that no cycle event
claims, so it may follow cycle records with later counter values; its cycle field holds the
reference's own sequence number. Each reference record needs zero reserved bits, and its sequence
number and counter value must exceed those of the previous record of the same kind; a gap in the
sequence numbers is an edge that arrived while the previous one still waited. The cycle checks,
intervals and completeness never see these records.

For every interval the tool reports the sample count, observation duration in ticks, median,
p95, p99, p99.9 and maximum. Percentiles use linear interpolation at position `(n − 1) × p` in
the sorted samples. Control error is the RMS and peak absolute value of `reference − output`
after warm-up. Power uses differences of the four cumulative rail counters between consecutive
fabric-tick samples. It divides the sum by the count of cycle anchors in those windows, reporting
mean joules per cycle per rail and total, plus window and cycle counts. It makes no instantaneous
per-cycle energy claim. A power series that does not cover every analysed cycle is refused. When
warm-up cycles are discarded, the first contributing power window must start at or after the
first analysed cycle; a window spanning warm-up and analysed cycles is refused.

Every report carries the run's source kind, input hashes, timebase resolution, instrument floor,
sample counts, observation duration and stated limits. The current `valid` flag means the input
series are complete and have no declared overflow; `simulation_only` remains simulation even when
`valid` is true. Physical instrument acceptance and public measured claims require the separate
hardware gates in [`MEASUREMENT_PROTOCOL.md`](MEASUREMENT_PROTOCOL.md).

## Outputs

### Latency jitter

Since 0.2.0 the analyser adds `events.jitter` and the method identifier
`absolute_cycle_to_cycle_latency_change.v1` to the existing analysis-report v1
summary. These derived fields do not change the event, domain or run-manifest
input contracts. The Python 0.1.0 artefact does not contain them.

For each periodic interval, let `L[c]` be its same-cycle latency in fabric ticks.
The jitter sample for adjacent analysed cycles is `abs(L[c] - L[c-1])`.
Both endpoints must be observed in both cycles. Warm-up cycles are excluded
before pairing; missing cycles or endpoints never create a pair across a gap.
This is a project-specific measure of cycle-to-cycle latency variation, distinct
from deviation of the sampling period from its nominal value. Occasional
fault-detection and safe-state intervals retain their latency distributions and
do not receive periodic jitter statistics.

Jitter uses the same Type-7 median, p95, p99, p99.9 and maximum as latency.
`sample_count` counts contributing adjacent pairs, not events or latency samples.
`latency_sample_count` is separate. For `N` declared post-warm-up cycles,
`expected_pair_count` is `max(0, N-1)`; `missing_pair_count` and
`pair_coverage_fraction` expose missing observations. Complete nonempty pairing
is `available`, incomplete nonempty pairing is `partial`, and zero pairs are
`unavailable`. No-pair quantiles are null, including a one-cycle window;
observed constant latency has zero jitter. Partial distributions describe only
observed pairs and can be biased by missing events. This status is independent
of the report's existing input-validity and physical-evidence fields.

`peak_to_peak_ticks` reports `max(L) - min(L)` separately, with at least two
latency observations. It can be available across a gap even when no adjacent
pair exists; it never substitutes for the jitter distribution. `cycle_jitter.csv`
retains both cycles, both latencies, signed `delta_ticks` and nonnegative
`absolute_delta_ticks` for independent recalculation. All tick-valued fields
convert to nanoseconds by multiplication with `timebase_resolution_ns`.
Jitter CSV rows carry the run identity, evidence status, method, resolution and
declared instrument floor; the summary also retains the observation duration.
The floor is recorded without correction or subtraction. No simulated jitter
qualifies a physical instrument or a pooled repeat campaign.

| File | Content |
|---|---|
| `report.json` | Canonical JSON summary with evidence status, validity, metrics and limits |
| `interval_summary.csv` | One row per interval with count, distribution and duration |
| `cycle_intervals.csv` | Individual same-cycle intervals for audit and independent recalculation |
| `jitter_summary.csv` | Per-interval absolute-change distributions, pair coverage and latency spread |
| `cycle_jitter.csv` | Contributing adjacent-cycle pairs with signed and absolute latency changes |
| `interval_p99.svg` | Labelled p99 comparison of available event intervals |
| `jitter_p99.svg` | Labelled p99 absolute adjacent-cycle latency changes, including observed zeroes |
| `energy_per_cycle.svg` | Rail comparison when a complete power series exists |

Each CSV row and SVG title carries the evidence status, so a detached simulation artefact retains
its provenance. The SVG charts are visual summaries. The JSON and CSV carry numeric results.

### Tail quantile intervals

`python -m loop_timing_witness.tail_intervals REPORT_DIRECTORY` gives, for every periodic interval
of a published report, the p95, p99 and p99.9 estimates with 95 % confidence intervals
([`tail_intervals.py`](../src/loop_timing_witness/tail_intervals.py),
[`tail_statistics.py`](../src/loop_timing_witness/tail_statistics.py)). It reads the report's
`cycle_intervals.csv` in cycle order, requires each interval's rows to give the report's sample
count and quantiles exactly, and names both files by SHA-256 in its result
(`loop-timing-witness.tail-intervals.v1`). The bootstrap sorts about a thousand resamples per
interval, so it is a separate step rather than part of every analysis: about 10 s per interval of
2·10⁵ cycles in Python. The native crate exposes the same computation as
`witness_analysis::control_tail::tail_quantiles`. Successive cycles are not
independent, so the intervals come from the moving-block bootstrap
([Künsch, 1989](https://doi.org/10.1214/aos/1176347265)): each of 1,000 resamples joins blocks of
`b` consecutive samples, drawn uniformly from the `n − b + 1` starting positions, and is cut to `n`
samples; the interval runs from the 2.5th to the 97.5th Type-7 percentile of the resampled
quantiles. `b` is the integer ceiling of `n^(1/4)`, the order that
[Hall, Horowitz and Jing (1995)](https://doi.org/10.1093/biomet/82.3.561) derive for the optimal
block length when the bootstrap estimates a one-sided distribution function. Block starts are the
outputs of SplitMix64 from the fixed seed `0x4c54572d5441494c`, modulo `n − b + 1`, so the Python and
Rust analyses report the same bounds bit for bit. The Python implementation sorts only each
resample's samples above the series' 90th percentile, which hold the needed order statistics in
all but rare cases, and sorts the whole resample otherwise; both give the result of a full sort.

A quantile `p` is `reportable` only when ten samples are expected beyond it, `n·(1 − p) ≥ 10`:
200 samples for p95, 1,000 for p99 and 10,000 for p99.9. A quantile below that keeps its estimate,
which equals the distribution's, with null bounds; `resamples` is zero when no quantile of the
interval is reportable. Each entry holds `sample_count`, `block_length`, `resamples`, `confidence`
and, per quantile, `estimate`, `reportable`, `lower` and `upper`, in ticks. Tail claims in a
published result are made with these intervals.

### Weakly-hard deadline metrics

`events.control.weakly_hard` describes how the missed deadlines cluster, in the `(m, K)` model of
[Bernat, Burns and Llamosí (2001)](https://doi.org/10.1109/12.919277): a loop meets `(m, K)` when no
`K` consecutive deadlines hold more than `m` misses. `maximum_misses_in_window` gives, for `K` of 2,
3, 5, 10, 20, 50, 100 and 1,000 consecutive observed deadlines, the largest number of misses in any
such window (null when the run has fewer deadlines), so the loop meets `(m, K)` exactly when that
number is at most `m`. `longest_miss_run` is the longest run of consecutive misses and
`observed_deadlines` the number of deadlines in cycle order. A deadline is missed as in the
[calculations](#calculations).

### Pulse-per-second reference timebase

`reference_timebase` describes the run's [pulse-per-second edges](PLANT_WITNESS.md#pulse-per-second-reference),
or is null when the run has none. It counts the `edges`, names the `first_sequence` and
`last_sequence` and gives the `missing_edges` the sequence skips, the edges the buffer could not
record. The first edge anchors the reference. A later edge is accepted when its counter distance to
the previous accepted edge, at the domain's `clock_hz`, is a whole, positive number of seconds
within one part in a thousand of that distance, and the accepted seconds stay within 2^53, the
largest whole count a float holds exactly; any other edge, such as a second rising edge from a
ringing input, is counted in `rejected_edges` and left out. The accepted edges' seconds are the
sums of those whole numbers, and `seconds` is the span from the first to the last: a pulse the
reference did not send leaves a two-second step instead of shifting every later second, and
`seconds` then exceeds `last_sequence − first_sequence` by the pulses the reference skipped. With
two or more accepted edges an ordinary least-squares line through (second, counter value) gives
`ticks_per_second` and `scale_error_ppm`, the counter's rate against `clock_hz` in parts per
million, with the `max_abs_residual_ticks` and `scale_standard_error_ppm`, the slope's standard
uncertainty. That uses the residual variance (`n − 2` degrees of freedom), but never less than the
counter's own quantization, a uniform error within one tick (variance `1/12` tick squared) per
edge, so two edges, or edges that all fall on whole ticks, still report the resolution the counter
allows instead of zero; with three or more accepted edges `residual_rms_ticks` is the residuals'
root mean square. The sums run left to right in plain double-precision arithmetic, in the same order in Python
and Rust, so both analyses give the same bits; the shared corpus
`analysis/rust/tests/data/control-reference-cases.json` holds the cases. The numbers describe the
counter relative to the reference: the reference's own frequency error is not inferred and is added
from its declaration, as the [measurement protocol](MEASUREMENT_PROTOCOL.md#pulse-per-second-reference)
states. A simulated pulse has no physical second: the plant test's pulses, 110,000 ticks apart at
the declared 100 MHz, are not whole seconds, so their later edges are rejected and that run checks
the decoding and the rejection; the fit's arithmetic is checked on the shared corpus.

### Energy method and frequency sweep

The report's `energy` block names its method, `window_mean`: per-rail and total joules per cycle
are each rail's energy over the sampler windows holding analysed cycles, divided by those cycles,
with the window and cycle counts. `python -m loop_timing_witness.energy_sweep DECLARATION` fits the
marginal energy per cycle from several such reports, as the
[measurement protocol](MEASUREMENT_PROTOCOL.md#energy) describes. The declaration is:

```json
{"schema": "loop-timing-witness.energy-sweep.v1", "temperature_tolerance_c": 1.0,
 "runs": [{"report": "run-1000/report.json", "cycle_rate_hz": 1000, "temperature_c": 25.0}]}
```

Report paths are relative to the declaration. The result (`loop-timing-witness.energy-sweep-result.v1`)
gives, per rail and for all rails together, `static_power_w`, `marginal_energy_j`, their standard
errors and `r_squared` (null when the powers do not vary), with the run identifiers, the cycle
rates and the temperature span.

## Repeat campaigns

A run manifest describes one repeat; it has no repeat index or reboot record. A
`loop-timing-witness.repeat-campaign.v1` manifest
([`repeat-campaign.schema.json`](../repeat-campaign.schema.json)) adds them. It lists repeats
`1, 2, 3, ...` in order. Each repeat binds one run manifest inside the campaign directory by
path and SHA-256 and declares `rebooted_before_run`.

```bash
loop-timing-witness-campaign path/to/campaign.json --output-dir path/to/new-report
```

```python
from loop_timing_witness import build_campaign_report, load_campaign

report = build_campaign_report(load_campaign(Path("path/to/campaign.json")))
```

`load_campaign` verifies each run manifest digest and passes those exact bytes to `load_run`,
which validates the run as usual. The campaign manifest is decoded with the same bounded JSON
rules as a run manifest. The whole campaign is refused for a document nested more than 64 deep,
an integer outside 64 bits or an unpaired surrogate escape, a schema error, an index out of
order, a path outside the campaign directory, a run manifest bound twice, a digest
mismatch or a reused `run_id`. It is also refused when loaded repeats differ in any field that
must agree before pooling: measurement-domain digest, source kind, tool and version, profile,
placement, sample period, cycle and warm-up counts, load case, controller, plant, fault schedule,
tracking sampling, instrument floor and hardware artefact digests and tool versions. Captured
inputs and per-run receipts differ between repeats by design and are not compared.

A run that its own loader or `build_report` refuses stays in the report as a `refused` repeat
with the refusal text. A code point UTF-8 cannot encode, such as an unpaired surrogate in a
repeated member name or a path byte that is not UTF-8, is written as its backslash escape. A run whose report is invalid, for example after an event FIFO overflow,
is listed as `invalid` with its reasons. Neither contributes samples.

Pooled statistics use only `valid` repeats:

- each periodic latency distribution is the Type-7 distribution of the concatenated raw
  interval samples of those repeats; per-repeat percentiles are never averaged;
- pooled jitter concatenates the absolute adjacent-cycle changes found within each repeat.
  No pair spans two repeats. Expected pairs sum `analysed_cycles - 1` over the repeats, with the
  same `available`, `partial` and `unavailable` status rule as a single run;
- deadline observations and misses are summed and the pooled miss rate is their ratio;
- the pooled duration sums the repeats' durations. A campaign whose valid repeats together
  span more than the 64-bit tick range is refused;
- fault detection, time to safe state, tracking error and energy stay in the per-repeat
  entries and the run reports.

`spread` gives, for each periodic interval and for latency and jitter separately, the minimum,
maximum and range of the per-repeat median, p95, p99, p99.9 and maximum across valid repeats. A
statistic that any valid repeat could not compute, or one without a valid repeat, is null.

`plan` compares the campaign with `design_contracts.run_plan` of the bound measurement domain.
Every difference is listed in `nonconformities`: a declared repeat count other than the planned
count, a repeat without a declared reboot, a repeat that is not valid, or fewer analysed
post-warm-up cycles per repeat than planned. `status` is `complete` only when that list is
empty. The command exits 0 for a published complete campaign, 2 for a published incomplete
campaign and prints each nonconformity, and 1 when the campaign is refused or the report cannot
be written. A campaign report inherits the evidence status of its runs; complete RTL
simulation campaigns remain `simulation_only`, and no campaign report qualifies the instrument
or a board measurement.

| File | Content |
|---|---|
| `campaign_report.json` | Canonical JSON with every repeat, pooled statistics, spread, plan conformance and limits |
| `repeat_summary.csv` | One row per repeat, metric and interval; a refused repeat has one row without statistics |
| `pooled_summary.csv` | Pooled latency and jitter distributions with repeat count and pair accounting |
| `repeat_spread.csv` | Minimum, maximum and range of each per-repeat statistic |

## Linux native and RV64 builds

`make uio-transport run-uio` uses host GCC/G++ and writes to `build/` by default.
The separate [Linux AMP collector](AMP_LINUX.md) is built with `make run-amp-uio`.
These targets accept `LINUX_CC`, `LINUX_CXX`, `LINUX_CPPFLAGS`, `LINUX_LDFLAGS` and
`LINUX_BUILD_DIRECTORY`. The run target compiles its controller C object in that same
directory, so a target build can keep its objects separate from native simulation artifacts.
Strict compiler warnings remain enabled for either placement.

For an RV64 Linux toolchain and its genuine target sysroot:

```bash
make uio-transport run-uio \
  LINUX_CC=/path/to/toolchain/bin/riscv64-linux-gnu-gcc \
  LINUX_CXX=/path/to/toolchain/bin/riscv64-linux-gnu-g++ \
  LINUX_CPPFLAGS="--sysroot=/path/to/target-sysroot" \
  LINUX_LDFLAGS="-L/path/to/target-sysroot/usr/lib/riscv64-linux-gnu" \
  LINUX_BUILD_DIRECTORY=build/rv64-linux
```

Supply target OpenSSL headers and `libcrypto`, including the architecture-specific generated
OpenSSL headers, in the selected sysroot. SDK layouts may require extra target include paths
in `LINUX_CPPFLAGS`. A relocated compiler may also require its own host tool libraries in its
execution environment; these are separate from the target libraries passed to the linker.
Check the resulting ELF machine, ABI, loader and dynamic dependencies with the target
`readelf`. Cross compilation establishes a target build, not execution on the board or
compatibility with an unverified board image. The board's actual libc, loader and OpenSSL
versions must be checked before deployment.

## Native PAC1934 acquisition journal

Build with `make run-uio`. The native UIO command accepts
`--power-config /path/to/power.conf --power-journal /path/to/power-journal.csv`
together, plus required `--metadata /path/to/native_metadata.json` and an explicit `--cpu` for the controller. The worker CPU must be a different CPU
within the process's original allowed affinity. The worker sets and reads back `SCHED_OTHER`
and its single CPU before collecting. Simulation rejects these physical acquisition options.

The whitespace configuration contains:

```text
pac1934-iio-mchp-v1 iio:deviceN exact_kernel_release
period_ns maximum_read_ns worker_cpu sample_rate
VDD channel shunt_microohms label_prefix
VDD25 channel shunt_microohms label_prefix
VDDA25 channel shunt_microohms label_prefix
VDDA channel shunt_microohms label_prefix
```

Replace every symbolic field with the actual board configuration. No board, shunt, rail label,
or kernel defaults are inferred. Channels 1–4 form a permutation; sample rate is 8, 64, 256 or
1024 samples/s. Polling period is 50 ms–60 s and the positive maximum frame read span cannot
exceed that period. Labels, exact `in_shunt_resistor1`–`in_shunt_resistor4` values and kernel identity are
verified against actual read-only sysfs;
accumulators must already be enabled. The logger does not configure or reset the monitor.

The selected [Microchip driver source](https://raw.githubusercontent.com/linux4microchip/linux/linux-6.18-mchp/drivers/iio/adc/pac1934.c)
exports unsigned voltage/current raw words and accumulated energy already scaled by sample
rate. Its fractional scales use nine-decimal truncation. Raw × scale yields millivolts,
milliamperes and millijoules respectively; energy must not be divided by sample rate again.
Bipolar scale configurations are refused by this unsigned acquisition contract. The exact
kernel release and these attribute semantics must be checked against the installed BSP.

Each CSV row records snapshot, rail, channel, quantity, raw/scale attribute, host nanoseconds
before/after, fabric ticks before/after, observed worker policy, configured kernel release, rail label,
shunt, sample rate and exact attribute text. Frames
are collected before START, periodically while the controller runs, and after final drain.
A frame comprises separate reads and includes identity/configuration checks before and after.
Reset/decreasing or saturated energy, changed calibration, clock reversal, excessive read span,
missed polling schedule and output failures stop the run with partial files retained. Output
paths are exclusive. Worker shutdown joins before UIO/IIO resources are released; kernel I²C
read timeouts determine the actual shutdown bound.

The driver's 50 ms cache and sequential reads prevent an atomic four-rail timing claim. This
journal is not directly accepted as a qualified analyzer power file. Physical calibration,
read/cache timing, rail mapping and interval alignment require the board. The implemented
public refusal paths and builds can be checked here; actual successful acquisition remains
unverified because no board or monitor is available.

## Native artifact receipts

Both native run executables link OpenSSL 3 `libcrypto` (development headers are required to
build). Native metadata records `crypto_library` with SHA-256 algorithm, compile-time header
version number and `OpenSSL_version_num()` from the actually loaded library; these may differ
after a shared-library update. Native controller kernels remain dependency-free; the Linux/simulation run adapter
uses the EVP SHA-256 interface for capture provenance. OpenSSL 3 is dynamically linked under
[Apache-2.0](https://raw.githubusercontent.com/openssl/openssl/openssl-3.0/LICENSE.txt); its source
is not vendored into the controller kernels. The installed host reports OpenSSL
3.0.13; this records the local library version, not a target BSP qualification.

With `--metadata`, the native receipt contains SHA-256 and exact byte counts for configuration,
events and raw tracking, plus power configuration and the completed raw journal when acquisition
is enabled. Configuration bytes are checked before/after parsing and after execution. Hashes of
closed outputs are calculated after final drain, outside the controller service loop. Files must
be stable regular files; symlinks, nonregular paths and detected replacement/modification during
hashing are refused. Failures preserve partial capture files.

If configuration bytes change during execution, the completed event and raw tracking files
remain available, but the command fails before publishing native metadata or a success summary.
The retained files alone are not a verified capture. Real simulation tests synchronize on Linux
output-creation notifications, confirm their own child is stopped, modify the actual configuration,
and resume it. They cover overwrite, inode replacement, appended whitespace and symlink
substitution for both plants; they do not substitute a hash implementation or filesystem stream.
Separate initial-hash tests observe actual Linux read notifications, stop their own child and
verify its open configuration descriptor has read some but not all bytes. Append, truncation,
path replacement and unlink then exercise refusal before any capture outputs are created.
A Linux read-error case uses `/proc/self/mem` at offset zero: the kernel returns `EIO` for the
process's own unmapped address. The native command reports the read failure before creating
outputs. This is an actual kernel error test; no memory bytes are printed or used as capture data.

The simulation importer compares native event/raw receipts against actual bytes before constructing
a manifest; raw conversion interprets the verified bytes. The configuration receipt must match a
captured source artifact. Analyzer completion validation also checks the event receipt against the
manifest and decoded byte count. A matching receipt does not establish physical power timing or
board acceptance. Metadata without artifact receipts comes from an earlier development draft and
must be regenerated before import under this schema.

Native raw conversion validates all 13 ABI columns: cycle, six signed 32-bit Q8.24 values,
three boolean flags and three unsigned 64-bit timing/work counters. Fields must be nonempty
ASCII decimal integers within their bounds; leading zeros are accepted at any length, and a
magnitude longer than any bound is refused as outside its bounds before conversion. Observed
cycles must be unique and increasing;
gaps remain valid observations. Header, row completeness and native sample count are checked
before writing any converted tracking file. Hash agreement does not replace these semantic checks.

Malformed CSV is reported as a validation error. Conversion uses an isolated Decimal context
with enough precision for every signed 32-bit Q8.24 value; caller precision/trap settings cannot
round an observation. Exact converted values are checked against independent rational arithmetic.

The power journal uses the same exclusive stream owner as native event and tracking outputs.
Its constructor flushes the header before starting acquisition, and its controller-thread
lifecycle refuses another start after stop or close, finish before start, and another finish after close. Worker join
precedes stream destruction. Shared stream ownership is exercised with actual RTL capture and
real files; positive PAC1934 worker lifecycle verification still requires the physical device.

Both the configuration parser and public C++ run API validate cycles, period, coefficients,
reference/phase bounds, fault schedule and overload bounds, and the nanosecond duration limit.
`configure_run` performs this validation before its first device access, so an invalid public
structure cannot reset an earlier completed run or erase its retained register state. Actual
RTL API tests retain a completed capture and register/IRQ-generation snapshot, reject each
invalid configuration, verify the snapshot is unchanged, then complete another healthy run.

The public C++ scheduling API shares option validation with the CLI parser. Invalid CPU,
scheduler or priority sentinels and incomplete FIFO/power requests are refused before reading
or changing policy. Real child-process API tests start in Linux `SCHED_BATCH`, prove refusal
preserves scheduler, priority, nice value and affinity, and exercise inherited-policy retention
and explicit normal-policy pinning. These host policy observations do not qualify real-time latency.

The public metadata writer also validates configuration before creating its exclusive file.
Malformed cycle counts or fault enums are refused before output creation and fault-name lookup.
Actual completed-run API tests prove refusal leaves the metadata path available, then write the
original completion receipt with SHA-256 and byte counts of the retained configuration, events
and raw tracking. These receipts are checked against the native metadata schema.

Power acquisition shares semantic validation between its file parser and public C++ structures.
The PAC1934 constructor validates identity syntax, polling bounds, CPU, supported sample rates,
rail order, distinct channels, positive bounded shunts and journal-safe labels before inspecting
the kernel or selecting an IIO node. The journal validates the supplied structure before creating
its exclusive output. Actual constructor refusal tests submit malformed structures without
inventing sysfs devices; positive acquisition and worker lifecycle still require a physical board.
Public raw/scale reads require the supplied rail to match the constructor's verified mapping,
including channel, label and shunt. A different caller-supplied rail is refused before attribute
access or scale arithmetic; that physical-object boundary remains unexercised without the device.


## Neural carrier declarations

`loop_timing_witness.neural_run_manifest.load_neural_manifest(path)` reads the
closed `loop-timing-witness.neural-step-run.v1` carrier using the bundled schema.
It requires a regular manifest file of at most 65,536 bytes, rejects a final
symlink or FIFO, and decodes the bytes with the bounded run JSON rules (nesting
at most 64 deep, integers within the 64-bit ranges, no duplicate members and no
unpaired surrogate escape). It then rejects decimal counts, nonportable reference
paths, malformed run IDs and SHA-256 strings, and repeated source paths. The
complete source list must fit the manifest byte allocation, with at most 1 MiB
per source; trace and receipt references are limited to 65,536 bytes. The full
verifier requires exactly the source population selected by the reviewed policy.
The root and packaged `neural-step-run.schema.json` files have identical bytes.

The result contains declarations only. This reader does not open referenced
sources, check their digests, select a runtime, execute a model or establish
timing, numerical or source acceptance. Its return value must not substitute
for the complete source-bound run verifier. The retained private native
acquisition identity is refused by this public carrier reader.


## Source-bound neural analysis

The package exports `load_neural_run(path)` and
`build_neural_run_report(inputs)`. The existing
`loop-timing-witness-analyze MANIFEST --output-dir NEW_DIR` command dispatches
versioned neural input before legacy CONTROL/COMPUTE analysis. Dispatch reads
one strict regular JSON root within 16 MiB, nested at most 64 deep (checked
before decoding, so the choice never depends on the interpreter's recursion
allowance); integers stay as their text and unpaired surrogate escapes are
kept, because the chosen analysis applies its own bounds to the same bytes. A
root with a `schema_id` member is neural. Neural carriers additionally have the
65,536-byte limit above. Unknown or private neural identities and
unadmitted source contracts are refused with status 1 and no report output.
[ADR 0002](adr/0002-source-bound-neural-analysis.md) records why this verifier
belongs to the host analysis and what a consumer may contribute to it.

Public neural source admission requires an exact consumer-owned registry entry
binding schema identity, schema digest, cohort and source-contract digest.
The packaged registry admits the exact simulation source contract
`ec1236a69fc9e16a4eff1dfa7bdad8aa8b6088fc4ebceb8d8c43d33517199304`
for cohort `sc-neurocore-neural-step-1n1b16t.v1` and the bundled schema digest.
Its 57 source bodies include the complete 38-file source-owned checker closure.
The checker policy and runtime descriptor are pinned package assets. The
consumer installation descriptor names host files, so it is not packaged: the
operator selects the reviewed file with `LOOP_TIMING_WITNESS_CHECKER_INSTALLATION`
and the package pins its digest. A changed, missing, oversized or nonregular
asset or descriptor is refused, and so is an unset or relative selection. A structurally valid carrier, a copied policy or a private acquisition
cannot add a registry entry.

The admitted installation is a finite Linux x86-64 simulation baseline with
kernel `7.0.0-34-generic`, 354 selected runtime files and three exact consumer
worker sources. It selects the interpreter, tracer and import roots from
consumer-owned settings. Acquired paths and historical argv never select a
trusted executable. Unsupported installations and changed worker or runtime
bytes are refused. Installing the package alone does not qualify another host,
a physical device, a complete operating system or a different neuron model.

A second registry entry admits the successor source contract
`5ff959e55f59ca3b1d1993bbc2ed9028c49e08feb6ff15a0fd5af156959d5488`. Its
source bodies, compiled artifacts and checker closure equal the first entry;
its checker policy and historical runtime descriptor name the 359-file
runtime the acquisitions recorded. This entry runs the checker in the source
owner's immutable executor image instead of a host installation. The operator
selects the extracted image directory with `LOOP_TIMING_WITNESS_CHECKER_IMAGE`;
without an absolute directory the entry is refused. The executor binding names
host launcher files, so the operator also selects it, with
`LOOP_TIMING_WITNESS_CHECKER_IMAGE_BINDING`, and the package pins its digest. It
holds the launcher command, the closed environment, the 45-second group
deadline, the host boundary (kernel, account, seven launcher and loader files,
five required absent paths) and the complete image inventory of files, modes,
directories and links. Every operation verifies the host boundary and the whole
image before and after it runs, and substitutes only the image root, the owned
working directory and the fixed operation as whole arguments. The image is a
read-only root, so the worker's loaded-file observation, checked against the
image inventory and the admitted source digests, replaces the host opened-file
trace. The historical runtime descriptor is compared with the acquired copy and
never executed. The first entry and all its refusals are unchanged.

The first entry's runtime binds the package initialiser that was reviewed
before the public campaign API was added. Because the worker bindings are
read from the installed package, the current package refuses that entry with
"Selected checker worker or installation differs from its reviewed runtime";
the entry is never repinned. `load_neural_run` and the command use the packaged
registry. A consumer that reviews its own entries can pass them as the
keyword-only `registry` argument of `load_neural_run`; the Rust crate takes
the same entries through `load_neural_run_with_registry`. Acquisition data
never selects a registry or an entry.

For an admitted acquisition, the loader binds complete original sources,
compiled artifacts, traces, counter receipts and reset observations. It
recomputes separate source-binding, capture, numerical, completion and clock
findings. The source-owned checker generates the original seeded fixture and
compares the complete producer projection in actual child processes. Original
checker receipts are checked independently; a recorded passing status does
not replace execution. Consumer-selected interpreter and tracer files, fixed
arguments, closed environment, complete opened-file observations, resource
limits and a Linux x86-64 network syscall filter define the selected worker
profile. Existing Python bytecode caches are bypassed through a private empty
cache prefix, and worker bytecode writes are disabled. The three worker
bindings are frozen when the consumer installation is constructed and rechecked
with the runtime files before and after every source-checker operation.
Worker and runtime roles must have distinct logical names and physical
installation paths.

The report identity is
`loop-timing-witness.neural-step-analysis-report.v1`; its whole verdict is the
conjunction of the five findings groups. Known failed predicates produce
status 2 and retain their separate findings. Passing full verification returns
status 0. Complete reports are bounded to 8 MiB and published atomically into
a new directory without replacing an existing path. Simulator edges remain
simulated timing; neither integrity hashes nor a passing numerical comparison
establish physical calibration or model-family acceptance.


## Native control-run loading

The [standalone Rust crate](../analysis/rust/README.md) also loads CONTROL and
COMPUTE runs. `load_control_run` reads a run manifest; `load_control_run_bytes`
takes manifest bytes already read for its path, as the command dispatcher does.
Both validate the run schema, the UTC timestamp, the hash-bound measurement
domain with its schema, cross-field rules and 16-byte wire layout, the run's
agreement with the domain, every source and hardware artefact, the optional
receipts and the declared files, in the declaration's own member order.
`decode_control_events` decodes the run's event records for its profile and
cycle count. Each step refuses with the same text as the Python `load_run` and
`decode_events`, including the failing schema locations, the cross-field
findings with Python's number text, and `[Errno <n>] <message>: <path>` for an
operating-system failure. `control_events_summary` builds the report's
`events` block and the per-cycle interval rows, as the Python `events_block`
does: the fault-schedule agreement, Type-7 interval distributions with Python's
floating-point operations, deadline, fault-detection and safe-state counts with
the weakly-hard miss metrics, and adjacent-cycle jitter. Counts derived from an integral-float cycle declaration
stay floats, as in Python. `control_run_report` builds the complete report as
the Python `build_report` does: the CSV series are read with CPython's `csv`
reader rules and errors, decimal values are kept exact and each result is
rounded half to even at 28 digits, floats are converted with correct rounding
and summed with Neumaier's compensation as Python 3.12 and later sum them, and
the native completion counters and host load receipt are checked against the
run with Python's equality between integers, floats and booleans. A run that
binds an AMP capture gets its logger completion as Python's
`attach_amp_completion` attaches it: the capture is admitted with every
artifact it binds, the run's declaration is held to the capture, the run
configuration and the observed tracking, and the logger's counters to the full
event history, with Python's refusal texts and read errors in Python's order.

The native `loop-timing-witness-analyze-native` command analyses CONTROL and
COMPUTE runs end to end. It publishes the same report directory as the Python
command, byte for byte: `report.json` as `json.dumps(..., indent=2,
sort_keys=True, ensure_ascii=False)` writes it, the interval, jitter,
adjacent-cycle and per-cycle CSV tables, and the SVG plots of the available
metrics with Python's `.3f` and `.6g` number text. The output parent is resolved
as Python's non-strict `Path.resolve`, symbolic links and loops included; an
existing destination, a dangling link included, and a missing parent are
refused with Python's texts. Linux `renameat2(RENAME_NOREPLACE)` is first
exercised in a private probe directory, then every file is staged in a new
private directory and renamed into place without replacing anything; a failed
step removes what it staged and is refused with Python's `OSError` text. The
printed lines and exit statuses equal the Python command's.

The native `loop-timing-witness-campaign-native` command analyses a repeat
campaign end to end, as the Python `loop-timing-witness-campaign` command does,
and publishes the same report directory byte for byte: `campaign_report.json`
and the per-repeat, pooled and spread CSV tables. It loads the campaign in
Python's order and refuses it with Python's texts; a run its loader refuses
stays a refused repeat, while a bound file that cannot be read refuses the
whole campaign, as Python's `OSError` does. The configuration every loaded
repeat must share is compared with Python's equality, exact between integers
and floats of either sign. Counts, minima, maxima and the fewest analysed
cycles keep Python's integer or float type. A repeat that binds an AMP capture
is analysed as a single AMP run is: a refused capture refuses the repeat, and a
captured artifact that cannot be read while its report is built refuses the
whole campaign with Python's `OSError` text.

Every run-bound JSON document is decoded with three limits that both analyses
share: arrays and objects nest at most 64 deep, checked before decoding;
integers fit the signed or unsigned 64-bit range (`integer outside the 64-bit
range: <token>`); and an unpaired surrogate escape is refused once the whole
document has decoded (`JSON text holds an unpaired surrogate escape`). When a
document has several defects, both analyses report the same first one. A
repeated member name is compared exactly, unpaired surrogates included, and is
named as standard error prints it, with `\udXXX` for an unpaired surrogate.

## Native neural analysis API

The [standalone Rust crate](../analysis/rust/README.md) exports
`load_neural_run`, `build_neural_run_report`, `load_neural_manifest` and
`write_neural_report`. Its `loop-timing-witness-analyze-native` command accepts
the same manifest and new output directory as the Python command, and
`public_command::run` runs that command against a caller's own registry with
the same statuses and messages as the Python `dispatch_analysis`. Both
declaration readers refuse a neural manifest with the same text, for the same
first defect: they decode it with the bounded run JSON rules, then check the
closed schema with exact integers, the path and length of each source
reference, repeated source paths, and then the path and length of the root and
channel references. The schema's patterns end with the text, so a run
identifier, source pin or digest with a line feed behind it breaks the schema.
Both full verifiers bind the complete original acquisition and run fresh fixed
source checker operations. Neither declaration reader substitutes for full
admission.

Both file APIs can bind a consumer-owned complete body as well as its file
reference: Python `read_neural_run_file` accepts `expected_bytes` and a
`mismatch_message`; Rust exposes `files::read_expected`. The descriptor reader
compares those bytes before hashing. Source-policy, checker-policy and runtime
bindings use this independent check with their existing refusal messages.
Matching expected bytes still requires the declared length and SHA-256 to match;
path, file-kind and allocation checks also apply.

The Python source-policy view checks the native wire structures: string tool
versions, nonempty source and compiled-population maps, closed pin/reference
objects and unsigned 64-bit byte counts. Shape validation does not register a
new source identity or establish runtime availability.

Integer wire fields interpret the complete JSON integer token `-0` as zero.
Decimal and exponent forms remain outside the exact integer contract. Decoding
retains original carrier bytes for provenance and preserves string contents and
duplicate-field refusals.

Original neural text traces require ASCII signed 64-bit decimal fields,
single spaces between fields and LF after each row. The readers preserve
the original bytes and reject CRLF, other control separators, blank rows and
out-of-range integers. Malformed traces produce authored diagnostics in both
implementations. An empty service trace remains valid input to population analysis.

Contradictory historical checker, completion, channel, clock and reset fields
produce separate findings naming each field in the same order in both readers.
Completion findings compare root declarations first, actual counts second and
tail quiescence last. Reset findings compare abandoned trace fields before
receipt predicates. Recorded checker metadata remains separate from fresh
source execution; consistent metadata cannot replace either checker operation.

Both report snapshots own their completed verification result. Caller
mutation of a returned JSON report cannot alter the snapshot. Python snapshots
are created by the complete loader; direct construction and
`dataclasses.replace` refuse caller-supplied report bytes. An unchanged shallow
copy retains the verified result. Rust keeps snapshot fields private. These
API boundaries do not authenticate hostile code running in the consumer process.
New report
publication uses Linux atomic no-replacement rename; an existing path is
preserved. The selected source/runtime profile and all simulation limits above
apply equally to both implementations.
