# slacheck

A service cannot promise more uptime than the services it needs can deliver. `slacheck` checks that before you commit to a figure.

You give it the services, how often each one is up, and who calls whom. It tells you whether your availability objective (an SLO such as "99.94% of requests succeed") can be met. If not, it says which service to improve and by how much. It is made for teams that run several services and have to sign an SLO or an SLA.

![slacheck rejects a 99.94% target on a seven-service shop, names the fix, and passes after it is applied](showcase/demo.gif)

## Try it

Python 3.10 or later. No account, key or server.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install git+https://github.com/Wassbdr/slacheck
curl -O https://raw.githubusercontent.com/Wassbdr/slacheck/master/examples/shop.yaml
slacheck check shop.yaml --slo 99.94
```

The shop can only reach 99.915%, so the command says `Infeasible`, prints the repair `payment: 99.95% -> 99.975% (+0.025 points)` and exits with status 1.

## Use it on your services

Write one entry per service, with its own measured availability, and one line per call:

```yaml
# topology.yaml
entrypoint: web
components:
  - { name: web,  slo: { availability_pct: 99.99 } }
  - { name: api,  slo: { availability_pct: 99.95 }, quorum: 2 }   # needs 2 of its 3 databases
  - { name: db-1, slo: { availability_pct: 99.5 } }
  - { name: db-2, slo: { availability_pct: 99.5 } }
  - { name: db-3, slo: { availability_pct: 99.5 } }
edges:
  - { source: web, target: api }                                   # required
  - { source: api, target: db-1, edge_type: disjunctive }          # alternatives: one is enough,
  - { source: api, target: db-2, edge_type: disjunctive }          # unless the caller sets a quorum
  - { source: api, target: db-3, edge_type: disjunctive }
```

```text
$ slacheck check topology.yaml --slo 99.95 --cut-sets 2
Model: independent service states, no margins.
Target: 99.95%
Achievable: 99.9325%
Minimum availability, other services unchanged:
  web: not repairable alone
  api: 99.9675%
  db-1: not repairable alone
  db-2: not repairable alone
  db-3: not repairable alone
Infeasible
Single-service repairs, by smallest increase:
  1. api: 99.95% -> 99.9675% (+0.0175 points)
Outages that take the entrypoint down, with the chance of all at once:
  api: 0.05%
  web: 0.01%
  db-1 + db-2: 0.0025%
  db-1 + db-3: 0.0025%
  db-2 + db-3: 0.0025%
```

If you have traces, `slacheck import-trace` writes the graph from OTLP, Jaeger or Tempo files and leaves the availabilities for you to fill in. The [tutorial](docs/tutorial.md) says what to measure and goes through the whole path.

| Need | Command |
| --- | --- |
| Check a target; status 0 yes, 1 no, 2 bad input | `slacheck check topology.yaml --slo 99.95` |
| [Cheapest set of improvements](docs/repair.md) when one service is not enough | `--joint-repair` |
| Which outages stop the entrypoint | `--cut-sets 2` |
| [Services that fail together](docs/correlated.md), in one zone for example | `common_causes` in the file |
| Report for a program or for GitHub code scanning | `--format json`, `--format sarif` |
| [Alert files for Sloth, Pyrra or OpenSLO](docs/interop.md) | `slacheck export topology.yaml --format sloth --output slo/` |

In CI, the [GitHub Action](action.yml) fails the pull request that breaks the promise:

```yaml
permissions:
  contents: read
  security-events: write   # to upload the SARIF report
steps:
  - uses: actions/checkout@v4
  - uses: Wassbdr/slacheck@master   # no release is tagged yet: pin a commit
    with:
      topology: topology.yaml
```

From Python:

```python
from slacheck.availability import check_availability
from slacheck.check_input import load_check_input

