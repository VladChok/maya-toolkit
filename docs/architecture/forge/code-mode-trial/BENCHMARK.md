# Codex test client on the registered P04 transport

Two fresh licensed Maya 2026.3 GUI instances and two fresh Codex homes executed programs of 20 and 50 dependent steps. A used the direct read extension on the existing P04 HTTP service. B submitted one granular MCP call per step. C submitted one P02 program. B and C used the installed Codex app-server, version `0.167.0-alpha.4.1`, through stdio and its generated `mcpServer/tool/call` protocol. The client initialized one ephemeral thread, discovered the tools, and sent 72 MCP calls per GUI run; total app-server requests including setup were 75. No model turn was started. The configured model provider was an unavailable loopback endpoint. [OpenAI Docs, Codex app-server](https://developers.openai.com/codex/app-server/)

The two GUI runs used identical geometry bytes, SHA-256 `52235ac9f6101b6c4797c51e186d5129e6cca3df0e24f74d3cde916bf622777c`. The fixture contains 8 mesh paths, 1,732 points and 1,563 faces. Every mode performed exactly one native geometry read per case. The P04 journal and original main-thread callback show six reads per run. A and C exposed one result per case. B exposed 20 or 50. The independent verifier compared the point tables and UV assignments to the full oracle and checked each final numeric aggregate. All modes retained the 225 unmapped-face finding. The counts/sums of selected polygons were 6/1,551 and 4/1,230 respectively.

| Steps | Mode | Actual output text tokens | Reconstructed visible transcript tokens | Warm latency in ms, two observations |
|---:|---|---:|---:|---:|
| 20 | A, direct P04 read | 34,910 | 35,685 | 561–600 |
| 20 | B, standard MCP | 625,460 | 627,329 | 756–849 |
| 20 | C, Code Mode | 215–219 | 1,824–1,828 | 1,138–1,318 |
| 50 | A, direct P04 read | 34,910 | 36,735 | 669–695 |
| 50 | B, standard MCP | 1,596,990 | 1,601,433 | 562–581 |
| 50 | C, Code Mode | 219 | 3,808 | 1,478–1,559 |

Token counts use tiktoken 0.12.0/o200k_base on the complete returned text. The visible-transcript reconstruction includes the declared task, plan, per-mode tool schemas, calls and results. Tool calls made explicitly through app-server return their actual result to the client. They do not populate a model turn or report available context, truncation inside a real model turn, billed tokens or hidden model state. Those quantities are unmeasured. The direct benchmark includes saving its captured geometry. C reduced bytes and tokens on this fixture and took longer than A or B in both runs. Granular B reads geometry once and reuses the snapshot. None of the three modes deliberately multiplies native reads.

The first Codex attempt found no available MCP tools. With startup status and explicit private-project trust the next run exposed Windows error 1816 under the eight-process Job limit. The successful Codex runs used the same owned kill-on-close Job with a fourteen-process ceiling and 8 GiB. Other GUI runs retained eight processes. All successful GUI runs exited normally. The earlier failed attempts are recorded separately. No credentials or Codex profile database are distributed. Each grant was revoked and the temporary input file removed. [Measurements and GUI receipts](evidence)

One additional run at `22358296ce74c51c003eede6099238211d3e1327` checked the durable enrollment implementation, using the same input SHA. At 20 steps A/B/C returned 34,910 / 625,460 / 218 tokens in 713 / 828 / 1,211 ms. At 50 steps they returned 34,910 / 1,596,990 / 222 tokens in 730 / 442 / 1,612 ms. The reconstructed visible transcript for C was 1,827 and 3,811 tokens. The same six native reads, independent numeric and UV oracles, normal exit, and zero model calls passed. [Enrolled-client measurements](evidence/p039-enrolled-benchmark.json)

The final legacy-compatible source `ed21b9e5cc455c8fee1fc7f527c998efebd7743b` repeated all six cells with actual Codex and the registered Maya service. At 50 steps A/B/C returned 34,910 / 1,596,990 / 219 output tokens in 726 / 779 / 1,489 ms. At 20 steps they returned 34,910 / 625,460 / 221 tokens in 525 / 845 / 1,053 ms. All quality checks passed. [Final-source measurement](evidence/p039-compat-benchmark.json)
