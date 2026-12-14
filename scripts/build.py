"""Builds day/reminders.ics (iPhone Calendar alerts) for the Day Plan app.

Rules (from Reham's plan):
- Wake = earliest sunrise in the period minus 25 min, rounded down to 5 min.
- Lights out = wake minus 9 hours.
- Periods are calendar months; April is split at Egypt's DST start.
- Evening gym while it still leaves >= 60 min of training, else gym moves to mornings.
- Alerts fire 30 min before each key block.
"""
import math, datetime as dt
from pathlib import Path

LAT, LON = 30.0444, 31.2357           # Cairo
APP_START = dt.date(2026, 12, 14)
START = max(APP_START, dt.date.today())
END = START + dt.timedelta(days=200)  # the monthly GitHub Action keeps rolling this forward
OUT = Path(__file__).resolve().parent.parent / "day"


def last_dow(y, m, dow):  # dow: Monday=0 ... Sunday=6
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    while d.weekday() != dow:
        d -= dt.timedelta(days=1)
    return d


def dst_start(y):  # Egypt: last Friday of April
    return last_dow(y, 4, 4)


def dst_end(y):    # day after the last Thursday of October
    return last_dow(y, 10, 3) + dt.timedelta(days=1)


def utc_offset(d):
    return 3 if dst_start(d.year) <= d < dst_end(d.year) else 2


def sunrise_min(d):
    """Local sunrise in minutes after midnight (NOAA approximation)."""
    n = d.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g)
            - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
            - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    ha = math.degrees(math.acos(
        math.cos(math.radians(90.833)) / (math.cos(math.radians(LAT)) * math.cos(decl))
        - math.tan(math.radians(LAT)) * math.tan(decl)))
    return 720 - 4 * (LON + ha) - eqt + 60 * utc_offset(d)


def month_end(y, m):
    return dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)


def period_bounds(d):
    """Calendar months, split where DST changes; a piece under 7 days joins the next month.
    Mirrors periodBounds() in day/plan.js."""
    y, m = d.year, d.month
    ms, me = dt.date(y, m, 1), month_end(y, m)
    a, b = ms, me
    for c in (dst_start(y), dst_end(y)):
        if ms < c <= me:
            if d < c:
                b = c - dt.timedelta(days=1)
            else:
                a = c
    if (b - a).days + 1 < 7 and a > ms:
        b = month_end(y + (m == 12), m % 12 + 1)
    prev_m = 12 if m == 1 else m - 1
    for c in (dst_start(y), dst_end(y), dst_start(y - 1), dst_end(y - 1)):
        if c < ms and (ms - c).days < 7 and c.month == prev_m and a == ms:
            a = c
            break
    if a < APP_START <= b:
        a = APP_START
    return a, b


def periods():
    out, d = [], START
    while d <= END:
        a, b = period_bounds(d)
        out.append((max(a, START), b))
        d = b + dt.timedelta(days=1)
    return out


def hm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def B(s, e, title, kind, alert=False):
    b = {"s": hm(s), "e": hm(e), "t": title, "k": kind}
    if alert:
        b["a"] = 1
    return b


def h(x):  # "17:45" -> minutes
    a, b = x.split(":")
    return int(a) * 60 + int(b)


