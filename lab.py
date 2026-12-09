"""Measure the resilience of a fictional incident contact graph without contacting anyone."""
import argparse
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CLOCK = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")


def minute(text):
    match = CLOCK.fullmatch(text)
    if not match:
        raise ValueError("shift times must use HH:MM")
    return int(match[1])*60+int(match[2])


def instant(value):
    time = datetime.fromisoformat(value)
    if time.tzinfo is None or time.second or time.microsecond:
        raise ValueError("analysis times require explicit offset and minute precision")
    return time.astimezone(timezone.utc)


def settings(doc):
    if set(doc) != {"entrypoints","contacts","quorum"}:
        raise ValueError("unexpected graph schema")
    contacts, quorum, starts = (doc[k] for k in ("contacts","quorum","entrypoints"))
    if not contacts or not quorum or not starts or len(contacts)>100:
        raise ValueError("graph needs entrypoints, 1–100 contacts, and quorum")
    if not isinstance(starts,list) or len(set(starts))!=len(starts) or set(starts)-contacts.keys():
        raise ValueError("invalid entrypoints")
    if not isinstance(quorum,dict) or any(type(v) is not int or not 1 <= v <= 100 for v in quorum.values()):
        raise ValueError("quorum counts must be positive integers")
    parsed = {}
    for name,row in contacts.items():
        if set(row)!={"role","team","zone","days","start","end","next"} or not all(isinstance(row[k],str) and row[k] for k in ("role","team","zone")):
            raise ValueError(f"invalid contact: {name}")
        if not isinstance(row["days"],list) or not row["days"] or any(type(d) is not int or d not in range(7) for d in row["days"]):
            raise ValueError(f"invalid weekdays: {name}")
        if not isinstance(row["next"],list) or set(row["next"])-contacts.keys():
            raise ValueError(f"unknown forwarding target: {name}")
        begin,end = minute(row["start"]),minute(row["end"])
        if begin==end:
            raise ValueError("zero-length or ambiguous all-day shift")
        parsed[name]=(row, ZoneInfo(row["zone"]), begin,end)
    return starts,parsed,quorum


def staffed(dep, when):
    row,zone,begin,end = dep
    local=when.astimezone(zone)
    m=local.hour*60+local.minute
    day=local.weekday()
    if begin<end:
        return day in row["days"] and begin<=m<end
    return (day in row["days"] and m>=begin) or ((day-1)%7 in row["days"] and m<end)


def lookup(settings,when,teams,roles,disabled=()):
    starts, contacts, quorum = settings
    q = deque((s,[s]) for s in sorted(starts))
    known, reached, reasons, tallies = set(),{},Counter(),Counter()
    while q:
        name,path=q.popleft()
        if name in known:
            continue
        known.add(name)
        row,*_=contacts[name]
        if name in disabled or row["team"] in teams or row["role"] in roles:
            reasons["unavailable"]+=1
            continue
        if not staffed(contacts[name],when):
            reasons["off_shift"]+=1
            continue
        reached[name]={"role":row["role"],"path":path}
        tallies[row["role"]]+=1
        q.extend((x,path+[x]) for x in sorted(row["next"]) if x not in known)
    gaps = {r:n-tallies[r] for r,n in sorted(quorum.items()) if tallies[r]<n}
    return {"at_utc":when.isoformat(),"missing_quorum":gaps,"reached":reached,
            "blocked_counts":dict(sorted(reasons.items()))}


def scan(config,start,end,step,outages):
    if start>=end or end-start>timedelta(days=7) or step<1:
        raise ValueError("use a nonempty interval up to seven days and a positive step")
    results=[]
    for label,teams,roles in outages:
        now, sample_count, gaps, first = start,0,0,None
        while now<end:
            result=lookup(config,now,teams,roles)
            sample_count+=1
            if result["missing_quorum"]:
                gaps+=1
                if first is None:
                    first=result
            now+=timedelta(minutes=step)
        results.append({"scenario":label,"samples":sample_count,"gap_samples":gaps,
                        "first_counterexample":first})
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("graph",type=Path); p.add_argument("--from",dest="start",required=True)
    p.add_argument("--until",required=True); p.add_argument("--step",type=int,default=1)
    p.add_argument("--without-team",action="append",default=[])
    p.add_argument("--without-role",action="append",default=[])
    p.add_argument("--single-team-loss",action="store_true")
    p.add_argument("--gate",action="store_true")
    a=p.parse_args()
    try:
        cfg=settings(json.loads(a.graph.read_text(encoding="utf-8")))
        teams={d[0]["team"] for d in cfg[1].values()}
        roles={d[0]["role"] for d in cfg[1].values()}
        if set(a.without_team)-teams or set(a.without_role)-roles:
            raise ValueError("unknown team or role outage")
        scenarios=[("baseline",set(),set())]
        if a.without_team or a.without_role:
            scenarios.append(("configured_outage",set(a.without_team),set(a.without_role)))
        if a.single_team_loss:
            if len(teams)>20:
                raise ValueError("single team sweep capped at 20 teams")
            scenarios.extend((f"loss:{t}",{t},set()) for t in sorted(teams))
        start,end=instant(a.start),instant(a.until)
        if end-start>timedelta(days=2) and a.step < 5 and len(scenarios)>4:
            raise ValueError("large scenario sweeps need steps of at least five minutes")
        results=scan(cfg,start,end,a.step,scenarios)
        print(json.dumps({"step_minutes":a.step,"scenarios":results},indent=2,sort_keys=True))
        return 1 if a.gate and any(x["gap_samples"] for x in results) else 0
    except (ValueError,TypeError,KeyError,AttributeError,OSError,ZoneInfoNotFoundError,OverflowError,RecursionError) as exc:
        print(f"Contact exercise error: {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
