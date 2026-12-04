# CITY-WALK AUDIT — MACHINE-READABLE
# Version for AI agents. Structured, terse, no prose.
# Companion file: AUDIT_2026-12-04_HUMAN.md (Russian, human-readable).

audit:
  meta:
    project: city-walk
    repo: github.com/beepXB/city-walk (private)
    audit_date: 2026-12-04
    audited_by: "kimi-k3 (SYNTX.AI) — automated code+docs audit"
    prior_audit: legacy/docs/city-walk_audit.md (2026-11-04, by previous AI agent)
    latest_release: v1.1.292 (releases/city_v1.1.292.html, 7,182,262 bytes, 2026-11-21)
    data_version: "CITY/TERRAIN/FOREST unchanged since at least v1.1.288 (md5-identical across 288-292)"

  state_summary: |
    Playable PS1-style 3D walker (Three.js r128, single self-contained HTML,
    works offline via double-click, GLTF base64-embedded). Three spawn points,
    bear hazard, weather/day-night cycle, WebAudio ambience, settings menu, HUD.
    Active development stalled 2026-11-21 at v1.1.292.

  metrics:
    city: {buildings: 2200, roads: 3042, areas: 291, fences: 222, towers: 14, water_bodies: 31, river_segments: 15, poi: 468, names: 1586}
    building_categories: {0_residential: 574, 1_: 10, 2_: 564, 3_garage: 101, 4_: 573, 5_school: 21, 7_: 1, 8_shop: 147, 9_civic: 209}
    terrain: {grid_m: "741x641", cell_m: 10, cells: 474981, extent_km: "7.4 x 6.4"}
    forest: {chunks: 109, trees: 221061}
    release_html_bytes: 7182262
    game_js_bytes: 1088173   # ~1062 KB of hand-written JS inside the HTML
    js_functions: 183
    threejs: r128 via 2 CDNs (cdnjs + jsdelivr)

  strengths:  # keep
    - id: S1
      note: "DEVLOG.md (2630 lines) is an exceptionally good decision journal; AGENTS.md codifies 'do-not-touch' core (buildWorld/collide/physics/decodeCity/audio/STYLE_*/paint*). Regression protection by policy."
    - id: S2
      note: "Documented coordinate convention (Web Mercator, x=(mx-OX)*10, z=-(my-OY)*10, OX=10411933, OY=7608072.5) with a written postmortem (DEVLOG §14). Prevents the 'mirrored city' class of bugs."
    - id: S3
      note: "Data pipeline is staged and (in intent) reproducible: map.osm + gkh2.csv + DEM + WorldCover -> gen_*.py -> CITY/TERRAIN/FOREST.json -> build -> HTML. Provenance & licenses tracked (ATTRIBUTION.md, DATA_SOURCES.md, OSM ODbL attribution embedded)."
    - id: S4
      note: "extract_release.py + data/intermediate/<ver> allow byte-exact roundtrip rebuild of past releases (rebuild_from_intermediate.py --check). Snapshot backups of releases exist."
    - id: S5
      note: "Playwright smoke-test scripts (chk28x.py) — automated 'boot + start + weather override + grain opacity' checks. Rare discipline for a solo HTML project."

  problems_game:   # hierarchy: critical > high > medium > low
    - id: G1
      severity: critical
      area: gameplay
      title: "Effectively no gameplay loop"
      detail: "Only systemic hazard is bear (bearStep/die/revive). No objectives, collectibles, progression, interaction, win/lose state beyond death. After the weather/graphics polish marathon (270-292) the product is a tech demo, not a game."
      evidence: "functions list: no quest/pickup/score/inventory/trigger logic; SPAWNS = {old,len,lake}; HUD shows FPS/coords/name only."
      industry_fix: "Define a 15-minute core loop (e.g. photo/geocache collectibles at 468 existing POIs, delivery route, day-night survival economy). Paper-design first, then implement collect/interact system on top of existing POI data."

    - id: G2
      severity: high
      area: graphics/perf
      title: "No geometry instancing / LOD; single ~1 MB inline JS with monolithic buildWorld"
      detail: "221k trees and 2200 buildings are merged statically at load; no InstancedMesh (0 uses), no LOD system (0), no frustum culling tuning beyond defaults (10 manual frustumCulled flags). Scene is built once; draw calls and memory are unbounded by design."
      evidence: "grep: InstancedMesh=0, LOD=0; buildWorld=18081 chars single function; merge-everything approach."
      industry_fix: "Keep PS1 look but move repeated meshes (trees, lampposts, fences) to InstancedMesh; add distance-based mesh toggling (fog hides pop at 360 m far plane). Chunk the merged static geometry per 256 m cell so frustum culling actually works."

    - id: G3
      severity: high
      area: architecture
      title: "Whole game is one hand-edited 7 MB artifact; edits are string-surgery patches"
      detail: "Every version is produced by makeXXX.py that reads /home/user/city_vX.html, applies exact-string replacements and writes the next 7 MB file. There is no source-of-truth module tree; the HTML is the source. Merge conflicts between parallel edits are silent; one bad replace corrupts 7 MB."
      evidence: "tools/make292.py: SRC=/home/user/city_v1.1.291.html -> DST=/home/user/city_v1.1.292.html via rep() asserts; 33 makeXXX/genXXX one-off scripts in tools/."
      industry_fix: "Split into src/ ES modules (city.js, terrain.js, water.js, weather.js, audio.js, bears.js, hud.js) + a single build step that inlines data and minifies into the release artifact. Keep the release format (one HTML) but generate it, never hand it."

    - id: G4
      severity: medium
      area: audio/ux
      title: "Ambience is procedural noise; Soundtrack/ assets are unused in game"
      detail: "All ambience (wind/rain/lake/steps/growl) is synthesized via WebAudio noiseBuf/loopBuf. MUSIC_LOOP.md documents the loop trick for 'Menu Theme' but full Soundtrack/PS1_SPU/loops library is not wired in-game; menuMusic* uses a track decode path."
      industry_fix: "Either commit to generative audio (fine for PS1 vibe) and archive Soundtrack/, or build an OGG/MP3 streaming layer with the loop schema already documented."

    - id: G5
      severity: medium
      area: code_quality
      title: "Globals + duplicated helpers, no dispose discipline"
      detail: "183 functions, ~160 globals (const/let at top level), 1 'var'. Texture/geometry disposal only in clearBears (1 dispose call total). buildingNear() is O(N_buildings) per HUD frame with full bbox recompute. No TODO/FIXME markers."
      evidence: "dispose=1 in JS; buildingNear loops all 2200 buildings * per-vertex distance each hud frame."
      industry_fix: "Introduce spatial hash for buildingNear (grid already exists for collide segments — reuse it). Add dispose() on texture regeneration paths. Encapsulate state into a few modules instead of ~160 globals."

    - id: G6
      severity: low
      area: compat
      title: "Runtime hard-depends on two external CDNs and file:// fetch of a data: URL"
      detail: "three.min.js r128 + GLTFLoader from cdnjs/jsdelivr — offline 'double-click' promise breaks without internet (README claims no internet needed; data: modelUrl works, libs don't)."
      industry_fix: "Inline three r128 + GLTFLoader into the artifact (adds ~600 KB) or vendor them under vendor/ and reference relatively."

  problems_pipeline:
    - id: P1
      severity: critical
      title: "Git history is a single snapshot commit — no incremental history"
      detail: "git log shows ONE commit (9c49d02, 2026-11-21) adding everything. 2 weeks of DEVLOG (versions 262-292) have no commit-level history; rollback = pick an old 7 MB html. Prior audit (2026-11-04) already flagged missing .git history; it was 'fixed' by one giant upload, which discards the benefit again."
      industry_fix: "Commit per version going forward (one release + docs per commit). Optionally rewrite nothing — just start clean from here: tag v1.1.292 as baseline 'archive/era-1', continue on main with small commits."

    - id: P2
      severity: high
      title: "Versioned one-off scripts (make280..make292, chk280..chk289) accumulate as snowflakes"
      detail: "33+ version-stamped python scripts in tools/, most reference /home/user absolute paths, each valid only for its version pair. No Makefile/config.yaml despite AGENTS.md referencing 'make data && make city' and 'paths only via config.yaml' (neither exists)."
      industry_fix: "One tools/build.py taking (src_version, patch_set, out_version); delete or move versioned scripts to legacy/tools/ after folding their logic into the canonical builder."

    - id: P3
      severity: high
      title: "Documentation rot: README/ARCHITECTURE/AGENTS lag the product by months"
      detail: "README quickstart still points to releases/city_v1.1.216.html (current=292). ARCHITECTURE.md says terrain grid is 20 m (actual 10 m — EDITORS_PLAN itself flags the discrepancy). AGENTS.md references tag v1.1.216-ref and 'make' targets that don't exist. CHANGELOG stops at v1.1.269 while RELEASES.md reaches 292."
      industry_fix: "Single source of truth: generate README version pointer + ARCHITECTURE counters from RELEASES.md at build time, or add a CI-ish check script that fails when they diverge."

    - id: P4
      severity: medium
      title: "Release files (7 MB each, ~50 versions) committed as plain git blobs"
      detail: "releases/ holds ~50 x 7 MB HTMLs; .git is already 50 MB and will grow ~7 MB per version. Clones slow, GitHub storage bloats. data/intermediate JSONs duplicate the same payload a third time."
      industry_fix: "Adopt git LFS for releases/*.html and data/intermediate, or keep only the last N releases in the working tree and push old ones to a releases-archive branch/repo. Data blobs (CITY/TERRAIN/FOREST) are 95% of the size and are already reproducible from extract_release.py."

    - id: P5
      severity: medium
      title: "No tests beyond ad-hoc Playwright probes; no CI"
      detail: "chkXXX.py scripts are manually run, version-specific, and assert console errors only. Nothing guards coordinate convention, data-schema, or roundtrip integrity automatically."
      industry_fix: "Keep the Playwright boot test, generalize it (parameterized by latest release), run on every commit via GitHub Actions. Add a schema check for CITY/TERRAIN/FOREST keys and a coordinate-inversion regression test (spawn + walk 100 m -> expected lat/lon)."

    - id: P6
      severity: low
      title: "Secrets/hygiene: no .gitignore, no LICENSE, no requirements.txt"
      detail: "Root has no .gitignore (releases, .DS_Store, __pycache__ all tracked), no LICENSE for code, no pinned python deps (playwright usage in chk scripts)."
      industry_fix: "Add .gitignore, LICENSE (code MIT; data stays under ODbL/CC-BY as attributed), requirements.txt."

  plan_fix:   # ordered, ~3 phases
    phase_0_hygiene_days_1_2:
      - "Baseline commit discipline: tag current HEAD as era/baseline-2026-11; from now 1 commit = 1 version bump + docs."
      - "Refresh README/ARCHITECTURE/AGENTS pointers to v1.1.292; reconcile 10m vs 20m grid note; regenerate or trim CHANGELOG tail (270-292)."
      - "Add .gitignore, LICENSE, requirements.txt; move version-stamped scripts to legacy/tools/."
    phase_1_pipeline_week_1_2:
      - "Consolidate makeXXX.py into tools/build.py (+patch dir patches/NNNN_description.py), parameterize paths, delete /home/user hardcodes."
      - "Modularize game JS into src/ modules behind a small inliner (keep single-file release); introduce config.yaml for paths as AGENTS.md already promises."
      - "Generalize Playwright smoke test to 'latest release'; wire GitHub Actions to run it on push."
      - "git LFS (or release-archive branch) for historical 7 MB htmls."
    phase_2_game_months:
      - "Decide and paper-design the core loop (collect POIs / routes / survival). Implement interaction system reusing existing poi[468] + names[1586]."
      - "Perf: InstancedMesh for trees/fences; chunked merged geometry; reuse collision grid for buildingNear."
      - "Audio: either integrate Soundtrack/loops with MUSIC_LOOP.md schema or archive folder."
      - "Vendor three.js r128 + GLTFLoader to make offline claim true."

  risks:
    - "Modularization (G3/P2) is the riskiest change: string-patch workflow has no tests. Mitigation: keep make292.html as golden reference; after each refactor step, byte-compare or screenshot-compare rebuilt artifact."
    - "Any edit touching AGENTS.md 'do-not-touch' list needs explicit user sign-off — the policy exists and must be respected."
    - "gkh2.csv contains personal-data-level content; prior audit flagged re-check before any public release."

  agent_notes:  # for future AI sessions
    - "Read AGENTS.md §'do not touch' before ANY edit. The list is contractual."
    - "SPAWNS/STATUE are JS literals, NOT extracted by extract_release.py — rebuilding from intermediate JSON loses them; they must be re-injected or the template must be the latest html."
    - "TERRAIN grid is 10 m (ARCHITECTURE.md says 20 — trust the data, fix the doc)."
    - "data/intermediate only covers v1.1.215..236; 262-292 have no intermediate JSONs, so 'rebuild from data' is impossible for current versions — the HTML is the only source. Extract first if you need data."
    - "Prior audit (2026-11-04) found two diverging zip archives; current repo looks consolidated, but map/game_data contains TWO different geojson sets (full vs address-based) — provenance of the 'current' one is undocumented."

  remediation:  # applied after the audit, 2026-12-04 evening, released in v1.1.293
    note: "Problems of the game itself (G1-G5) are untouched. Only pipeline/build/offline items moved."
    fixed:
      - id: G6
        released_in: v1.1.293
        what: "three.js r128 (603,445 B) + GLTFLoader 0.128 (96,550 B) inlined from vendor/ by patches/293-vendor-three.py; CDN <script src> tags removed."
        verification: "tools/check.py --require-offline: 0 external loads, 5 inline blocks, all syntax-clean; file 7,123,814 -> 7,882,104 B."
        residual: "install window shrunk but artifact grew ~700 KB; three r128 remains a hard dependency frozen at r128."
      - id: P2
        what: "tools/build.py + config.yaml + patches/NNN-topic.py supersede version-stamped makeXXX.py. Root resolved from __file__, no /home/user hardcodes in new path."
        verification: "make293.py never created; build.py --list / --verify / build all run from repo root; base reproduces byte-identically with empty patch set."
        residual: "33 legacy scripts still in tools/ + legacy/; they are not deleted, only bypassed."
    partial:
      - id: G3
        what: "Silent string-surgery replaced by asserting helpers: patchlib.sub_once raises on missing or ambiguous anchor; patch returning unchanged text aborts the build; base guarded against overwrite; --verify enforces byte-exact reproduction."
        residual: "No module split (src/main.js). HTML is still the source of truth. No per-line git diff for game code."
      - id: P5
        what: "tools/check.py: node --check per inline block; CITY/TERRAIN/FOREST JSON validation incl. len(h)==n*m; required-function presence; network-load vs URL-mention separation."
        residual: "Manual invocation, no CI, no Playwright in the loop. Visual quality still unverifiable automatically."
      - id: P3
        what: "README/ARCHITECTURE/AGENTS updated to v1.1.293: build commands, patches/, explicit ban on makeNNN.py in repo root."
        residual: "Counters not generated from RELEASES.md; CHANGELOG.md ordering still broken historically (new entries appended at tail per its own header note)."
      - id: P1
        what: "One commit per version from here on (pipeline, docs, release)."
        residual: "History before v1.1.293 remains a single snapshot commit."
    not_started:
      - "G1 core gameplay loop"
      - "G2 InstancedMesh / LOD / chunked geometry"
      - "G4 audio asset strategy"
      - "G5 spatial hash for buildingNear, dispose discipline"
      - "P4 git LFS for releases/"
    successor_plan: "docs/IDEAS_QUEUE.md (patch queue from owner's voice note) + docs/PLAN_NEXT.md (audit plan)"