def build_days(W, L):
    """Return ({weekday 0=Sun..6=Sat: [blocks]}, mode, notes)."""
    WD = L - 45                                  # wind down start
    evening_train_end = min(h("19:30"), L - 105)  # 15 commute + 45 dinner + 45 wind down
    mode = "evening" if evening_train_end - h("18:00") >= 60 else "morning"
    notes = []

    def night(lo=L):
        return [B(lo - 45, lo, "Phone away, wind down", "sleep", True),
                B(lo, lo, "Lights out", "sleep", True)]

    def office_morning():
        return [B(W, W + 30, "Wake, pray Fajr", "prayer"),
                B(W + 30, h("08:15"), "New CFA lesson", "cfa", True),
                B(h("08:15"), h("08:50"), "Breakfast, get ready", "personal"),
                B(h("08:50"), h("09:15"), "Leave for office", "commute", True),
                B(h("09:15"), h("13:30"), "Office (lunch included)", "work"),
                B(h("13:30"), h("14:30"), "CFA revision: lessons from 3, 7, 21 days ago", "cfa", True),
                B(h("14:30"), h("17:45"), "Office", "work")]

    def gym_morning_office():
        s = W + 295
        return [B(W, W + 30, "Wake, pray Fajr", "prayer"),
                B(W + 30, W + 45, "Leave for gym", "commute", True),
                B(W + 45, W + 135, "Training", "training"),
                B(W + 135, W + 150, "Commute home", "commute"),
                B(W + 150, W + 180, "Shower, breakfast", "personal"),
                B(W + 180, W + 270, "New CFA lesson", "cfa", True),
                B(W + 270, s, "Leave for office", "commute", True),
                B(s, h("13:30"), "Office (lunch included)", "work"),
                B(h("13:30"), h("14:30"), "CFA revision: lessons from 3, 7, 21 days ago", "cfa", True),
                B(h("14:30"), s + 510, "Office", "work")], s + 510

    days = {}
    # Tuesday and Thursday: no gym
    pe = min(h("19:30"), L - 90)
    tue = [B(h("17:45"), h("18:10"), "Commute home", "commute"),
           B(h("18:10"), h("18:30"), "Change, snack", "personal")]
    if pe - h("18:30") >= 30:
        tue += [B(h("18:30"), pe, "CFA practice questions on today's lesson", "cfa", True),
                B(pe, WD, "Dinner, free time", "off")]
    else:
        tue += [B(h("18:30"), WD, "Dinner, free time", "off")]
    days[2] = office_morning() + tue + night()
    days[4] = office_morning() + [
        B(h("17:45"), h("18:10"), "Commute home", "commute"),
        B(h("18:10"), WD, "Evening off: no study", "off")] + night()

    LM = max(L, h("21:20"))  # Monday lights out after the appointment
    if LM > L:
        notes.append(f"Monday night is {LM - L} min short of 9 hours because of the 7:30 appointment.")

    if mode == "evening":
        te = evening_train_end
        gym = [B(h("17:45"), h("18:00"), "Leave for gym", "commute", True),
               B(h("18:00"), te, "Training", "training"),
               B(te, te + 15, "Commute home", "commute"),
               B(te + 15, WD, "Shower, dinner", "personal")]
        days[0] = office_morning() + gym + night()
        days[3] = office_morning() + gym + night()
        days[1] = office_morning() + [
            B(h("17:45"), h("18:00"), "Leave for gym", "commute", True),
            B(h("18:00"), h("19:00"), "Training (1 hour cap)", "training"),
            B(h("19:00"), h("19:15"), "Shower at gym", "personal"),
            B(h("19:15"), h("19:30"), "Go to appointment", "commute"),
            B(h("19:30"), h("20:30"), "Appointment", "personal", True),
            B(h("20:30"), h("20:50"), "Commute home", "commute"),
            B(h("20:50"), LM, "Light dinner, wind down", "sleep", True),
            B(LM, LM, "Lights out", "sleep", True)]
    else:
        notes.append("Lights out is early this month, so gym moves to the morning on Sun, Mon and Wed.")
        blocks, oe = gym_morning_office()
        evening = [B(oe, oe + 25, "Commute home", "commute"),
                   B(oe + 25, WD, "Dinner, free time", "off")]
        days[0] = blocks + evening + night()
        days[3] = [dict(b) for b in blocks] + evening + night()
        blocks_m, oe_m = gym_morning_office()
        days[1] = blocks_m + [
            B(oe_m, h("19:30"), "Wrap up, walk to appointment", "personal"),
            B(h("19:30"), h("20:30"), "Appointment", "personal", True),
            B(h("20:30"), h("20:50"), "Commute home", "commute"),
            B(h("20:50"), LM, "Light dinner, wind down", "sleep", True),
            B(LM, LM, "Lights out", "sleep", True)]

    # Friday
    days[5] = [B(W, W + 30, "Wake, pray Fajr", "prayer"),
               B(W + 30, W + 45, "Coffee, light breakfast", "personal"),
               B(W + 45, W + 165, "New CFA lesson + revisions", "cfa", True),
               B(W + 165, W + 285, "Catch-up buffer (only if behind)", "cfa", True),
               B(W + 285, WD, "Off: rest, family", "off")] + night()
    # Saturday
    days[6] = [B(W, W + 30, "Wake, pray Fajr", "prayer"),
               B(W + 30, W + 45, "Leave for gym", "commute", True),
               B(W + 45, W + 135, "Training", "training"),
               B(W + 135, W + 150, "Commute home", "commute"),
               B(W + 150, W + 180, "Shower, breakfast", "personal"),
               B(W + 180, h("11:00"), "New CFA lesson + revisions", "cfa", True),
               B(h("11:00"), h("11:30"), "Lunch, leave for class", "personal", True),
               B(h("12:00"), h("16:00"), "Class", "prayer", True),
               B(h("16:00"), WD, "Off", "off")] + night()
    return {str(k): v for k, v in sorted(days.items())}, mode, notes


