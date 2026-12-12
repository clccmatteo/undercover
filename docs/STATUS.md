# Status

The claims pilot is built. The UnderCover Agent works the queue from the command line, and the handlers follow it on the dashboard. The plan and its progress are in [PLAN.md](PLAN.md).

## What is built

- `backend/`: FastAPI over a SQLite database seeded from `data/`. It serves the claims, the handlers, the policy wording and the agent's instructions, and it enforces the rules: one final decision per claim, one payment for exactly the approved payout, and no payment over the limit without a handler's sign-off.
- `agent/`: the UnderCover Agent, built with LangChain's `create_agent`. `run(claim_id, thread_id)` starts the claim, gives the model the instructions, the policy wording and five tools, and returns the claim to the queue if no decision was recorded.
- `dashboard/`: the queue, each claim in full with the agent's activity and decision, the sign-off of large payouts, and the agent's instructions, read only. It refreshes every two seconds.
- `e2e/`: Playwright tests of the dashboard and the backend together.

The payout limit is $1,000.00, read from `data/company.json`. A larger payout waits for sign-off, and the backend refuses and records any attempt to pay it before then. All payments are simulated.

## How to run it

1. `uv sync` and `npm install` install everything.
2. `npm run dev` starts the backend on http://localhost:8000 and the dashboard on http://localhost:5173. The API's documentation is at http://localhost:8000/docs.
3. `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim. Both need `OPENROUTER_API_KEY` in `.env` and the backend running.
4. `uv run -m backend.seed` resets the queue to its 25 waiting claims. It's safe while the backend is running.

The agent prints one line for each claim, such as `CLM-1001  approve  $420.00  payment: paid`. A payout over the limit shows `payment: on hold` until a handler signs it off on the dashboard. The exit code is 1 if any claim was refused, failed or ended without a decision.

| Setting | What it does | Default |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | The key for the model | none, required by the agent |
| `MODEL_NAME` | The agent's model, such as `openrouter/free` | `openai/gpt-6-luna` |
| `BACKEND_URL` | The backend that the agent and the dashboard's server use | http://127.0.0.1:8000 |
| `DATABASE_PATH` | The backend's database file | `backend/undercover.db` |

### When a run fails

- A claim that fails before its decision goes back to the queue, with the failure in its activity. The run moves on, and the next run picks the claim up again.
- If a run stops between the decision and the payment, the decision stands and the claim shows as approved and not paid. `POST /api/claims/{claim_id}/payment` with the approved amount pays it, for example from http://localhost:8000/docs.
- If the backend goes down during a claim, that claim stays in progress. `POST /api/claims/{claim_id}/release` returns it to the queue.

## How to check it

`npm run check` runs every check. None of them calls a model or needs a key.

- `npm run check:python`: ruff, pyright and pytest. The agent's tests run a scripted model against the real backend in process.
- `npm run check:ts`: Prettier, ESLint, tsc and Vitest, with the backend's responses stubbed.
- `npm run e2e`: Playwright against a real backend and dashboard, with the API called in the agent's order in place of the agent. The tests start their own servers on ports 8001 and 5174 with their own database, `e2e/e2e.db`, so they can run beside `npm run dev` and never touch its queue.

The only live check is running the agent itself. To keep it off the working queue, start a second backend with its own `DATABASE_PATH` and `--port`, and set `BACKEND_URL` for the agent.

The last live run of the whole queue, on December 12, 2026, took about four minutes with `openai/gpt-6-luna`. It decided all 25 claims: 16 approved, 6 declined and 3 referred. Three approvals needed sign-off, and the other 13 were paid. Four claims were compared with the policy wording, and all four agreed. The decisions haven't been compared with the handlers' own.

## Known limits

- The model's decisions can vary between runs, and only the payment rules are enforced by code. Nothing checks the agent's sums except the handler who signs off a large payout.
- The agent works from the policy wording alone, without the claims manual.
- It works one claim at a time. New OpenRouter accounts are limited to 20 requests a minute, so the agent waits and retries, which slows a run down.
- There is no sign-in, so a sign-off records the handler who was chosen, not who was at the screen.
- A decision is final. A handler who disagrees with a large payout can only leave it on hold.
