#!/usr/bin/env python3
"""Build the public Swisdom site from data/db.json.

data/db.json = {"events": [ {id, start, end?, time?, title, speakers, city, region,
                             org, type, url, source}, ... ],
                "visits": [ {id, name, affiliation, city, from, to, topics, contact}, ... ]}

Writes: index.html, events.json, swisdom.ics, llms.txt (all at the repo root).
Usage: python3 scripts/build.py   (run from the repo root)
"""
import json, html, datetime as dt
from zoneinfo import ZoneInfo

SITE = "https://swisdom-ch.github.io"
now = dt.datetime.now(ZoneInfo("Europe/Zurich"))
today = now.date().isoformat()
db = json.load(open("data/db.json", encoding="utf-8"))

def clean(e):
    keys = ["id", "start", "end", "time", "title", "speakers", "city", "region", "org", "type", "url", "source"]
    o = {k: (e.get(k) or "") for k in keys}
    if not o["url"].startswith("https://"):
        o["url"] = ""
    return o

events = sorted((clean(e) for e in db.get("events", []) if e.get("start")),
                key=lambda e: (e["start"], e["title"]))
upcoming = [e for e in events if (e["end"] or e["start"]) >= today]
visits = sorted((v for v in db.get("visits", []) if v.get("to", "") >= today),
                key=lambda v: v.get("from", ""))

