# Status

## Built so far

- `backend/`: the queue, the claims in full, the handlers, the policy wording and the agent's instructions, read from a SQLite database seeded from `data/`
- `agent/`: the entry point `run(claim_id, thread_id)`, with one tool that calls the health route. It doesn't work claims yet.
- `dashboard/`: in progress
- `e2e/`: one test of the first page

The plan and its progress are in [PLAN.md](PLAN.md).

## How to run it

1. `uv sync` and `npm install` install everything.
2. `npm run dev` starts the backend on http://localhost:8000 and the dashboard on http://localhost:5173. The API's documentation is at http://localhost:8000/docs.
3. `uv run -m backend.seed` resets the queue to its 25 waiting claims. It's safe while the backend is running.

The database is `backend/undercover.db`, created on the first start and kept between restarts. Set `DATABASE_PATH` to use another file.

`npm run check` runs every check.
