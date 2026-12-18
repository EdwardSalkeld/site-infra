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

[Palm Putt](https://game.salkeld.net/minigolf/) runs its tests and bundles the game into a single HTML file in `dist/`. Both `/minigolf` and `/minigolf/` accept shared rounds such as `?course=12&holes=18`.

[Carpark](https://game.salkeld.net/carpark/) runs its engine tests before Pages publishes the HTML and two scripts. The Worker redirects `/carpark` to `/carpark/` so relative script URLs resolve within the game directory.


The `salkeld-game` Worker owns `game.salkeld.net`. Each entry in the `games` dictionary creates an independent Pages project and maps its URL prefix to the project's assigned Pages hostname. For example, `/golden-key?map=2` requests `/?map=2` from the Golden Key project. The root is reserved for a future directory.

To add a game, grant the Cloudflare GitHub app access to its repository and add a unique slug and project configuration. Publish the game as `index.html` at the project root. For games with separate assets, use URLs prefixed with the game slug or an explicit base URL ending in a slash. All games share one browser origin, so namespace local storage by game.

Run `node --test game-router.test.mjs` to check routing. The Cloudflare API token used by Pulumi needs permission to manage Workers scripts and custom domains as well as Pages.
