# WorkIt

## Clone

```bash
git clone --recurse-submodules https://github.com/workitjobs/workit.git
```

The Fill engine is a private submodule. You need read access to
`workitjobs/fill-engine`.

A clone from before the 2026-11-05 rename moves with these commands. Run
the last two in each worktree too; the check after them must print the
`workitjobs` URL:

```bash
git remote set-url origin https://github.com/workitjobs/workit.git
git submodule sync --recursive
git submodule update --init --recursive
git -C autofiller_extension/fill-engine remote get-url origin
```

Never create an org named `WorkIt-CSE-416` or a repo named `WorkIt-CSE416`:
GitHub redirects the old URLs, and a new org or repo with an old name
breaks every old clone and link.

## Requirements
Frontend:  

Check with `node -v`. If you need to install or switch versions:

- **macOS / Linux:** [nvm](https://github.com/nvm-sh/nvm), then `nvm use` in this folder
- **Windows:** [nvm-windows](https://github.com/coreybutler/nvm-windows) or the [official installer](https://nodejs.org)

Backend: 

**macOS**: 
```bash
brew install uv
``` 
**Windows**: 
```bash
winget install --id=astral-sh.uv -e 
pip install uv
```

Databases: 
```bash
 cd backend/ 
 uv run alembic upgrade head 
```
## Deployment 
```bash 
https://workitjobs.ai
```

## Env files

The `.env` files come from Infisical, never from Slack. Once: accept the
Infisical invite, join its `dev`, `prod` and `Logins` projects
(`docs/secrets.md`, Access), install the CLI
(`brew install infisical/get-cli/infisical` on macOS, `winget install
infisical` on Windows) and run `infisical login`. Then, from the repo root:

```bash
npm run env
```

Run it again whenever someone says a value changed. To change a value,
change it in Infisical and tell the team its name. Details:
[docs/secrets.md](docs/secrets.md).

## Local Development 
```bash
cd frontend
npm install
npm run dev
```

```bash 
cd backend
```

```bash
uv sync
uv run uvicorn app.main:app --reload
```

## Run the Mac tests on your Mac

Setup and going online: [docs/developer_mac_runners.md](docs/developer_mac_runners.md), "Set up your Mac".

## Cross-platform notes
**Windows only:** if `npm install` fails on long paths inside
`frontend/node_modules`,
enable long path support once:

```powershell
git config --global core.longpaths true
``` 
If `uv` doesn't work, run 
```bash
python -m uv
```

## License

Proprietary ([LICENSE](LICENSE)) — © 2026 Xiang Liu, Brian Cao, Andrew Shi,
Lisul Elvitigala, Vedant Vyas. All rights reserved.

That this code is visible grants no license. No copying, modifying,
redistribution or reverse engineering, no use to train AI models, no giving it
to an AI tool to understand or recreate it, and no recreating it from what you
read here. The software comes with no warranty.

The two browser extensions, `apply-agent/worker-extension/` and
`autofiller_extension/` (the WorkIt extension), each have their own license of
the same kind ([the Worker's](apply-agent/worker-extension/LICENSE),
[WorkIt's](autofiller_extension/LICENSE)). Third-party code keeps its own
license (each `NOTICE`, `apply-agent/legal/`). Versions pushed before the
proprietary licenses (2026-11-14 for the extensions, 2026-12-21 for the rest)
stay under MIT.
