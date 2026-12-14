#!/usr/bin/env python3
"""
Svenska målskyttar. Lägg i samma mapp som update_matches.py och players.json.
MODE=daglig : klubbar, matcher och säsongsstatistik (state.json)
MODE=live   : mål, resultat och xG från matcher som startat (goals.json)
"""
import json, os, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from update_matches import get, next_data, player_data, team_fixtures

HERE = Path(__file__).parent
COUNTRIES = dict(ENG="England", SCO="Skottland", ITA="Italien", ESP="Spanien", GER="Tyskland",
    FRA="Frankrike", NED="Nederländerna", BEL="Belgien", AUT="Österrike", SUI="Schweiz",
    DEN="Danmark", NOR="Norge", FIN="Finland", ISL="Island", POL="Polen", CZE="Tjeckien",
    SVK="Slovakien", GRE="Grekland", CYP="Cypern", TUR="Turkiet", POR="Portugal", USA="USA",
    CAN="Kanada", AUS="Australien", KSA="Saudiarabien", SWE="Sverige", INT="Europa/internationellt")


def load(name, default):
    f = HERE / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default


def save(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def items(node):
    """Går igenom alla objekt i en nästlad struktur."""
    if isinstance(node, dict):
        yield node
        node = list(node.values())
    if isinstance(node, list):
        for v in node:
            yield from items(v)


def stat(node, *names):
    for d in items(node):
        labels = {str(d.get(k, "")).lower() for k in ("localizedTitleId", "title", "key")}
        if labels & set(names):
            v = d.get("value", d.get("statValue"))
            if v is None and isinstance(d.get("stat"), dict):
                v = d["stat"].get("value")
            if v is not None:
                return v
    return None


XG = ("expected_goals", "expected goals (xg)", "förväntade mål (xg)", "xg")


def season_total(data):
    """Mål i alla klubbturneringar 26/27 (kalenderårsligor: 2026)."""
    senior = (((data.get("careerHistory") or {}).get("careerItems") or {}).get("senior") or {})
    entries = senior.get("seasonEntries") or []
    for season in ("2026/2027", "2026"):
        hits = [e for e in entries if e.get("seasonName") == season]
        if hits:
            return sum(int(e.get("goals") or 0) for e in hits)
    print(f'  VARNING: säsongens mål saknas för {data.get("name")}')
    return None


def season_stats(data):
    main = data.get("mainLeague") or {}
    first = data.get("firstSeasonStats") or {}
    s = {"total": season_total(data), "league": main.get("leagueName"), "season": main.get("season"),
         "matches": stat(main, "matches_uppercase", "matches", "matcher"),
         "goals": stat(main, "goals", "mål"),
         "xg": stat(main, *XG) or stat(first, *XG)}
    if None in (s["matches"], s["goals"], s["xg"]):
        print(f'  VARNING: statistik saknas för {data.get("name")}: {s}')
    return s


def daily(players, state, now):
    for p in players:
        d = player_data(p["id"])
        team = (d or {}).get("primaryTeam") or {}
        if team.get("teamId"):
            state["players"][p["id"]] = {"team": team.get("teamName"), "teamId": team["teamId"]}
            state["stats"][p["id"]] = season_stats(d)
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
    # Mål som sparats utan resultat (äldre versionen) läses om
    for g in goals:
        if "score" not in g:
            m = state["matches"].setdefault(g["matchId"], {
                "url": f'/match/{g["matchId"]}', "kickoff": g["date"], "home": g["home"],
                "away": g["away"], "league": g["league"]})
            m["done"] = False
    scorers = set()
    for mid, m in state["matches"].items():
        if m["done"] or when(m["kickoff"]) > now:
            continue
        try:
            page = next_data(get("https://www.fotmob.com" + m["url"]))["props"]["pageProps"]
            if str(page["general"]["matchId"]) != mid:
                print(f"VARNING: fel match på sidan för {mid}")
                continue
            events = page["content"]["matchFacts"]["events"]["events"]
            status = page["header"]["status"]
            finished = bool(status.get("finished"))
        except Exception as e:
            print(f'VARNING: kunde inte läsa {m["home"]} - {m["away"]}: {e!r}')
            continue
        code = page["general"].get("countryCode")
        stats = (page["content"].get("playerStats") or {})
        found = []
        for e in events:
            pid = str((e.get("player") or {}).get("id") or e.get("playerId"))
            if (e.get("type") != "Goal" or pid not in names
                    or e.get("ownGoal") or e.get("isPenaltyShootoutEvent")):
                continue
            found.append({"matchId": mid, "playerId": pid, "player": names[pid],
                          "minute": e.get("time"), "added": e.get("overloadTime"),
                          "date": m["kickoff"], "home": m["home"], "away": m["away"],
                          "score": str(status.get("scoreStr") or "").replace(" - ", "–"),
                          "xg": stat(stats.get(pid), *XG), "league": m["league"],
                          "country": COUNTRIES.get(code, code),
                          "team": state["players"].get(pid, {}).get("team")})
            if finished:
                scorers.add(pid)
        # Ersätt matchens mål, så att bortdömda mål (VAR) försvinner
        goals[:] = [g for g in goals if g["matchId"] != mid] + found
        m["done"] = finished
        time.sleep(0.7)
    for pid in scorers:
        d = player_data(pid)
        if d:
            state["stats"][pid] = season_stats(d)
    goals.sort(key=lambda g: (g["date"], g["minute"] or 0), reverse=True)


def main():
    players = load("players.json", [])
    state = load("state.json", {"players": {}, "matches": {}})
    state.setdefault("stats", {})
    goals = load("goals.json", [])
    now = datetime.now(timezone.utc)
    if os.environ.get("MODE") == "daglig":
        daily(players, state, now)
    else:
        live(players, state, goals, now)
    ids = {p["id"] for p in players}
    goals[:] = [g for g in goals if g["playerId"] in ids]
    save("state.json", state)
    save("goals.json", goals)


if __name__ == "__main__":
    main()
