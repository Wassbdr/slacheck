"""Check service-level commitments against a dependency graph.

docs/architecture.md describes the exact check; docs/paper_mapping.md maps the
research study to the code. The ``envelope`` subpackage holds the study's methods
and MUST NOT import anything from ``datadog``.
"""

__version__ = "0.4.0"
