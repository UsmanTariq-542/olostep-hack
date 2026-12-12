# olostep-hack

Olostep hackathon project. Theme and requirements: TBD.

## Setup

```bash
uv sync
cp .env.example .env   # then add your keys (once .env.example exists)
```

## Workflow

- `main` is always demo-ready. No direct pushes; open a PR.
- Short-lived branches: `<name>/<task>` (e.g. `usman/scraper`).
- Pull/rebase `main` before opening a PR, delete the branch after merging.
- Add dependencies with `uv add` and commit `uv.lock`.
