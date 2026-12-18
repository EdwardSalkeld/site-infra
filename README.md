# Site-infra

This is the IaC repo for hosting my very barebones personal site.

Requires `uv` installed.

## Current infra

Cloudflare PagesProject to host site, with custom domain and DNS record.

## Development

### Formatting

Format the Python code from the repository root:

```bash
uv run ruff format .
```

Check formatting without changing files, using the same command as CI:

```bash
uv run ruff format --check .
```

Formatting is checked automatically on pull requests.

### Type Checking

This project uses [ty](https://docs.astral.sh/ty/) for type checking. To run type checks locally:

```bash
# Install dependencies including dev dependencies
uv sync --all-groups

# Run type check
uv run ty check .
```

**Note:** Type checking runs automatically on pull requests as an advisory check (non-failing). 

⚠️ **Known Limitation:** ty v0.0.3 currently times out on this codebase due to complex Pulumi dependencies. The codebase has been verified to have no type errors using alternative type checkers (mypy). This is a known issue with early-stage ty and will be resolved in future versions.

## Games

The salkeld-arcade Pages project builds EdwardSalkeld/arcade with `node build.mjs` and publishes `dist/`. Grant the Cloudflare GitHub app access to the repository before deploying. The root build discovers games by their game.json manifests. New games only require an arcade PR.

During migration, verify the Pages deployment at its assigned pages.dev address before attaching game.salkeld.net. If Pages has no initial deployment, trigger a production deployment from the Pages dashboard.
