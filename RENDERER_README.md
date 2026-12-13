# Form / 02 — Data-driven personal training

The complete FWS 1.0 training stack: exercise libraries, your Hybrid Calisthenics V2 program, Python compiler/validator and generic mobile-first website.

## Quick start

The static site is already built. From this directory:

```sh
python -m http.server 8000 --directory docs
```

Open http://localhost:8000/. For GitHub Pages, publish `main` / `docs` from Settings → Pages. See [RENDERER.md](RENDERER.md) for deployment, workflow, design and limitations.

## Compile a new program

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/form.py build --out docs/data
```

Commit the source changes and the generated `docs/data/` files. No changes to the frontend are required for new supported FWS 1.0 programs. Do not commit private session logs to a public repository.

## Documentation

- [WORKOUT_FORMAT.md](WORKOUT_FORMAT.md): authoring specification.
- [COMPILER.md](COMPILER.md): compiler and validator interfaces.
- [COMPILER_README.md](COMPILER_README.md): original compiler release documentation.
- [RENDERER.md](RENDERER.md): generic frontend architecture and usage.
- [RENDERER_TEST_RESULTS.txt](RENDERER_TEST_RESULTS.txt): renderer and compiler regression checks.

## Important

Workout drafts and technique checkmarks currently live only in browser memory. Export a session JSON before reloading or closing. Persistent IndexedDB history, legacy migration, direct program import, calendar activation and offline caching remain future steps. The old website is not modified or migrated automatically. The schema and training prescriptions are unchanged.
