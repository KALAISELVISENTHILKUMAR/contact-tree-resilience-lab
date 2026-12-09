# Contact Tree Resilience Lab

Offline rehearsal of a fictional on-call contact graph. Verify that a reachable
coordinator and responder are on shift and evaluate counterexamples when a team
or role is unavailable. Python 3.11+ and OS timezone data. No network,
credentials, real contact details, paging, messages or notifications.

```sh
python lab.py roster.json --from 2026-12-08T11:29Z --until 2026-12-08T11:32Z --gate
python lab.py roster.json --from 2026-12-08T11:29Z --until 2026-12-08T11:32Z --without-team green --gate
python -m unittest -v
```

Baseline is healthy across the 11:30 UTC / 17:00 IST handover. Removing green
creates the first quorum failure exactly at 11:30 UTC. Exit 1 denotes a failed
gate, and exit 2 invalid input. Add `--single-team-loss` to sweep independent
single-team outages or use multiple `--without-team` and `--without-role`
arguments to create a single combined outage.

Each available contact can forward to other contacts in the graph. Unavailable
or off-shift contacts stop forwarding; breadth-first traversal records shortest
available paths and terminates even if the graph has cycles. Shift windows are
half-open, expressed in IANA-local wall time; an overnight window is assigned to
the weekday where it starts (0=Monday). Evaluation walks UTC instants, avoiding
ambiguous input times at DST transitions. A sample reports missing role counts
and paths to reached contacts. Long scans may use coarser sampling and can miss
gaps between samples. Roles and schedules are fictional data, not authenticated
people or actual incident policy.

AI-assisted portfolio starter verified locally on included fixtures, not deployed.

## Local quorum desk

Run `python3 quorum_console.py roster.json` and type a JSON line with one UTC minute and fictional team and role exclusions. For example:

```sh
printf '%s\n' '{"at":"2026-12-08T11:30Z","without_teams":[],"without_roles":[]}' |
  python3 quorum_console.py roster.json
```

The handover has quorum, but the night-controller is a single point of failure for both roles because also forwarding to the responder. The console enumerates individual losses of reached contacts, reporting quorum consequences. If baseline already fails, the report contains its gap rather than attributing it to additional failures. This is per-request analysis, not notification or a resilient-path guarantee under concurrent loss. The roster is fixed until restart; at most 50 fictional identifiers and 8192 characters per request. Replies are immediate for a complete line while the process remains open, and malformed lines return a local error without ending the session. Never put personal contacts in the roster.
