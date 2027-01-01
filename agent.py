import os
import time
from datetime import datetime, timezone, timedelta
import requests
from schema import UpcomingMatch, FixtureList

COMPETITIONS = ["CL", "PL", "BL1"]
EAT = timezone(timedelta(hours=3))


def map_status(api_status: str) -> str:
    if api_status in ("IN_PLAY", "PAUSED"):
        return "live"
    if api_status == "FINISHED":
        return "finished"
    return "scheduled"


def to_eat_string(utc_iso: str) -> str:
    dt_utc = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
    return dt_utc.astimezone(EAT).strftime("%Y-%m-%d %H:%M EAT")


def respectful_get(url: str, headers: dict, params: dict) -> dict:
    clean_headers = {
        k: v.strip() if isinstance(v, str) else v
        for k, v in headers.items()
    }
    res = requests.get(url, headers=clean_headers, params=params, timeout=20)
    res.raise_for_status()

    # Auto-throttle using football-data.org response headers
    remaining = res.headers.get("X-Requests-Available-Minute")
    reset_secs = res.headers.get("X-RequestCounter-Reset")
    if remaining is not None and int(remaining) == 0:
        wait_time = int(reset_secs) + 1 if reset_secs is not None else 60
        print(f"Rate limit reached. Waiting {wait_time}s...")
        time.sleep(wait_time)

    return res.json()


def fetch_fixtures() -> list[UpcomingMatch]:
    api_key = os.environ.get("FOOTBALL_DATA_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("FOOTBALL_DATA_API_KEY is missing or empty.")

    headers = {"X-Auth-Token": api_key}

    today = datetime.now(EAT).date()
    # dateTo is exclusive in v4, so +8 days covers the next full 7 days
    end_date = today + timedelta(days=8)
    params = {
        "dateFrom": today.isoformat(),
        "dateTo": end_date.isoformat(),
    }

    matches: list[UpcomingMatch] = []
    for code in COMPETITIONS:
        url = f"https://api.football-data.org/v4/competitions/{code}/matches"
        data = respectful_get(url, headers, params)

        for m in data.get("matches", []):
            ft = m.get("score", {}).get("fullTime", {})
            score = (
                f"{ft['home']}-{ft['away']}"
                if ft.get("home") is not None and ft.get("away") is not None
                else None
            )

            matches.append(
                UpcomingMatch(
                    home_team=m["homeTeam"]["name"],
                    away_team=m["awayTeam"]["name"],
                    competition=m["competition"]["name"],
                    kickoff_eat=to_eat_string(m["utcDate"]),
                    status=map_status(m.get("status", "SCHEDULED")),
                    score=score,
                    venue=m.get("venue"),
                )
            )

    matches.sort(key=lambda x: x.kickoff_eat)
    return matches


def main():
    output_file = "matches.json"
    matches = fetch_fixtures()

    if not matches:
        print("No matches returned for this window. Keeping existing matches.json.")
        return

    now_eat = datetime.now(EAT).strftime("%Y-%m-%d %H:%M EAT")
    fixture_list = FixtureList(last_updated_eat=now_eat, matches=matches)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(fixture_list.model_dump_json(indent=2))

    print(f"Saved {len(matches)} matches to {output_file}.")


if __name__ == "__main__":
    main()
