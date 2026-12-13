# Form / 01 — Training log

A static, mobile-first training site. No dependencies, backend, login, build or API keys. Includes Day A (muscle-up / back lever / shoulders & biceps), Day B (muscle-up / front lever / chest & shoulders) and Day C (21 lower-body working sets).

## Deploy to GitHub Pages
1. Create a GitHub repository, e.g. `fitness-log` (public on GitHub Free).
2. Upload **all files inside this folder** to the root of the `main` branch, including `.nojekyll`. Do not upload the ZIP itself.
3. Repository **Settings → Pages → Build and deployment → Source: Deploy from a branch → main / (root) → Save**.
4. Open the published URL shown by GitHub, typically `https://YOUR-USERNAME.github.io/fitness-log/`.
5. On iPhone, open that URL in Safari, tap Share → Add to Home Screen. After the first successful online load, the app's local assets are cached for offline use (external YouTube links still require internet).

## Using the tracker
- Select A/B/C, tap individual sets or the circle next to the exercise to mark all sets. Expand **Log weight & reps/time** to enter each set's load/assistance, repetitions/hold time and notes. Expand **Technique guide & video** for cues and pictures.
- Drafts automatically save separately by day. Save session creates a dated history entry and clears that day's draft. Partial sessions are allowed. Reset affects only the active draft.
- History exports JSON (includes drafts) or CSV (saved sessions), and imports JSON backups. Import replaces local data after confirmation. No server sync: data lives in the specific browser/origin; exporting a JSON backup is important, especially before clearing site data or changing devices. iOS can evict local storage. Private browsing may be unreliable.
- Optional split squats are shown as a substitution, not counted in 21 working sets. Leg warm-up uses the upper end of ramp-set ranges for checklist convenience; skip the extra prep set if not required. Complete the hack-squat warm-up immediately before hack squats. For rest ranges, the timer uses the upper bound.
- The illustrations are original schematic poses (not photos or anatomical models). Direct video links were identified for selected exercises; remaining links are explicitly labeled YouTube searches, not vetted individual videos. No external images or videos are bundled. Do not rely solely on drawings to learn complex gymnastics skills.

## Files
- `index.html`: page shell; `style.css`: responsive styles; `data.js`: exercise definitions and prescribed program; `app.js`: interaction, tracking, rendering and backup; `sw.js` and `manifest.webmanifest`: offline / home-screen support.
- Change `PROGRAM` in `data.js` to revise prescriptions, and `EXERCISES` to edit the cues, poses or YouTube links. `video` contains a YouTube video ID (optionally with `&t=seconds`); `query` is a search fallback. If modifying the program substantially, export history first: historical records reference exercise keys from the current program. Increment the cache name in `sw.js` for future major releases.

## Preview locally
From the directory, run `python3 -m http.server 8000`, then open `http://localhost:8000`. The app also works directly from index.html, except service-worker/offline installation and browser-dependent clipboard/storage behavior.
