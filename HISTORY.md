# Form / 03 — Persistent training history

## Scope
This release replaces the temporary MemorySessions controller in Form / 02 with a local IndexedDB implementation. The compiler, FWS 1.0 schema, exercise libraries, program source and compiled data are unchanged. Program-file import, full browser/Python program validation parity, offline caching and CI deployment remain future work.

## Use the application
1. Serve `docs/` over HTTP(S). For GitHub Pages use the same host as your previous installation and deploy the `docs/` folder. Open the published app in Safari.
2. Select a program. Choose a weekly schedule slot or an ad hoc workout. Optionally select **Start training cycle** and enter its local start date. Monday-based weeks and partial week one follow FWS 1.0. Starting a new cycle archives the previous cycle for that exact program version; history is retained.
3. Record reps, load, time, assistance, sides and other metrics as usual. The storage status shows saving, saved, or failure. Wait for the saved status before leaving. An untouched form is not stored; the first real measurement or notes establish the session start time.
4. **Finish & save** moves the draft into history; **Finish & export JSON** also downloads the FWS session. **Abandon & save** preserves a prematurely stopped session with status abandoned. Unperformed sets are never marked complete. A fresh workout is displayed after successful finalization.
5. **History & backups** jumps to history. Resume, export or explicitly discard unfinished drafts; open completed/abandoned sessions to see recorded data, or download the exact FWS record. Previous performance is displayed in expandable exercise cards when comparable completed records exist (exercise revision, actual loading basis/type/method, target type, side convention and easy vs other intent). It is not a weight recommendation and does not automatically alter the current prescription.
6. Export a full **Backup JSON** regularly and store it outside the browser (e.g. Files/iCloud Drive). CSV is a flat, per-set export for analysis; it is not a lossless backup. Use **Restore backup / session** to merge a backup or individual completed/abandoned FWS session exports. The application rejects divergent records with the same keys instead of overwriting them. Identical reimports are idempotent. Individual unfinished FWS exports require a full draft-context backup to resume reliably.

## Data model
Database: `form-training-fws`, IndexedDB version 1. Object stores use keyPath `key` and contain `{key,value}` wrappers. `value` remains an ordinary FWS 1.0 document. The database version is independent of the FWS schema version.

| Store | Key | Value |
|---|---|---|
| `drafts` | Serialized `[program_id@version, workout_id, schedule_slot_id or null, preview_week or null, activation_id or null]` | FWS `training_session` (`in_progress`) |
| `sessions` | Session ID | FWS `training_session` (`completed` or `abandoned`) |
| `activations` | Activation ID | FWS `program_activation` |

An activation is optional. One active cycle is supported per exact program version; archived cycles remain stored. Ad hoc sessions do not require a cycle. The session snapshot contains the original workout and exercise identity/name revisions. Records continue to be readable even if their program version is removed from the registry; resuming an old draft requires the original compatible program bundle. Use the export/discard actions for drafts from unavailable versions. Training history has no dependency on live exercise library contents. The dashboard checkmark means a completed session with matching activation, schedule slot and actual local date; rescheduled sessions are kept in history, but exact intended-date completion tracking is not implemented. Week previews remain selectable; they do not reschedule workouts automatically.

### Implementation
`docs/js/storage.js` contains `PersistentSessions`, date/week helpers and CSV export. `app.js` connects the controller, history UI and session validation. A cache holds draft copies, with serialized IndexedDB writes. Writes and finalization acknowledge transaction completion, not just request success. Finalization adds an immutable session and deletes the draft in one transaction. Draft writes compare the expected prior state against persisted state, detecting a conflicting writer in another tab; reload after exporting any conflicting unsaved draft. Reads are cached for the current page; simultaneous tabs are not live-synchronized. All mutations inside a transaction are issued from request success callbacks (avoids relying on promise microtasks to retain an active transaction in WebKit). Backups merge atomically, reject key conflicts, and cannot overwrite distinct local records. The app exposes a persistent failure state if local storage is unavailable or a write fails; export current draft or backup before reloading. The database is local, not encrypted by the app and not synchronized or uploaded to GitHub.

### Backup envelope
```json
{
  "kind": "form_local_backup",
  "backup_version": 1,
  "exported_at": "2026-12-13T11:00:00Z",
  "drafts": [],
  "sessions": [],
  "activations": []
}
```
Draft elements have `key` and `value` fields. Sessions and activations are raw FWS documents. This storage-specific envelope does not extend the FWS schema. The browser checks the envelope, FWS structure, session references, loading conventions, timestamps and set indices before merge. The Python compiler remains authoritative for full FWS validation. Import is capped at 20 MiB per file; for very large histories export individual session files or split a full backup carefully before import. Export always includes all cached drafts including edits not yet committed, which is useful if a write fails. A completed session is never silently overwritten. CSV escapes spreadsheet formula prefixes; full notes, snapshot and session metadata are preserved in JSON rather than CSV.

## Migration from earlier versions
- Form / 02: previously exported completed/abandoned FWS JSON files can be imported individually via Restore backup / session. Previously unsaved temporary memory drafts cannot be recovered after closing the old page. Before updating, export any needed drafts and complete/export finished sessions.
- Form / 01: the `form-training-v1` localStorage object is left untouched. If accessible at the same origin, use Export original local data. If a separate origin or installed web app has isolated storage, use the original app's backup export there. Do not clear the old site until you have a copy. We retain `legacy-entry-map.json` and `legacy-id-map.json` for a future conversion tool. Old data uses free-text actual values, ambiguous weight basis and combined sides; it is deliberately not automatically converted to numeric FWS records. No legacy history is invented or silently discarded. Manual conversion should preserve the original source and unresolved measurements rather than guess. If you have original records, use those as a migration test case.

## Testing
`python -m unittest discover -s tests -v` — existing compiler regression.
`pip install playwright` then `python -m playwright install chromium` (or use installed Chromium).
`python tests/renderer_smoke.py` and `python tests/history_smoke.py` serve HTTP and use a real browser origin. For system Chromium pass `--chromium /usr/bin/chromium`. For a restricted environment add `--simulated`: tests use a test-only request/transaction-shaped IndexedDB double plus simulated fetch. This does not verify physical persistence, browser-specific transaction scheduling, true reload durability, quota behavior, or Safari. The double is not in the published site.

## Known limitations
- Native HTTP navigation is blocked in the execution environment, so actual IndexedDB persistence/reload, iPhone Safari and live GitHub deployment need testing on a normal device. Tested the controller and UI with a simulated fetch and transactional database double, not a native database. A live test entry point is supplied.
- Use one editing tab at a time; stale draft writes are rejected, but live synchronization between tabs/devices is not offered.
- Browsers may clear/evict data or isolate Safari vs installed web-app storage. Private browsing may be temporary. Export backups. Moving to a different hostname/origin may prevent access to the prior database. Changing program versions is safe; changing browser storage origin is not automatic migration.
- Technique guide checkmarks, timer countdown and current view selection are transient. Actual set and session data are persisted. No service worker/offline app caching in this release; the page must be loaded before use.
- The history view shows all local records and looks up prior performance from a memory cache. For very large histories, pagination/indexed querying will be a subsequent improvement.