topology, _ = load_check_input("examples/shop.yaml")
check = check_availability(topology, 99.94)
print(check.achievable_pct, check.thresholds_pct["payment"])
```

## When to use something else

| Your situation | Use |
| --- | --- |
| Every call is required, nothing has a fallback | A spreadsheet: multiply the availabilities, each service once. It gives the same verdict. |
| A safety study that starts from a fault tree: exclusive-or gates, uncertain probabilities | [faultree](https://github.com/jmateusms/faultree) or [SCRAM](https://github.com/rakhimov/scram) |
| Measuring an SLO and raising alerts | [Sloth](https://github.com/slok/sloth), [Pyrra](https://github.com/pyrra-dev/pyrra) or your monitoring vendor. slacheck runs before them and writes their files. |

faultree is the closest tool: it also computes the exact probability from a decision diagram, and it has a graphical interface. You write the fault tree yourself and finish the calculation. slacheck starts from the call graph and gives the verdict, the figure each service must reach and the repair.

Both tools gave the exact answer in all 171 cases of [the comparison](benchmarks/faultree.md). Precision is therefore no reason to choose one over the other. On 100 services slacheck took 1.88 ms for the verdict and every threshold; faultree took 29.9 ms for the probability alone and 259 ms with what the thresholds need (medians, same machine).

## How it works

![The shop example, the four steps of a check, and the numbers it prints](showcase/how-it-works.png)

The sentence "the entrypoint answers" becomes a binary decision diagram, a compact form of every up/down combination, with one variable per service. A database reached through two paths is therefore counted once. In that diagram the result is a straight line in the availability of any one service, so the minimum it must reach is solved directly instead of searched. [Architecture](docs/architecture.md) has the details, and [this video](showcase/videos/explainer.mp4) shows them on the shop.

## Results

An infeasible case is an objective the dependencies cannot meet. The 72 synthetic graphs have diamonds and fallback groups, and the reference answer tries every up/down combination ([results](benchmarks/results.md), `make bench`). The 19 public graphs are the call graphs of Online Boutique, DeathStarBench, Sock Shop, Train Ticket and the Alibaba traces. They come without availability figures, so each service draws one of three cloud tiers at random, with fixed seeds, and every call counts as required ([results](benchmarks/extended.md), `make bench-extended`).

| Method | 72 synthetic graphs: found | False alarms | Exact thresholds | 19 public graphs: found | False alarms |
| --- | ---: | ---: | ---: | ---: | ---: |
| **slacheck** | **34/34** | **0** | **712/712** | **108/108** | **0** |
| Error budget by hand | 34/34 | 4 | not computed | 108/108 | 0 |
| slacheck v2, the earlier method of the study | 29/34 | 8 | 0/712 | 108/108 | 16 |

On the public graphs the hand worksheet finds the same cases, because every call is required there. What slacheck adds is the exact figure each service must reach (3,420 of 3,420 match the closed form) and a cheaper [joint repair](docs/repair.md): the worksheet repair costs 1.32 times as much on the public applications and 1.13 times as much on the Alibaba graphs (medians). On 3 of the 34 synthetic cases the search for the cheapest repair stops at its limit; it then prints the best repair found and how far from the minimum it can be, at most 4.4%.

A check of 200 services takes 141 ms, Python start and file reading included (median of seven runs on an Intel Xeon, slowest 282 ms).

## Limits

- Services fail independently, unless you group them under `common_causes`. A common cause takes all its members down at once; partial correlation is not modelled.
- slacheck does not measure anything. The verdict is as good as the availabilities you give.
- A trace shows that a call happened, not that a fallback exists. Imported calls are all marked required: review them.
- Call cycles are refused. So are graphs whose diagram passes 100,000 nodes, with a message that says to split them.

## Reproduce

```sh
git clone https://github.com/Wassbdr/slacheck && cd slacheck
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev,docs]'
make check docs                  # ruff, mypy, pytest, mkdocs --strict
make bench                       # benchmarks/results.md
make bench-faultree              # benchmarks/faultree.md
make bench-data bench-extended   # benchmarks/extended.md (downloads 385 MB of Alibaba traces)
```

`slacheck eval --both` and the [study mapping](docs/paper_mapping.md) redo the tables of the research study behind the tool. Its faults are built into synthetic data, so its counts are not production detection rates.

## Who made it

Wassim Badraoui wrote slacheck during an internship at Devoteam (Devoteam Research), as the sole developer, and is a co-author of the research that goes with it. The tool is used internally at Devoteam. The work was presented in the ISSRE 2026 industry session; it is not a published paper.

MIT, see [LICENSE](LICENSE). The call graphs under `benchmarks/public/` come from Apache-2.0 repositories, at the commits listed in [`scripts/public_topologies.py`](scripts/public_topologies.py). Changes are in the [changelog](CHANGELOG.md).
