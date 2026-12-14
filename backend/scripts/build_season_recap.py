"""Build the season recap file (data/season-<year>.json) from imported race data.

Everything here is computed from files the race pages already serve, so the
recap never disagrees with a race page:
  results.json      official classification (Jolpica): winners, margins, grid
  qualifying.json   pole = qualifying P1 (not the grid, which carries penalties)
  laps.json         laps led (position == 1) and median race pace, using the
                    same filter as SummarizedPace.svelte
  race_control.json safety car / VSC periods, red flags
  weather.json      wet races
  story.json        one-line headline per race
  standings.json    final points (includes sprints, which results.json lacks)

Usage:
  python3 -m backend.scripts.build_season_recap --year 2026
"""

import argparse
import json
import os
import re
import statistics
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))

# Jolpica constructor names -> the names standings.json / laps.json use
TEAM_ALIASES = {
    "Red Bull": "Red Bull Racing",
    "RB F1 Team": "Racing Bulls",
    "Alpine F1 Team": "Alpine",
    "Cadillac F1 Team": "Cadillac",
    "Sauber": "Audi",
}


def _team(name: str) -> str:
    return TEAM_ALIASES.get(name, name)


def _load(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _count_periods(laps: list[int]) -> int:
    """Same grouping as routers/races.py so counts match the race cards."""
    periods, prev = 0, None
    for lap in sorted(laps):
        if prev is None or lap > prev + 2:
            periods += 1
        prev = lap
    return periods


def _first_sentence(text: str) -> str:
    if not text:
        return ""
    m = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    return (m.group(1) if m else text).strip()


def _median_pace(laps: list[dict]) -> float | None:
    vals = [
        lap["time_s"] for lap in laps
        if lap.get("time_s") is not None and lap.get("is_accurate") is not False and lap.get("lap", 0) > 1
    ]
    return statistics.median(vals) if len(vals) >= 10 else None


def _is_classified_finish(status: str) -> bool:
    return status == "Finished" or status.startswith("+") or "Lap" in status


def build(year: int) -> dict:
    races = sorted(
        (r for r in _load(DATA_DIR / "races.json") if str(r["id"]).startswith(f"{year}-")),
        key=lambda r: r["date"],
    )
    calendar = {c["date"]: c for c in _load(DATA_DIR / "calendar.json")}
    standings = _load(DATA_DIR / "standings.json")

    race_rows = []
    finishes = defaultdict(dict)        # code -> round -> cell
    team_of = {}                        # code -> last team seen
    laps_led = Counter()
    poles = Counter()
    podiums = Counter()
    wins = Counter()
    dnfs = Counter()
    starts = Counter()
    gained = []                         # (gain, code, race_id, grid, pos)
    team_pace = defaultdict(dict)       # team -> round -> gap %
    pairs = defaultdict(lambda: defaultdict(dict))  # team -> round -> code -> (quali, race)
    margins = []

    for idx, r in enumerate(races, start=1):
        rid = r["id"]
        d = DATA_DIR / rid
        cal = calendar.get(r["date"], {})
        rnd = cal.get("round", idx)
        results = _load(d / "results.json")
        quali = _load(d / "qualifying.json")
        laps = _load(d / "laps.json")
        rc = _load(d / "race_control.json")
        try:
            story = _load(d / "story.json")
        except FileNotFoundError:
            story = {}
        try:
            samples = _load(d / "weather.json").get("samples", [])
        except FileNotFoundError:
            samples = []

        q_sorted = sorted(
            (q for q in quali["drivers"] if isinstance(q.get("position"), int)),
            key=lambda q: q["position"],
        )
        pole = q_sorted[0]["driver"] if q_sorted else None
        if pole:
            poles[pole] += 1
        q_pos = {q["driver"]: q["position"] for q in q_sorted}

        res = results["results"]
        for x in res:
            x["team"] = _team(x["team"])
        winner = next(x for x in res if x["position"] == 1)
        for x in res:
            code = x["driver"]
            if not code:
                continue
            team_of[code] = x["team"]
            pos, status = x["position"], x.get("status", "")
            if status == "Did not start":
                finishes[code][rnd] = {"p": pos, "c": False, "g": None, "dns": True}
                continue
            starts[code] += 1
            classified = _is_classified_finish(status)
            finishes[code][rnd] = {"p": pos, "c": classified, "g": x.get("grid")}
            if pos == 1:
                wins[code] += 1
            if pos <= 3:
                podiums[code] += 1
            if not classified:
                dnfs[code] += 1
            grid = x.get("grid") or 0
            if classified and grid > 0:
                gained.append((grid - pos, code, rid, grid, pos))
            pairs[x["team"]][rnd][code] = (q_pos.get(code), pos)

        # laps led, from the timing feed's running order
        for code, ls in laps["laps"].items():
            laps_led[code] += sum(1 for lap in ls if lap.get("position") == 1)

        # team median pace: each team's quicker car vs the quickest team
        best = {}
        for code, ls in laps["laps"].items():
            m = _median_pace(ls)
            team = laps["teams"].get(code)
            if m is not None and team and (team not in best or m < best[team]):
                best[team] = m
        if best:
            ref = min(best.values())
            for team, m in best.items():
                team_pace[team][rnd] = round((m - ref) / ref * 100, 3)

        red_flags = sum(1 for m in rc.get("messages", []) if m["message"].startswith("RED FLAG"))
        margin = results.get("winner_margin_s")
        if margin is not None:
            margins.append((margin, rid, winner["driver"], results.get("runner_up")))

        race_rows.append({
            "round": rnd,
            "id": rid,
            "name": r["name"],
            "code": cal.get("code", rid.split("-", 1)[1][:3].upper()),
            "date": r["date"],
            "circuit": r.get("circuit"),
            "winner": winner["driver"],
            "winner_team": winner["team"],
            "winner_grid": winner.get("grid"),
            "runner_up": results.get("runner_up"),
            "margin_s": margin,
            "pole": pole,
            "sc": _count_periods(rc.get("sc_laps", [])),
            "vsc": _count_periods(rc.get("vsc_laps", [])),
            "red_flags": red_flags,
            "wet": any(s.get("rainfall") for s in samples),
            "headline_en": _first_sentence(story.get("story_en", "")),
            "headline_tr": _first_sentence(story.get("story_tr", "")),
        })

    # final table order comes from the championship, which includes sprints
    order = [d["code"] for d in standings["drivers"] if d["code"] in finishes]
    order += sorted(c for c in finishes if c not in order)

    drivers = []
    st_by_code = {d["code"]: d for d in standings["drivers"]}
    for code in order:
        cells = finishes[code]
        classified = [c["p"] for c in cells.values() if c["c"]]
        grids = [c["g"] for c in cells.values() if c.get("g")]
        st = st_by_code.get(code, {})
        drivers.append({
            "code": code,
            "name": st.get("name", code),
            "team": st.get("team", team_of.get(code)),
            "position": st.get("position"),
            "points": st.get("points", 0),
            "starts": starts[code],
            "wins": wins[code],
            "podiums": podiums[code],
            "poles": poles[code],
            "laps_led": laps_led[code],
            "dnfs": dnfs[code],
            "best": min((c["p"] for c in cells.values() if not c.get("dns")), default=None),
            "avg_finish": round(statistics.mean(classified), 1) if classified else None,
            "avg_grid": round(statistics.mean(grids), 1) if grids else None,
        })

    # teammate head-to-heads: the two cars a team ran most often, races both started
    h2h = []
    for team, by_round in pairs.items():
        cnt = Counter(code for codes in by_round.values() for code in codes)
        if len(cnt) < 2:
            continue
        a, b = [c for c, _ in cnt.most_common(2)]
        qa = qb = ra = rb = 0
        shared = 0
        for codes in by_round.values():
            if a in codes and b in codes:
                shared += 1
                (aq, ar), (bq, br) = codes[a], codes[b]
                if aq is not None and bq is not None:
                    qa += aq < bq
                    qb += bq < aq
                ra += ar < br
                rb += br < ar
        # leader of the pair first
        if (st_by_code.get(b, {}).get("points", 0) > st_by_code.get(a, {}).get("points", 0)):
            a, b, qa, qb, ra, rb = b, a, qb, qa, rb, ra
        h2h.append({
            "team": team, "a": a, "b": b, "races": shared,
            "quali": [qa, qb], "race": [ra, rb],
            "points": [st_by_code.get(a, {}).get("points", 0), st_by_code.get(b, {}).get("points", 0)],
        })
    cons_order = [c["name"] for c in standings.get("constructors", [])]
    h2h.sort(key=lambda x: cons_order.index(x["team"]) if x["team"] in cons_order else 99)

    team_avg = {
        t: round(statistics.mean(v.values()), 3) for t, v in team_pace.items() if v
    }
    pace_teams = sorted(team_avg, key=team_avg.get)

    # records
    records = {}
    if margins:
        big = max(margins)
        close = min(margins)
        records["biggest_margin"] = {"value": big[0], "race": big[1], "driver": big[2], "other": big[3]}
        records["closest_finish"] = {"value": close[0], "race": close[1], "driver": close[2], "other": close[3]}
    if gained:
        g = max(gained)
        records["most_gained"] = {"value": g[0], "driver": g[1], "race": g[2], "grid": g[3], "pos": g[4]}
    deep = [(r["winner_grid"], r["winner"], r["id"]) for r in race_rows if r.get("winner_grid")]
    if deep:
        w = max(deep)
        records["win_from_furthest"] = {"value": w[0], "driver": w[1], "race": w[2]}
    pole_wins = sum(1 for r in race_rows if r["pole"] == r["winner"])
    records["pole_conversion"] = {"value": pole_wins, "of": len(race_rows)}

    champion = drivers[0] if drivers else None
    runner = drivers[1] if len(drivers) > 1 else None

    return {
        "season": year,
        "rounds": len(race_rows),
        "rounds_scheduled": len(calendar),
        "final": standings.get("rounds_completed") == len(calendar) and len(race_rows) == len(calendar),
        "champion": champion,
        "champion_margin": (champion["points"] - runner["points"]) if champion and runner else None,
        "constructors": standings.get("constructors", []),
        "numbers": {
            "races": len(race_rows),
            "winners": len({r["winner"] for r in race_rows}),
            "winning_teams": len({r["winner_team"] for r in race_rows}),
            "pole_sitters": len({r["pole"] for r in race_rows if r["pole"]}),
            "sc_periods": sum(r["sc"] for r in race_rows),
            "vsc_periods": sum(r["vsc"] for r in race_rows),
            "red_flags": sum(r["red_flags"] for r in race_rows),
            "wet_races": sum(1 for r in race_rows if r["wet"]),
        },
        "races": race_rows,
        "drivers": drivers,
        "matrix": {code: finishes[code] for code in order},
        "teammates": h2h,
        "team_pace": {
            "teams": pace_teams,
            "avg": team_avg,
            "cells": {t: team_pace[t] for t in pace_teams},
        },
        "records": records,
        "progression": standings.get("progression", []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--year", type=int, required=True)
    args = parser.parse_args()
    recap = build(args.year)
    out = DATA_DIR / f"season-{args.year}.json"
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR, suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(recap, f, ensure_ascii=False, indent=1)
    os.replace(tmp, out)
    os.chmod(out, 0o644)  # backend runs as non-root against data/:ro
    n = recap["numbers"]
    print(f"wrote {out}: {recap['rounds']} races, {n['winners']} winners, final={recap['final']}")


if __name__ == "__main__":
    main()
