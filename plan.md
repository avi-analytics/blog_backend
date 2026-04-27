# Modular Deployment Plan

This repository now separates the project into four top-level areas:

- `backend/`: the live API that goes to Render
- `frontend/heat-stress-watch/`: the portable Quarto post bundle that gets copied into your separate blog repo
- `pinger/`: the keep-alive script used by GitHub Actions
- `tools/`: local build helpers that prepare frontend data and config

Shared Python code used by the backend and build tools remains in `src/temperature_dashboard/`.

## Folder Ownership

### Render deployment

Render needs:

- `backend/`
- `src/`
- `pyproject.toml`
- `render.yaml`

Render does not need:

- `frontend/`
- `pinger/`
- GitHub Actions workflow files

The Render service starts `python backend/app.py`.

## Quarto blog deployment

Your separate Quarto blog should receive only the post bundle:

- `frontend/heat-stress-watch/index.qmd`
- `frontend/heat-stress-watch/styles.css`
- `frontend/heat-stress-watch/assets/`
- `frontend/heat-stress-watch/data/`

The intended workflow is to copy the whole `frontend/heat-stress-watch/` folder into a post folder inside the blog repo. Because the CSS, JS, and data are all relative to `index.qmd`, the bundle stays portable.

Your blog repo remains the only place that should have the real `_quarto.yml`.

## GitHub Actions pinger

GitHub Actions needs:

- `pinger/pinger.py`
- `.github/workflows/ping-backend.yml`

It does not need the frontend or backend source tree at runtime beyond checking out the repo and running the pinger script.

## Local Build Helpers

### Rebuild static frontend data

Run:

```bash
python tools/build_site_data.py
```

By default this writes into:

```text
frontend/heat-stress-watch/data/
```

If you need a different output location:

```bash
python tools/build_site_data.py --output-dir path/to/bundle
```

### Point the frontend bundle at the deployed backend

Run:

```bash
python tools/prepare_frontend.py --api-base-url https://<your-render-service>
```

This writes:

- `frontend/heat-stress-watch/data/api-config.json`

It can also do a local Quarto render of the single post bundle for testing.

If you only want to update the API config:

```bash
python tools/prepare_frontend.py --api-base-url https://<your-render-service> --skip-render
```

## Render Deployment Steps

1. Push the repo to GitHub.
2. Create the Render service from `render.yaml`.
3. Add Google Earth Engine credentials as a Render secret file.
4. Set `GEE_CREDENTIALS_PATH=/etc/secrets/gee_service_account.json`.
5. Deploy and verify:
   - `GET /api/ping`
   - `GET /api/city-heat`

The current `render.yaml` also includes placeholder env vars for:

- `GEE_CREDENTIALS_PATH`
- `GEE_PROJECT_ID`
- `GEE_SERVICE_ACCOUNT`

## Blog Deployment Steps

1. Rebuild frontend data if needed:

```bash
python tools/build_site_data.py
```

2. Update the backend URL in the frontend bundle:

```bash
python tools/prepare_frontend.py --api-base-url https://<your-render-service> --skip-render
```

3. Copy `frontend/heat-stress-watch/` into the desired post folder in the blog repo.
4. Ensure the blog project copies the bundle resources when rendering.
5. Render and publish the blog normally.

## Pinger Deployment Steps

The workflow file is:

- `.github/workflows/ping-backend.yml`

Required GitHub secret:

- `BACKEND_BASE_URL`

The workflow runs every 10 minutes and executes:

```bash
python pinger/pinger.py
```

## Resulting Separation

After this refactor:

- the backend is no longer coupled to a repo-root Quarto site
- the frontend is a portable post bundle, not the homepage of this repo
- the pinger is isolated to its own folder and workflow
- the build helpers write directly into the frontend bundle structure
