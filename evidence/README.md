# Evidence files

These are redacted reproductions of live local validation runs on 2026-12-20.
Internal hostnames, endpoints and raw historical receipts remain private.

| File | What it shows |
|---|---|
| `live_local_task_20261219.json` | Real `ops_cli run-once` against local Ollama `qwen2.5-coder:7b`: task `done`, 0.64 s, 6 tokens, zero cloud calls |
| `live_incident_local_20261219.json` | Live telemetry + local Ollama correlation (3.19 s, 144 tokens) + human approval receipt; no fault injected/remediated |
| `live_chat_local_20261219.json` | `/chat` local message (0.31 s, 4 tokens, provider spend $0, avoided estimate $0.00296) + Nexus explicit mode blocked before cloud call; queue done 1 / failed 1 |
| `live_amd_task_20261220.json` | Real `ops_cli run-once` against AMD vLLM Qwen3-Coder-30B: 0.12 s, 5 tokens, `FLASHOPS_AMD_OK`, task `done`, zero cloud calls |
| `live_amd_chat_20261220.json` | `/chat` on AMD vLLM Qwen3-Coder-30B: local 0.66 s / 6 tokens, provider spend $0, avoided estimate $0.00296; Nexus explicit blocked; queue done 1 / failed 1 |
| `live_amd_incident_20261220.json` | AMD live telemetry + local Qwen3 correlation (3.27 s, 177 tokens, 54.2 tok/s, confidence 0.65) + approval receipt `382b40f5c5fd0b93`; no fault injected/remediated |
| `live_public_v06_20261220.json` | Public Ralfi IA v0.6: local Qwen 44 tokens / 749 ms / 0 cloud, Whisper small local input, Piper local output, OAuth session rotation and authorized-memory read E2E; pending human microphone and failover limits recorded explicitly |
| `live_public_v07_20261220.json` | Ralfi IA v0.7: 3D fixed-top workspace, internal conversation scroll, local model selector, text/PDF/DOCX extraction, Qwen 7B file answer `ZAFIRO-42`, Auto 30B history answer 7 tokens / 197 ms / 0 cloud; 97 offline tests |

The local avoided estimate is configurable and is **not** a bill. Raw
historical AMD receipts and their SHA-256 references are documented in
`docs/MEASURED_EVIDENCE.md`.