def cfa_hours(days):
    tot = 0
    for blocks in days.values():
        for b in blocks:
            if b["k"] == "cfa" and "buffer" not in b["t"]:
                tot += h(b["e"]) - h(b["s"])
    return round(tot / 60, 1)


def main():
    data = {"generated": dt.date.today().isoformat(), "periods": []}
    for a, b in periods():
        fa, _ = period_bounds(a)
        n = (b - fa).days + 1
        sr = min(sunrise_min(fa + dt.timedelta(days=i)) for i in range(n))
        W = int((sr - 25) // 5 * 5)
        L = W - 9 * 60 + 24 * 60
        days, mode, notes = build_days(W, L)
        data["periods"].append({
            "start": a.isoformat(), "end": b.isoformat(),
            "utcOffset": utc_offset(a), "earliestSunrise": hm(sr),
            "wake": hm(W), "lightsOut": hm(L), "mode": mode,
            "cfaHoursPerWeek": cfa_hours(days), "notes": notes, "days": days})
    OUT.mkdir(exist_ok=True)
    (OUT / "reminders.ics").write_text(ics(data), newline="")
    for p in data["periods"]:
        print(p["start"], p["end"], "sunrise", p["earliestSunrise"], "wake", p["wake"],
              "lights out", p["lightsOut"], p["mode"], p["cfaHoursPerWeek"], "h", p["notes"])


def ics(data):
    BYDAY = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Day Plan//EN", "CALSCALE:GREGORIAN",
         "METHOD:PUBLISH", "X-WR-CALNAME:Day Plan", "X-WR-TIMEZONE:Africa/Cairo",
         "REFRESH-INTERVAL;VALUE=DURATION:P1D", "X-PUBLISHED-TTL:P1D",
         "BEGIN:VTIMEZONE", "TZID:Africa/Cairo",
         "BEGIN:STANDARD", "DTSTART:19701029T235959", "TZOFFSETFROM:+0300", "TZOFFSETTO:+0200",
         "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1TH", "TZNAME:EET", "END:STANDARD",
         "BEGIN:DAYLIGHT", "DTSTART:19700424T000000", "TZOFFSETFROM:+0200", "TZOFFSETTO:+0300",
         "RRULE:FREQ=YEARLY;BYMONTH=4;BYDAY=-1FR", "TZNAME:EEST", "END:DAYLIGHT",
         "END:VTIMEZONE"]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for p in data["periods"]:
        a, b = dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
        groups = {}  # same block at the same time on several weekdays -> one event
        for dow, blocks in p["days"].items():
            for blk in blocks:
                if blk.get("a"):
                    groups.setdefault((blk["s"], blk["e"], blk["t"]), []).append(int(dow))
        until = dt.datetime.combine(b, dt.time(23, 59)) - dt.timedelta(hours=p["utcOffset"])
        for i, ((st, en, title), dows) in enumerate(sorted(groups.items())):
            first = min(a + dt.timedelta(days=(d - (a.isoweekday() % 7)) % 7) for d in dows)
            if first > b:
                continue
            day = first.strftime("%Y%m%d")
            L += ["BEGIN:VEVENT",
                  f"UID:{p['start']}-{i}@dayplan.reham",
                  f"DTSTAMP:{stamp}",
                  f"DTSTART;TZID=Africa/Cairo:{day}T{st.replace(':', '')}00",
                  f"DTEND;TZID=Africa/Cairo:{day}T{en.replace(':', '')}00",
                  f"RRULE:FREQ=WEEKLY;BYDAY={','.join(BYDAY[d] for d in sorted(dows))};UNTIL={until.strftime('%Y%m%dT%H%M%SZ')}",
                  f"SUMMARY:{title}",
                  "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{title}",
                  "TRIGGER:-PT30M", "END:VALARM",
                  "END:VEVENT"]
    L.append("END:VCALENDAR")
    return "\r\n".join(fold(x) for x in L) + "\r\n"


def fold(line):
    out, b = [], line.encode()
    while len(b) > 75:
        cut = 75
        while (b[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(b[:cut].decode())
        b = b" " + b[cut:]
    out.append(b.decode())
    return "\r\n".join(out)


if __name__ == "__main__":
    main()
