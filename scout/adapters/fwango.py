"""Read a local English Fwango event header and grouped Teams panel copy."""
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
import re


@dataclass(frozen=True)
class Registration:
    source_line: int
    team_name: str
    player_text: str
    pair_candidate: tuple[str, str] | None
    issue: str | None


@dataclass(frozen=True)
class Division:
    name: str
    listed_count: int
    entries: tuple[Registration, ...]


@dataclass(frozen=True)
class Tournament:
    event_id: str
    source_url: str
    observed_on: str
    snapshot_id: str
    name: str
    event_date: str
    time_label: str
    venue: str
    registration_status: str
    divisions: tuple[Division, ...]


def _registration(line, team, text):
    # The public list can abbreviate a squad or show only a single registrant.
    # Never invent a teammate or split a team name that contains "and".
    if re.search(r"\band \d+ more$", text, re.I):
        return Registration(line, team, text, None, "abbreviated")
    if re.search(r"\b(?:TBD|TBA)\b", text, re.I):
        return Registration(line, team, text, None, "placeholder")
    parts = [part.strip() for part in text.split(" and ")]
    if len(parts) != 2 or not all(parts) or ',' in text or parts[0].casefold() == parts[1].casefold():
        return Registration(line, team, text, None, "unclear_pair")
    return Registration(line, team, text, (parts[0], parts[1]), None)


def read_tournament(path, url: str, observed_on: date) -> Tournament:
    match = re.fullmatch(r"https://fwango\.io/([A-Za-z0-9_-]+)/?", url)
    if not match:
        raise ValueError("Expected https://fwango.io/<event> without query or fragment")
    slug = match[1]
    raw = Path(path).read_bytes()
    lines = raw.decode('utf-8-sig').splitlines()
    lines = [s.strip() for s in lines]
    if len(lines) < 10 or lines[0] != "Roundnet" or lines[3] != "Registrations" or (
            lines[8:10] != ["Teams", "Group by division"]):
        raise ValueError("Expected Fwango Roundnet header and grouped Teams copy")
    if not all(lines):
        raise ValueError("Blank line in tournament copy")
    count = re.fullmatch(r"(\d+) divisions?", lines[4])
    if not count or not int(count[1]):
        raise ValueError("Expected the displayed division count")
    day = re.sub(r"(?<=\d)(st|nd|rd|th)(?=,)", "", lines[2])
    event_date = datetime.strptime(day, "%B %d, %Y").date()
    divisions = []
    seen = set()
    i = 10
    while i < len(lines):
        label = lines[i]
        size = re.fullmatch(r"\((\d+)\)", lines[i+1]) if i+1 < len(lines) else None
        if not size or label.casefold() in seen:
            raise ValueError(f"Line {i+1}: expected a distinct division and (count)")
        seen.add(label.casefold())
        i += 2
        entries = []
        for _ in range(int(size[1])):
            if i+1 >= len(lines) or re.fullmatch(r"\(\d+\)", lines[i+1]):
                raise ValueError(f"Line {i+1}: incomplete Teams copy for {label}")
            entries.append(_registration(i+1, lines[i], lines[i+1]))
            i += 2
        divisions.append(Division(label, int(size[1]), tuple(entries)))
    if len(divisions) != int(count[1]):
        raise ValueError(f"Expected {count[1]} divisions, found {len(divisions)}")
    canonical = f"https://fwango.io/{slug}"
    digest = sha256(f"{canonical}\n{observed_on}\n".encode() + raw).hexdigest()
    return Tournament(slug, canonical, observed_on.isoformat(), digest, lines[1],
                      event_date.isoformat(), lines[6], lines[7], lines[5], tuple(divisions))
