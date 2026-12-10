# MissionStack Tech Snapshot — content pipeline

Weekly issue, Mondays 05:40 America/Chicago. One scheduled Claude task does
research → writes the issue → publishes it here → posts to the Facebook Page.
This folder holds everything the site needs to keep that running without a
human in the loop, and everything a human needs to do it by hand if the task
dies.

## Flow

```
scheduled task (Claude)                       this repo                          Facebook Page
──────────────────────                        ─────────                          ─────────────
1. research, write issue HTML  ──▶  2. snapshots/publish.py              ──▶  3. snapshots/facebook_post.py
   (brand CSS from last issue)         copies  snapshots/YYYY-MM-DD.html          builds the post text, then
                                       updates snapshots/manifest.json           publishes via Windsor.ai,
                                       commits + pushes                          Graph API, or the browser
                                            │
                                            ▼
                                 GitHub Pages rebuilds (~1 min)
                                 snapshots/index.html reads manifest.json
                                 and lists every issue
```

## Files

| Path | Role | Touched by |
|---|---|---|
| `snapshots/index.html` | Issue list. Fetches `manifest.json`, renders newest first. Static, no build step. | nobody after setup |
| `snapshots/manifest.json` | Source of truth for what is published. Schema below. | `publish.py` only |
| `snapshots/YYYY-MM-DD.html` | One self-contained issue (inline CSS, Google Fonts only). | `publish.py` only |
| `snapshots/publish.py` | Adds an issue: copies the file, updates the manifest, validates, commits. | task, or you |
| `snapshots/facebook_post.py` | Derives the Facebook post from an issue; optional Graph API publish. | task, or you |
| `.github/workflows/snapshot-check.yml` | On every push: validates the manifest and that every listed file exists. | GitHub Actions |

## Dependencies

- **Python 3.9+**, standard library only. No `pip install`.
- **git** on PATH for `--commit` / `--push`.
- **GitHub Pages** serving from the default branch, root. Already on.
- **Google Fonts** (Rajdhani, Inter, JetBrains Mono) are loaded by each issue at view time; nothing to build.
- **Posting to Facebook**, pick one:
  1. *Windsor.ai for Social Media* connector in claude.ai (the scheduled task's default). No code here; the task reads the text `facebook_post.py` prints and posts it.
  2. *Meta Graph API*: a Page access token with `pages_manage_posts` + `pages_read_engagement` from a Meta app you own. Set `FB_PAGE_ID=61596851108105` and `FB_PAGE_TOKEN` as GitHub Actions secrets or shell env, then `--publish`. Tokens expire; long-lived Page tokens last ~60 days unless the app is in Live mode with a System User token.
  3. *Built-in browser* on the laptop, signed in as the Page (what Issue 05 used on 2026-12-10). Works with "Require this computer" on the task.

Secrets never go in this repo. Keep `.env` and `post.txt` out of commits.

## Manifest schema

```json
{
  "title": "MissionStack Academy: Tech Snapshot",
  "home": "https://missionstack1.github.io/snapshots/",
  "schedule": "Mondays at 05:40 America/Chicago",
  "issues": [
    {
      "issue": 5,
      "date": "2026-12-07",
      "title": "<the 01 THE BIG ONE headline>",
      "summary": "<the masthead dek, boilerplate stripped>",
      "topics": ["AI & chips", "Space", "Cyber", "Drones", "Geopolitics", "Markets & crypto", "Consumer & gaming", "Hardware"],
      "file": "2026-12-07.html"
    }
  ]
}
```

Rules the validator enforces: unique `issue`, unique `date`, newest first, every `file` exists.

## Publish an issue by hand

```bash
python3 snapshots/publish.py ~/Downloads/snapshot-2026-12-14.html --dry-run   # see what it extracted
python3 snapshots/publish.py ~/Downloads/snapshot-2026-12-14.html --push      # copy, manifest, commit, push
python3 snapshots/facebook_post.py snapshots/2026-12-14.html                  # print the post; paste it
```

The issue HTML must keep the structure the task produces: a `.kicker` with
`Issue NN` and `Weekday, Month D, YYYY`, a `.dek`, section cards with
`aria-labelledby="s1"`…`"s8"`, and `<h3>` item titles. `publish.py` fails
loudly if any of that is missing rather than writing a half-entry.

## Backfill

Issues 01 (2026-11-08) through 05 (2026-12-07) exist as "MissionStack Tech
Snapshot" artifacts in Tyrone's claude.ai gallery. Issues 02, 03 and 05 are
here; 01 and 04 are not. Download each artifact as HTML and run `publish.py`
on it, oldest first.

## When something breaks

- **Task ran, nothing on the site**: the task lacks repo access. Recreate it in a new claude.ai chat with the repo attached; a running task cannot add repos to itself.
- **Site updated, no Facebook post**: the Windsor connector is disconnected or its token lapsed. Re-authorize in claude.ai → Connectors, or run `facebook_post.py` and paste.
- **Action failing on push**: read the check output; it names the duplicate or missing file. Fix `manifest.json` by hand or re-run `publish.py`.
- **Issue numbering drifted**: `issue` in the manifest is authoritative, not the artifact count.
