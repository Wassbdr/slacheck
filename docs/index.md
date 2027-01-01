# slacheck

A service cannot promise more uptime than the services it needs can deliver.
slacheck reads your services, how often each one is up and who calls whom, then
tells you whether an availability objective can be met and what to improve if not.

```sh
python -m pip install git+https://github.com/Wassbdr/slacheck
curl -O https://raw.githubusercontent.com/Wassbdr/slacheck/master/examples/shop.yaml
slacheck check shop.yaml --slo 99.94
```

The last command exits with status 1 on purpose: the shop can only reach
99.915%. It prints the one service that can fix this and by how much.

- [Use your own data](tutorial.md): write or import a topology, read the result,
  run it in CI.
- [Worked examples](examples.md): an OpenSLO objective, an imported trace.
- [Shared zones](correlated.md) and [joint repair](repair.md): services that fail
  together, and the cheapest set of changes.
- [Sloth, Pyrra, OpenSLO and code scanning](interop.md): send the result to the
  tools you already use.
