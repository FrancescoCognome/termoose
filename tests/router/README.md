# Router baseline tests

`test_router_baseline.py` imports the frozen 22 November router from
`archive/recovered-2026-11-22/router-last-tested.py.gz` and exercises pure
functions with synthetic inputs.

The suite is deliberately offline:
- it does not start the HTTP server;
- it does not launch llama.cpp or any model;
- it does not contact Groq or Goose;
- it does not read API keys or personal Termux files;
- it does not mutate the archived source or any device runtime.

The 26 November live-source capture normalized to the exact frozen source
SHA256 after removing three duplicate insertions and reversing the audit's
credential-prefix redaction. These tests therefore cover the functional
baseline, not a live runtime execution.

Known security and lifecycle gaps are recorded in
`docs/ROUTER_AUDIT_2026-11-26.md`. This baseline suite must not be interpreted
as a security certification or as approval to deploy the archived router.
