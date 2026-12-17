# Consolidation control room

Independent FastAPI app for the Meridian → Vantage billing consolidation. It
does not import or change the billing application. Its six-rule target excludes
the two verification-only tasks.

## Run and persist

From the repository root, using the repository's existing dependencies:

```sh
.venv/bin/python -m uvicorn tools.control_room.server:app --host 0.0.0.0 --port 8090
```

This is a production server, not a reload/watch process. SQLite defaults to
`~/.local/share/consolidation-control-room/events.sqlite3`, **outside the repo and
build directory**. Override with `CONTROL_ROOM_DB=/absolute/external/path.sqlite3`.
A path inside the repository is rejected. Back up with SQLite's backup API (or
`.backup`), not by copying a live WAL database file alone.

On first boot, exactly eight `To Do` state events at
`2026-12-17T05:12:00Z` and one `go` activity are seeded. Restarting or redeploying
does not duplicate seeds or clear history. No specs, PRs, sessions, decisions,
audits, or parity measurements are seeded. Unknown parity displays `—/—`.

## Authentication and cross-machine writing

**The deployed Devin App proxy supplies authentication and App sharing access.**
The server must remain behind that proxy, not an unauthenticated public host.
Anyone granted access to the App can read and write; the lead Bot uses its own
signed-in Devin Chrome session. There is no extra API key or token to distribute.
An `Authorization: Bearer` header alone does **not** replace Devin sign-in.
All writes require `X-Control-Room-Writer: 1` and JSON. CORS is not enabled and
cross-site browser writes are rejected.

From another Devin machine, install the optional CLI dependency, then use that
machine's existing Chrome at CDP port 29229 (sign in to Devin and open the App
there first if needed):

```sh
python3 -m pip install 'websocket-client>=1.8,<2'
python3 tools/control_room/write.py --app "$CONTROL_ROOM_URL" --check
python3 tools/control_room/write.py --app "$CONTROL_ROOM_URL" < event.json
```

`--check` proves authenticated write access **without inserting a record**.
The writer opens a temporary App tab, makes a same-origin authenticated fetch,
then closes that tab; it never extracts, prints, or copies cookies. It exits
nonzero on rejection. Set `--cdp` for a different Chrome CDP endpoint.

Alternatively, open the deployed App in signed-in Chrome and run this in its
browser console (replace the example data with a real event):

```js
await fetch('/api/events', {
  method: 'POST',
  headers: {'Content-Type': 'application/json', 'X-Control-Room-Writer': '1'},
  body: JSON.stringify({
    event_id: crypto.randomUUID(),
    data: {type: 'activity', message: 'Your actual activity text'}
  })
}).then(async r => ({status:r.status, body:await r.json()}))
```

## Event contract

`POST /api/events` accepts **one event**:

```json
{
  "event_id": "a-unique-stable-id",
  "at": "2026-12-17T05:12:00Z",
  "data": {"type": "story.update", "story_id": "overage-rating", "state": "In Progress"}
}
```

These are **schema examples**, never automatically inserted. Supply the actual
event timestamp with a timezone; it must be between go and now. If omitted,
`at` defaults to current server UTC time. `event_id` also defaults to a UUID.
Successful writes return `event_id`, canonical UTC `at`, `recorded_at`, and
`duplicate`. For safe retries, keep the same event ID, the **returned timestamp**,
and the same data. Exact replay is a no-op; conflicting reuse returns 409.
Unknown fields or invalid values return 422. Old events are accepted and the
projection is reconstructed in **event timestamp, insertion sequence** order;
`recorded_at` separately preserves arrival time. Equal-time updates follow
arrival order. No update/delete endpoint exists.

### Story IDs

| Rules (count toward 6) | Verify only (excluded from 6) |
| --- | --- |
| `overage-rating` | `multi-line-discount` |
| `tax-base` | `late-fee-grace` |
| `proration` | |
| `promo-credit-expiry` | |
| `suspension-credit` | |
| `invoice-rounding` | |

### `story.update`

Only supplied fields change. Required: `type`, `story_id`, and at least one
patch field. Allowed fields:

```json
{
  "type": "story.update",
  "story_id": "tax-base",
  "state": "In Review",
  "spec": "One paragraph: Meridian behavior; Vantage behavior; change; test.",
  "session_url": "https://devin-gtm.devinenterprise.com/sessions/REAL_SESSION_ID",
  "pr_url": "https://github.com/COG-GTM/vantage-telco/pull/123",
  "blocked_finance": true,
  "auditor": {
    "branch": "actual-branch-or-commit",
    "differing": 0,
    "total": 200,
    "regressions": 0,
    "details": "The Auditor's actual report, including rule variance and comparison."
  }
}
```

States: `To Do`, `In Progress`, `In Review`, `Verified`, `Merged`. Corrections or
regressions may move a story backward; the lead owns the policy decision. Setting
state does not fabricate an audit. `null` clears spec, links, or auditor; state
and blocked flag cannot be null. Auditor requires branch, differing, total, and
regressions, with optional details. The card shows its measurement time and branch.

### `decision.upsert`

```json
{"type":"decision.upsert","decision_id":"tax-policy","title":"Which tax base?","status":"open","waiting_on":"Finance / Billing Policy Desk","details":"Actual question and context."}
```

Send the same decision ID with `status: "resolved"` to resolve it; supply the
full decision each time. `waiting_on` is required (can be empty for resolved).

### `activity`

```json
{"type":"activity","message":"Actual activity text."}
```

Story/decision/scoreboard updates also produce activity automatically, with the
original event timestamp. Do not send a duplicate activity unless intentional.

### `scoreboard.update`

```json
{"type":"scoreboard.update","differing":152,"total":200}
```

This records the Auditor's actual overall differing-account count. Specs and PR
counts are derived from the six rule cards; Verified counts include Merged
stories, and Merged counts only current Merged stories. These four counts cannot
be manually overridden to contradict the board. Verify-only tasks never inflate
them. Differing remains unknown until explicitly recorded.

## Reading and history

- `GET /api/snapshot`: cards, scoreboard, decisions, activity, state history.
- `GET /api/events`: full durable event export, including arrival timestamps.
- `POST /api/writer-check`: authenticated writer probe; no mutation.
- `/docs`: generated OpenAPI contract and request validation.

The chart is a stacked step-area plot of the six rule stories. Each dot is a real
state-event timestamp, not a periodic sample. Equal-time events form one state
snapshot. The last known state is held forward to now, explicitly labeled as
such, without storing an invented event or sample. Page refreshes only read.
The live UI refreshes every five seconds and marks failures as stale.

## Verification

```sh
make test PY=.venv/bin/python
```

API tests use isolated temporary SQLite files, never the production database.
UI fixture testing must also use a separate `CONTROL_ROOM_DB`; only the lead Bot
writes genuine later events to production.

## Deployment notes

Deploy with `deploy_devin_app` as `consolidation-control-room`, using the above
production command. On subsequent versions alternate ports (8090/8091), keep
the same external SQLite path, commit before deploying, and leave the old port
running until at least 15 seconds after the traffic switch. The App is managed
by its serving session; sleeping wakes on a visit, but archiving or ending that
session takes the App offline until restored. No service worker is installed.

Visual tokens adapt the blue palette and compact controls in
`spectrum-myaccount-web/src/styles/kite.css`, without borrowing its logo or
adding external font/CDN dependencies.
