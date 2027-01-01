# Changelog

Versions follow [Semantic Versioning](https://semver.org/).

## 0.4.0

- Add `quorum` to a component: how many of its alternative callees must answer,
  for example two database replicas out of three. The default stays one.
- Add `slacheck check --cut-sets N`: the smallest sets of outages, up to three at
  once, that take the entrypoint down, with their probability.
- Report a broken YAML file, a missing Datadog key and similar mistakes in one
  line with exit code 2, instead of a Python traceback.
- Group the commands in `slacheck --help` and list the everyday ones first.
- Add `make bench-faultree`: slacheck and the faultree tool on the same graphs.
- Stop scoring Sloth, Pyrra and OpenSLO in the benchmarks: they do not compute
  this answer. They stay as export formats, checked with the real programs.
- Remove `slacheck catalog`, which only printed a file name, and
  `slacheck.envelope.dispatch`, which nothing used.

## 0.3.0

- Model shared zones and other common causes with `common_causes` in the
  topology. The result stays exact, and the report shows the verdict the
  independent model would have given.
- Add `slacheck check --joint-repair` and `slacheck.repair.joint_repair`:
  the cheapest set of service changes that makes a target feasible. When the
  search stops at its limit, the repair is reported as the best found with a
  lower bound and the gap, not as minimum cost.
- Round percentages in text and SARIF output to four decimals: required values
  round up, achievable values round down. `--precision N` prints more. JSON
  keeps full precision.
- Add `slacheck export --format sloth|pyrra|openslo` to write one objective per
  service from a feasible topology.
- Add a pull request workflow that uploads SARIF for the examples to GitHub
  code scanning. The action gains `category`, `level` and `python-version` inputs, a
  `feasible` output and Marketplace branding.
- Add `slacheck check --sarif-level error|warning|note`.
- Add `make bench-extended`: public call graphs from Online Boutique,
  DeathStarBench, Train Ticket, Sock Shop and the Alibaba traces, a joint repair
  benchmark against a hand worksheet, and a common-cause case.
- Add `make dist`, a build and upload rehearsal that does not publish.
- Add `slacheck --version`.

## 0.2.0

- Make exact availability the default for `slacheck check`, with shared
  dependencies, conditional service thresholds, and ranked single-service repairs.
- Accept OpenSLO v1 request availability targets with a declared topology.
- Import a dependency graph from OTLP JSON, Jaeger JSON, or Tempo service graph metrics.
- Add JSON and SARIF check reports and a composite GitHub Action.
- Add `make bench` with an exhaustive oracle and pinned reference tool releases.
- Use `--method v2` for paper safety margins, latency, cost, and reconfiguration
  checks. The exact checker assumes independent states for distinct services.
  `--independent` is a deprecated alias for `--method exact`, and
  `--paper-version v1|v2` remains an alias for the paper methods.

## 0.1.0

- Paper v1 and v2 analyses, a declared-topology CLI, offline fixture evaluation,
  and a Datadog integration.
