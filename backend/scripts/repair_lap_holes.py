"""Repair missing lap rows in laps.json against Jolpica lap timing.

OpenF1 sometimes drops one lap for a group of cars and files the next
lap's duration and sectors under the lap before (Qatar 2026: COL, HAM,
HAD, LEC, BOR, BEA, LAW, HUL have no lap 22 and their "lap 21" row holds
the lap 22 time; Mexico 2026: nine cars, laps 4/5). The gap charts then
run a lap short for those cars from the hole on.

For a driver missing lap n between two laps we have:
- shifted: row n-1 holds Jolpica's lap n time. The row moves to lap n
  (its sectors and speeds belong to lap n) and lap n-1 gets Jolpica's
  time with no sectors.
- plain hole: lap n is added with Jolpica's time.
Rows written from Jolpica alone carry is_accurate=false, so the site's
pace medians do not change. Compound, tyre age and track status come
from the neighbouring laps; a hole across a pit stop or a status change
is reported and left alone.

Usage (from the repo root):
    python3 -m backend.scripts.repair_lap_holes --race 2026-qatar          # dry run
    python3 -m backend.scripts.repair_lap_holes --race 2026-qatar --apply
"""

import argparse
import json
import os
import time

from backend.scripts.fetch_results import BASE, DATA_DIR, get, round_for_date

TOLERANCE_S = 0.002


def _seconds(text: str) -> float:
    minutes, secs = text.split(":")
    return round(int(minutes) * 60 + float(secs), 3)


def _jolpica_laps(year: str, rnd: str, driver_id: str) -> dict[int, tuple[float, int]]:
    """lap -> (time_s, position) for one driver."""
    data = get(f"{BASE}/{year}/{rnd}/drivers/{driver_id}/laps.json?limit=200")
    races = data["MRData"]["RaceTable"]["Races"]
    if not races:
        return {}
    return {
        int(lap["number"]): (_seconds(lap["Timings"][0]["time"]), int(lap["Timings"][0]["position"]))
        for lap in races[0]["Laps"]
    }


def _blank_timing(row: dict) -> None:
    for key in ("s1", "s2", "s3", "speed_i1", "speed_i2", "speed_fl", "speed_st"):
        if key in row:
            row[key] = None
    row["is_personal_best"] = False
    row["is_accurate"] = False


def _holes(rows: list[dict]) -> list[int]:
    have = {r["lap"] for r in rows}
    return [n for n in range(2, max(have, default=0)) if n not in have and n - 1 in have and n + 1 in have]


def _same(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) <= TOLERANCE_S


def repair_driver(code: str, rows: list[dict], jol: dict[int, tuple[float, int]]) -> list[str]:
    """Fill this driver's holes in place. Returns one note per lap handled."""
    notes = []
    for n in _holes(rows):
        by_lap = {r["lap"]: r for r in rows}
        before, after = by_lap[n - 1], by_lap[n + 1]
        if n not in jol or n - 1 not in jol:
            notes.append(f"{code} L{n}: no Jolpica time, left alone")
            continue
        if before.get("compound") != after.get("compound") or before.get("tire_age") is None \
                or after.get("tire_age") != before["tire_age"] + 2:
            notes.append(f"{code} L{n}: hole across a tyre change, left alone")
            continue
        if before.get("track_status") != after.get("track_status"):
            notes.append(f"{code} L{n}: track status changes across the hole, left alone")
            continue

        new = dict(before)
        new["lap"] = n
        new["tire_age"] = before["tire_age"] + 1
        new["position"] = jol[n][1]
        if _same(before.get("time_s"), jol[n][0]) and not _same(before.get("time_s"), jol[n - 1][0]):
            # The row before is lap n's data: move it, give n-1 its own time
            before["time_s"] = jol[n - 1][0]
            before["position"] = jol[n - 1][1]
            _blank_timing(before)
            notes.append(f"{code} L{n}: shifted (L{n - 1} {before['time_s']}, L{n} {new['time_s']})")
        else:
            new["time_s"] = jol[n][0]
            _blank_timing(new)
            notes.append(f"{code} L{n}: added {new['time_s']}")
        rows.append(new)
        rows.sort(key=lambda r: r["lap"])
    return notes


def check_driver(code: str, rows: list[dict], jol: dict[int, tuple[float, int]]) -> list[str]:
    """Laps after lap 1 whose time disagrees with Jolpica (lap 1 is timed differently)."""
    bad = []
    for r in rows:
        n, t = r["lap"], r.get("time_s")
        if n > 1 and t is not None and n in jol and not _same(t, jol[n][0]):
            bad.append(f"{code} L{n}: ours {t} vs Jolpica {jol[n][0]}")
    return bad


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--race", required=True)
    ap.add_argument("--apply", action="store_true", help="write laps.json (default: dry run)")
    args = ap.parse_args()

    race_dir = DATA_DIR / args.race
    info = json.loads((race_dir / "race_info.json").read_text())
    year = info["date"][:4]
    rnd = round_for_date(year, info["date"])
    if not rnd:
        raise SystemExit(f"no Jolpica round on {info['date']}")

    path = race_dir / "laps.json"
    data = json.loads(path.read_text())
    laps = data["laps"]
    holed = [code for code, rows in laps.items() if _holes(rows)]
    if not holed:
        print(f"{args.race}: no holes")
        return

    drivers = get(f"{BASE}/{year}/{rnd}/drivers.json?limit=100")["MRData"]["DriverTable"]["Drivers"]
    driver_ids = {d["code"]: d["driverId"] for d in drivers}

    notes, mismatches = [], []
    for code in holed:
        if code not in driver_ids:
            notes.append(f"{code}: not in Jolpica's entry list, left alone")
            continue
        jol = _jolpica_laps(year, rnd, driver_ids[code])
        notes += repair_driver(code, laps[code], jol)
        mismatches += check_driver(code, laps[code], jol)
        time.sleep(1.2)  # Jolpica rate limit

    print("\n".join(notes))
    if mismatches:
        print("still disagreeing with Jolpica:\n  " + "\n  ".join(mismatches))
    if not args.apply:
        print("dry run: pass --apply to write")
        return
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)
    os.chmod(path, 0o644)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
