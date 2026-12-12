#!/usr/bin/env python3
"""
Svenska målskyttar. Lägg i samma mapp som update_matches.py och players.json.
MODE=daglig : uppdaterar spelarnas klubbar och klubbarnas matcher (state.json)
MODE=live   : läser mål från matcher som startat (goals.json)
"""
import json, os, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from update_matches import get, next_data, player_data, team_fixtures

HERE = Path(__file__).parent


def load(name, default):
    f = HERE / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default


def save(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def daily(players, state, now):
    for p in players:
        d = player_data(p["id"])
        team = (d or {}).get("primaryTeam") or {}
        if team.get("teamId"):
            state["players"][p["id"]] = {"team": team.get("teamName"), "teamId": team["teamId"]}
        else:
            print(f'VARNING: ingen klubb för {p["name"]}, behåller tidigare uppgift')
        time.sleep(1)
    ids = {p["id"] for p in players}
    teams = {v["teamId"] for k, v in state["players"].items() if k in ids}
    for tid in teams:
        for f in team_fixtures(tid):
            st = f.get("status") or {}
            mid = str(f.get("id"))
            if st.get("cancelled") or not now - timedelta(days=3) <= when(st["utcTime"]) <= now + timedelta(days=3):
                continue
            m = state["matches"].setdefault(mid, {"done": False})
            tour = f.get("tournament") or {}
            m.update(kickoff=st["utcTime"], url=f.get("pageUrl") or f"/match/{mid}",
                     home=(f.get("home") or {}).get("name"), away=(f.get("away") or {}).get("name"),
                     league=tour.get("name") or f.get("leagueName") or "")
    state["matches"] = {k: m for k, m in state["matches"].items()
                        if when(m["kickoff"]) >= now - timedelta(days=3)}


def live(players, state, goals, now):
    names = {p["id"]: p["name"] for p in players}
    for mid, m in state["matches"].items():
        if m["done"] or when(m["kickoff"]) > now:
            continue
        try:
            page = next_data(get("https://www.fotmob.com" + m["url"]))["props"]["pageProps"]
            if str(page["general"]["matchId"]) != mid:
                print(f"VARNING: fel match på sidan för {mid}")
                continue
            events = page["content"]["matchFacts"]["events"]["events"]
            finished = bool(page["header"]["status"].get("finished"))
        except Exception as e:
            print(f'VARNING: kunde inte läsa {m["home"]} - {m["away"]}: {e!r}')
            continue
        found = []
        for e in events:
            pid = str((e.get("player") or {}).get("id") or e.get("playerId"))
            if (e.get("type") != "Goal" or pid not in names
                    or e.get("ownGoal") or e.get("isPenaltyShootoutEvent")):
                continue
            found.append({"matchId": mid, "playerId": pid, "player": names[pid],
                          "minute": e.get("time"), "date": m["kickoff"], "home": m["home"],
                          "away": m["away"], "league": m["league"],
                          "team": state["players"].get(pid, {}).get("team")})
        # Ersätt matchens mål, så att bortdömda mål (VAR) försvinner
        goals[:] = [g for g in goals if g["matchId"] != mid] + found
        m["done"] = finished
        time.sleep(0.7)
    goals.sort(key=lambda g: (g["date"], g["minute"] or 0), reverse=True)


def main():
    players = load("players.json", [])
    state = load("state.json", {"players": {}, "matches": {}})
    goals = load("goals.json", [])
    now = datetime.now(timezone.utc)
    if os.environ.get("MODE") == "daglig":
        daily(players, state, now)
    else:
        live(players, state, goals, now)
    save("state.json", state)
    save("goals.json", goals)


if __name__ == "__main__":
    main()
