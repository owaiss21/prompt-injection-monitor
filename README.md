# openai-injection-stack

Measuring how often a self-hosted meeting agent can be hijacked by instructions spoken inside a meeting (indirect prompt injection through the transcript), and how much a layered monitor reduces it.

The monitor design follows the shape of OpenAI's published misalignment-monitoring stack. Only the first two layers are built here:

- **L0**: cheap, high-recall checks that run on everything (tool-call rules and a transcript classifier).
- **L1**: a separate local LLM reviewer that runs only on L0 flags.

Everything runs locally. Tools are mocks that only log the call.

Status: work in progress. Results and reproduction steps will be added as each phase lands.
