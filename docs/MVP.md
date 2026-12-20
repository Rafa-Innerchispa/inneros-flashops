# MVP notes

## Demo narrative (90 s)

1. A bounded fault creates real host pressure (or use a live snapshot).
2. Local Qwen correlates the signals into one strict-JSON hypothesis with
   measured latency, output tokens and tok/s.
3. Optional Nexus Auto runs the same prompt for comparison; if the key/owner
   gate is absent it reports the reason and does not call the cloud.
4. A human approves the exact snapshot; the server writes an approval receipt.
5. Remediation stops only the bounded fault and re-reads the host to compute
   `verified`.

## Ops / chat narrative

1. Open `/chat`; the side panel shows the local model (AMD vLLM Qwen3-Coder-30B
   by default, or configured Ollama/vLLM), queue counters, Nexus gate and
   savings counters.
2. Send a task in **Local primero**; it is enqueued, leased, executed locally,
   validated and closed as `done`. Local provider spend is $0; the avoided
   estimate is clearly configurable, not a bill.
3. Switch to **Nexus explícito** or **Auto**; if the owner gate/key/budget is
   missing, the task fails closed with zero cloud calls.
4. Expired leases can be requeued with `flashops-ops recover`.

## Deliverables in this repository

- Runnable stdlib-only code, offline tests and reproducible lifecycle demo.
- Incident console `/`, Chat Ops `/chat`, queue/budget dashboard `/ops`.
- Measured evidence with redactions and hashes.
- Architecture, timeline/provenance, economics, rubric map, demo script,
  submission text, limitations and security notes.

## Out of scope for the prototype

- Production on-call paging or internet-facing deployment.
- Customer data, DNS, payments or production changes.
- Multi-node exactly-once execution, SSO, cryptographic receipt signing.
