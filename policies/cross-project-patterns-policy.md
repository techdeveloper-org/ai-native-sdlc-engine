# Cross-Project Pattern Detection Policy (v2.0)

**Status:** Report only, adds no gate | **Priority:** LOW

The file keeps its old name. In the pipeline nothing is compared across
projects: it detects technology names from the current project's files, and
nothing uses them.

---

## 1. What runs

The Level 1 context loader calls `detect_patterns_detailed()` in
`sdlc_engine/context/architecture/pattern_detector.py` once per run, for the
current project root only. It runs on a context cache hit too, because the cache
does not track dependency manifests.

| State key | Content |
|---|---|
| `patterns_detected` | Sorted list of names |
| `pattern_metadata` | `categories` (category to names) and `pattern_count` |
| `pattern_detection_available` | `false` when the detector could not run; the other two keys are then absent |

No step or prompt reads these keys. Nothing is injected into a prompt, suggested,
applied, warned about or blocked. If detection fails, Level 1 carries on.

---

## 2. What is detected

Marker files and folders, and dependency manifests, are looked for in the project
root. File extensions and Kubernetes manifests are looked for in the root and its
immediate subfolders. The dependency manifests are `requirements.txt`,
`requirements-dev.txt`, `Pipfile`, `pyproject.toml`, `package.json`, `pom.xml` and
`build.gradle` (not every name reads every one; `build.gradle.kts` is read for
`spring-boot` only). Files of 512,000 bytes or more are not read.

| Category | Names | Evidence |
|---|---|---|
| Language | `python`, `javascript`, `typescript`, `java`, `kotlin`, `go`, `rust`, `ruby`, `csharp` | Marker file or file extension (`build.gradle.kts` alone reports `kotlin`) |
| Framework | `flask`, `django`, `fastapi`, `react`, `angular`, `vue`, `nextjs`, `express`, `nestjs`, `spring-boot` | Manifest word; `manage.py`, `angular.json`, `next.config.*`, `.jsx`, `.tsx`, `.vue` |
| Library, testing, build | `sqlalchemy`, `pytest`, `maven`, `gradle` | Manifest word or marker file |
| Database | `postgresql`, `mysql`, `mongodb`, `redis`, `sqlite` | Manifest word; `.db`, `.sqlite`, `.sqlite3` files for `sqlite` |
| Authentication | `jwt`, `oauth` | Manifest word |
| DevOps, CI | `docker`, `kubernetes`, `github-actions`, `jenkins` | Docker files; a `k8s` or `kubernetes` folder, or a YAML file with both `apiVersion:` and `kind:` at the start of a line; `.github/workflows`; `Jenkinsfile` |

A manifest word is a whole word, ignoring case: `motor` is not found in
`motorsport`, `redis` is found in `django-redis`. The manifest is searched as
text, so a name in a comment or description counts. Kubernetes manifests are read
as UTF-8: a UTF-16 file, or a Helm `Chart.yaml` with no `kind:`, is not reported.

---

## 3. Manual command

Nothing in the pipeline runs this. By hand, it lists the names per immediate,
non-hidden subfolder of a folder; subfolders with none are left out.

```bash
python sdlc_engine/context/architecture/pattern_detector.py <folder> --all-projects
```

It prints to the terminal (`--json` for JSON) and stores nothing. It counts no
projects, computes no confidence and copies no code.

---

## 4. Not implemented

Earlier versions of this policy described sibling-project analysis in the
pipeline, a 3-project threshold, confidence bands, pattern storage, suggestions,
`detect-patterns.py`, `apply-patterns.py`, configuration, logs and periodic runs.
None of these exist in this repository.

Putting detected names, or code from other projects, into a prompt would change
behaviour and could carry private content from one project into another. That is
left to the owner to decide.
