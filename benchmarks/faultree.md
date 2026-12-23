# slacheck and faultree on the same graphs

Regenerate with `make bench-faultree`.

slacheck 0.4.0, faultree 0.4.0, Python 3.12.16, AMD Ryzen 5 5600H with Radeon Graphics.

Both tools compute an exact answer from a decision diagram. faultree reads any fault
tree; the graph is translated for it by `fault_tree()` in
[the script](../scripts/bench_faultree.py). The last tool multiplies the availability
of every service, as in a spreadsheet.

A value counts when it is within 1e-09 percentage points of the reference:
every state enumerated for the small graphs, a closed form in exact fractions for the
others. The SLO values of all graphs are drawn at random.
The Alibaba graphs need `make bench-data` (385 MB) and are not in this run.

| Graphs | Tool | Answers | Availability right | Verdict right | Thresholds right | Median time | With thresholds |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Generated, 6 to 12 services | slacheck | 72/72 | 72/72 | 72/72 | 712/712 | 0.15 ms | 0.15 ms |
| Generated, 6 to 12 services | faultree | 72/72 | 72/72 | 72/72 | 712/712 | 1.39 ms | 3.55 ms |
| Generated, 6 to 12 services | Product of all services | 72/72 | 36/72 | 56/72 | not computed | 0.00285 ms | not computed |
| Public applications | slacheck | 81/81 | 81/81 | 81/81 | 1386/1386 | 0.167 ms | 0.167 ms |
| Public applications | faultree | 81/81 | 81/81 | 81/81 | 1386/1386 | 2.72 ms | 6.38 ms |
| Public applications | Product of all services | 81/81 | 81/81 | 81/81 | not computed | 0.00336 ms | not computed |
| Generated, 50 services | slacheck | 6/6 | 6/6 | 6/6 | 300/300 | 0.618 ms | 0.618 ms |
| Generated, 50 services | faultree | 6/6 | 6/6 | 6/6 | 300/300 | 10.3 ms | 35.3 ms |
| Generated, 50 services | Product of all services | 6/6 | 3/6 | 4/6 | not computed | 0.0131 ms | not computed |
| Generated, 100 services | slacheck | 6/6 | 6/6 | 6/6 | 600/600 | 1.88 ms | 1.88 ms |
| Generated, 100 services | faultree | 6/6 | 6/6 | 6/6 | 600/600 | 29.9 ms | 259 ms |
| Generated, 100 services | Product of all services | 6/6 | 3/6 | 4/6 | not computed | 0.0238 ms | not computed |
| Generated, 200 services | slacheck | 6/6 | 6/6 | 6/6 | 1200/1200 | 5.04 ms | 5.04 ms |
| Generated, 200 services | faultree | 6/6 | 6/6 | 6/6 | 1200/1200 | 72 ms | 905 ms |
| Generated, 200 services | Product of all services | 6/6 | 3/6 | 4/6 | not computed | 0.0262 ms | not computed |

Time is the median over the graphs of the median of 5 calls in Python, file
reading excluded. A call that takes more than 60 s counts as no answer.
slacheck always computes the thresholds. For faultree, the first time is its fastest
documented path, `compile_tree(include_expressions=False)` then
`quantify_compiled`, which gives the probability alone; the second is `analyze`,
which also gives what the thresholds need.
