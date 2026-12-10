# eg-aa v2

Read `HANDOFF.md` first: project context, how to run it, current state, next steps and rules.

Short version of the rules:

- Never put credentials into files, commits or chat; `apps/api/.env` holds them and is git-ignored.
- Do not push or deploy to the shared cluster without the user's explicit OK.
- Push only to `origin` (the self-hosted Gitea), never to the public GitHub repository.
- Work directly on `main` (no feature branches needed); run `git pull --ff-only` before starting.
- Destructive database commands need the user's explicit consent each time.
- Before finishing a change, run `pnpm lint`, `pnpm format:check`, `pnpm typecheck` and `pnpm test`.