# ---------- events.json ----------
json.dump({"name": "Swisdom", "description": "The Swiss academic philosophy calendar",
           "updated": now.isoformat(timespec="minutes"), "site": SITE,
           "ical": SITE + "/swisdom.ics", "events": upcoming,
           "visits": [{k: v.get(k, "") for k in ["name", "affiliation", "city", "from", "to", "topics", "contact"]} for v in visits]},
          open("events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- swisdom.ics ----------
def ie(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def fold(line):
    b = line.encode("utf-8"); out = []
    while len(b) > 75:
        cut = 75 if not out else 74
        while (b[cut] & 0xC0) == 0x80:  # don't split a UTF-8 character
            cut -= 1
        out.append(b[:cut].decode()); b = b[cut:]
    out.append(b.decode())
    return "\r\n ".join(out)

def nextday(s):
    return (dt.date.fromisoformat(s) + dt.timedelta(days=1)).strftime("%Y%m%d")

stamp = now.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Swisdom//Swiss academic philosophy calendar//EN",
     "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Swisdom", "X-WR-TIMEZONE:Europe/Zurich",
     "X-WR-CALDESC:Academic philosophy events in Switzerland and nearby", "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
     "X-PUBLISHED-TTL:PT12H"]
for e in upcoming:
    desc = "\n".join(x for x in [e["speakers"], ("Time: " + e["time"]) if e["time"] else "", e["org"], e["url"],
                                 "Source: " + e["source"] if e["source"] else ""] if x)
    L += ["BEGIN:VEVENT", f"UID:{e['id']}@swisdom-ch.github.io", f"DTSTAMP:{stamp}",
          f"DTSTART;VALUE=DATE:{e['start'].replace('-', '')}", f"DTEND;VALUE=DATE:{nextday(e['end'] or e['start'])}",
          f"SUMMARY:{ie(e['title'])}", f"LOCATION:{ie(e['city'])}", f"DESCRIPTION:{ie(desc)}"]
    if e["url"]:
        L.append(f"URL:{e['url']}")
    L.append("END:VEVENT")
L.append("END:VCALENDAR")
open("swisdom.ics", "w", encoding="utf-8", newline="").write("\r\n".join(fold(x) for x in L) + "\r\n")

# ---------- llms.txt ----------
def line(e):
    d = e["start"] + (f" to {e['end']}" if e["end"] and e["end"] != e["start"] else "")
    bits = [d, e["time"], e["type"], e["title"], e["speakers"], e["city"], e["org"], e["url"]]
    return "- " + " | ".join(b for b in bits if b)

T = ["# Swisdom", "", "> The Swiss academic philosophy calendar: conferences, workshops, research colloquia, talks and",
     "> summer schools in Switzerland and nearby (no cafés philo or public lectures). Updated every morning.", "",
     f"Updated: {now.strftime('%Y-%m-%d %H:%M')} (Europe/Zurich)", "",
     f"- Machine-readable data: {SITE}/events.json", f"- Calendar feed (iCal): {SITE}/swisdom.ics", "",
     "## Upcoming events", ""] + [line(e) for e in upcoming]
T += ["", "## Visiting researchers", ""]
T += [f"- {v.get('name')} ({v.get('affiliation')}), {v.get('city')}, {v.get('from')} to {v.get('to')}: {v.get('topics')}. Contact: {v.get('contact')}" for v in visits] or ["- None announced."]
open("llms.txt", "w", encoding="utf-8").write("\n".join(T) + "\n")

# ---------- index.html ----------
h = lambda s: html.escape(str(s or ""))
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MONL = "January February March April May June July August September October November December".split()
REG = ["All", "Zurich", "Bern", "Basel", "Geneva", "Lausanne", "Fribourg", "Neuchâtel", "Lucerne", "Ticino", "St. Gallen", "Nearby"]

def datebox(e):
    a = dt.date.fromisoformat(e["start"])
    if not e["end"] or e["end"] == e["start"]:
        return f"<b>{a.day}</b><span>{MON[a.month-1]}</span>"
    b = dt.date.fromisoformat(e["end"])
    return f"<b>{a.day}</b><span>{MON[a.month-1]}–{b.day}{' ' + MON[b.month-1] if b.month != a.month else ''}</span>"

rows, cur = [], ""
for e in upcoming:
    d = dt.date.fromisoformat(e["start"]); m = f"{MONL[d.month-1]} {d.year}"
    if m != cur:
        rows.append(f'<h2 class="month">{m}</h2>'); cur = m
    title = f'<a href="{h(e["url"])}">{h(e["title"])}</a>' if e["url"] else h(e["title"])
    hay = " ".join([e["title"], e["speakers"], e["city"], e["org"]]).lower()
    rows.append(f'''<article class="ev" data-r="{h(e["region"])}" data-q="{h(hay)}" data-id="{h(e["id"])}">
<div class="date">{datebox(e)}</div>
<div><h3>{title}</h3>
<div class="meta"><span class="tag">{h(e["type"] or "Event")}</span>{h(e["city"])}{" · " + h(e["time"]) if e["time"] else ""} · {h(e["org"])}</div>
{f'<div class="who">{h(e["speakers"])}</div>' if e["speakers"] else ""}
{f'<div class="src">Source: {h(e["source"])}</div>' if e["source"] else ""}</div>
<button class="ics" type="button">+ Calendar</button>
</article>''')

def vrow(v):
    f = lambda s: (lambda d: f"{d.day} {MON[d.month-1]}")(dt.date.fromisoformat(s))
    return (f'<div class="visit"><b>{h(v.get("name"))}</b> · {h(v.get("affiliation"))}'
            f'<div class="meta">{h(v.get("city"))}, {f(v["from"])} – {f(v["to"])} {v["to"][:4]}</div>'
            f'<div class="who">{h(v.get("topics"))}</div><div class="meta">{h(v.get("contact"))}</div></div>')

vis = "".join(vrow(v) for v in visits) or '<p class="empty">No visit announced yet. Be the first.</p>'
chips = "".join(f'<button class="chip" type="button" data-r="{h(r)}" aria-pressed="{str(r == "All").lower()}">{h(r)}</button>' for r in REG)
evdata = json.dumps({e["id"]: e for e in upcoming}, ensure_ascii=False).replace("</", "<\\/")

page = open("scripts/template.html", encoding="utf-8").read()
for k, v in {"{{N_EV}}": str(len(upcoming)), "{{N_VIS}}": str(len(visits)), "{{CHIPS}}": chips,
             "{{EVENTS}}": "\n".join(rows) or '<p class="empty">No events yet.</p>', "{{VISITS}}": vis,
             "{{UPDATED}}": now.strftime("%-d %B %Y, %H:%M"), "{{DATA}}": evdata, "{{SITE}}": SITE}.items():
    page = page.replace(k, v)
open("index.html", "w", encoding="utf-8").write(page)
print(f"Built: {len(upcoming)} upcoming events, {len(visits)} visits.")
