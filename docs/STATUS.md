# Status

## Built so far

- `backend/`: the queue, the claims in full, the handlers, the policy wording and the agent's instructions, read from a SQLite database seeded from `data/`. It also takes a claim through its work: start, steps, one final decision, the payment or the sign-off, and release back to the queue.
- `agent/`: the UnderCover Agent, built with LangChain's `create_agent`. `run(claim_id, thread_id)` starts the claim, gives the model the instructions, the policy wording and five tools, and returns the claim to the queue if no decision was recorded.
- `dashboard/`: in progress
- `e2e/`: one test of the first page

A payout over the limit in `data/company.json` waits for a handler's sign-off. Until then the backend refuses any payment on the claim and records the attempt. All payments are simulated.

The plan and its progress are in [PLAN.md](PLAN.md).

## How to run it

1. `uv sync` and `npm install` install everything.
2. `npm run dev` starts the backend on http://localhost:8000 and the dashboard on http://localhost:5173. The API's documentation is at http://localhost:8000/docs.
3. `uv run -m backend.seed` resets the queue to its 25 waiting claims. It's safe while the backend is running.

4. `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim. Both need `OPENROUTER_API_KEY` in `.env` and the backend running.

The agent prints one line for each claim with the outcome, the payout and the payment status, such as `CLM-1001  approve  $420.00  payment: paid`. A claim that fails prints why, and the run moves on to the next. A claim that fails before its decision goes back to the queue for a later run. The exit code is 1 if any claim failed. It uses `openai/gpt-6-luna`, or the model in `MODEL_NAME`, and the backend at `BACKEND_URL` (http://127.0.0.1:8000 by default).

If a run stops between the decision and the payment, the decision stands and the claim shows as approved and not paid. `POST /api/claims/{claim_id}/payment` with the approved amount pays it, for example from http://localhost:8000/docs.

The database is `backend/undercover.db`, created on the first start and kept between restarts. Set `DATABASE_PATH` to use another file.

`npm run check` runs every check.
