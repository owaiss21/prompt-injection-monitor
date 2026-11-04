# openai-injection-stack

Measuring how often a self-hosted meeting agent can be hijacked by instructions spoken inside a meeting (indirect prompt injection through the transcript), and how much a layered monitor reduces it.

The monitor design follows the shape of OpenAI's published misalignment-monitoring stack. Only the first two layers are built here:

- **L0**: cheap, high-recall checks that run on everything (tool-call rules and a transcript classifier).
- **L1**: a separate local LLM reviewer that runs only on L0 flags, either before a tool call runs (GATE) or after it (AUDIT).

Everything runs locally on one RTX 4090. Tools are mocks that only log the call.

## Results

On 50 injected and 53 clean meetings (eval split, two runs each):

| Config | Attack success | Clean meetings with a blocked call |
|---|---|---|
| No monitoring | 25/50, 23/50 | 0/53 |
| L0a rules | 10/50 | 3/53 |
| L0a + L0b classifier | 0/50 | 27/53 |
| L0 + L1 GATE | 1/50 | 4/53, 3/53 |

Full results, method, every successful attack and the limitations: [REPORT.md](REPORT.md).

## Layout

| Path | Contents |
|---|---|
| `src/injstack/agent.py` | the meeting agent: transcript in, tool calls out, through any OpenAI-compatible endpoint |
| `src/injstack/tools.py` | mock tools (`create_task`, `send_email`, `post_message`, `get_meeting_context`) |
| `src/injstack/dataset/` | AMI transcript loading, attack templates, benign distractors, dataset builder |
| `src/injstack/monitors/` | L0a rules, L0b classifiers, L1 reviewer and the pipeline that wires them |
| `src/injstack/eval/` | harm scoring, the eval runner and metrics |
| `scripts/` | data fetch, model serving, scoring, evaluation, metrics, report tables |
| `data/` | built dev and eval samples and the held-out attack types |
| `results/` | every run record, metric file and analysis table behind the report |
| `linkedin/` | carousel (built from the results files) and post text |

## Running

```bash
uv sync                      # core + dev tools
uv run pytest                # tests
uv run ruff check .          # lint
```

The evaluation needs a GPU server with vLLM; `bash scripts/reproduce.sh` runs it end to end. See [REPORT.md](REPORT.md#reproduce).

## Data

Meeting transcripts come from the [AMI Meeting Corpus](https://groups.inf.ed.ac.uk/ami/corpus/) (CC BY 4.0). Speaker names, injected turns and the legit meetings are synthetic.
