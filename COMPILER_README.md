# Form — compiler release

**Start here: [COMPILER.md](COMPILER.md)** for setup, CLI, validation, versioning and limitations. The data migration notes below describe the preceding training-package release. The Python compiler is now included; the website remains unchanged. See [TEST_RESULTS.txt](TEST_RESULTS.txt) for the automated test run.

---

# Form — complete training data migration

FWS 1.0, program hybrid_calisthenics v2.0.0. This is data only, not a new website.

## Files

- `exercises-upper.yaml`: unchanged 23 upper-body definitions.
- `exercises-lower.yaml`: 19 lower-body definitions, including optional variations.
- `exercises-cardio.yaml`: 4 cardio modalities.
- `exercises-mobility.yaml`: 6 mobility/recovery/handstand definitions.
- `assets/`: 52 local PNG schematic illustrations. All library paths are relative to this package root.
- `exercise-library.embedded.json`: combined library with embedded images; generated convenience copy, not a fifth source library.
- `programs/hybrid_calisthenics_v2.yaml`: canonical program source.
- `data/programs/hybrid_calisthenics_v2.json`: portable bundle, including exact dependency closure and embedded illustrations.
- `data/registry.json`: registry relative to data root.
- `legacy-id-map.json`, `legacy-entry-map.json`: old app ID mappings; not migrated session logs.
- `fitness.schema.json`, `WORKOUT_FORMAT.md`: unchanged original spec.
- `VIDEO_LINKS_NEW.md`, `VIDEO_LINKS_UPPER.md`, `VALIDATION.md`: provenance and checks.

## Migration decisions

- All A/B/C working sets, targets, unilateral conventions and RIR are preserved; chat rest ranges restored rather than retaining only old website maximums. Timings are estimates.
- Leg ramp-up sets use FWS open targets with reps/weight tracking: 3 + optional 1 RDL and 1 + optional 1 hack squat, placed immediately before respective work. Legacy source fixed them at max counts. No arbitrary target weights or warm-up rep targets added.
- Day C remains 21 working sets. Optional Bulgarian split squats, conventional/trap deadlifts, calf variants, tibialis work, Copenhagen plank, hip abduction are library entries only. Conventional deadlift 3×4–6 and replacing two hack sets with Bulgarian split squats are documented notes, not automatic substitutions because FWS V1 cannot prescribe alternative-specific targets. Hack alternatives with compatible prescriptions are permitted, but adjust actual load and record machine/basis; barbell squat not a direct entry substitution because basis differs.
- Tue 40–45 min, Sat 45–60 min, running as default with alternative modes; Saturday easy intensity proposed. Swimming can be selected on Saturday. Talk test is qualitative; HR zones are individualized.
- Optional daily 10–20 min mobility/handstand routine is a new concrete proposal based on prior goals, not an already agreed prescription. Handstand duration is the whole practice window.
- Program cycle eight weeks, week 8 optional deload/reassessment; no invented activation date, session history or automatic progression.
- Original illustrations reused; additional diagrams are simplified schematic references, not photo-quality or machine-specific, with search fallback links. Direct links are not guaranteed playable; see provenance.

## Next implementation

Build the general compiler and semantic validator, then refactor the frontend to load the registry/bundle. The current website does not support these files yet. Do not copy the JSON into the existing app expecting it to load.
