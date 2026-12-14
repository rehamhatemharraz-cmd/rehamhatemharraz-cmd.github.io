// Day Plan rules. Same logic as scripts/build.py (which writes the calendar file).
// Wake = earliest sunrise of the period minus 25 min (rounded down to 5 min); lights out = wake minus 9h.
(function (root) {
  const LAT = 30.0444, LON = 31.2357, APP_START = "2026-12-14";
  const pad = n => String(n).padStart(2, "0");
  const iso = d => `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
  const D = (y, m, d) => new Date(Date.UTC(y, m - 1, d));
  const add = (d, n) => new Date(d.getTime() + n * 864e5);
  const hm = m => { m = Math.round(m); return `${pad(Math.floor(m / 60))}:${pad(m % 60)}`; };
  const h = s => { const [a, b] = s.split(":").map(Number); return a * 60 + b; };

  function lastDow(y, m, dow) { let d = add(D(y, m + 1, 1), -1); while (d.getUTCDay() !== dow) d = add(d, -1); return d; }
  function dstStart(y) { return lastDow(y, 4, 5); }            // last Friday of April
  function dstEnd(y) { return add(lastDow(y, 10, 4), 1); }     // day after last Thursday of October
  const offset = d => (d >= dstStart(d.getUTCFullYear()) && d < dstEnd(d.getUTCFullYear())) ? 3 : 2;

  function sunrise(d) {
    const n = Math.round((d - D(d.getUTCFullYear(), 1, 1)) / 864e5) + 1, g = 2 * Math.PI / 365 * (n - 1);
    const eqt = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
    const decl = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
    const r = x => x * Math.PI / 180;
    const ha = Math.acos(Math.cos(r(90.833)) / (Math.cos(r(LAT)) * Math.cos(decl)) - Math.tan(r(LAT)) * Math.tan(decl)) * 180 / Math.PI;
    return 720 - 4 * (LON + ha) - eqt + 60 * offset(d);
  }

  // Calendar months, split where DST changes; a piece under 7 days joins the next month.
  function periodBounds(d) {
    const y = d.getUTCFullYear(), m = d.getUTCMonth() + 1;
    const ms = D(y, m, 1), me = add(D(y, m + 1, 1), -1);
    const cuts = [dstStart(y), dstEnd(y)].filter(c => c > ms && c <= me);
    let a = ms, b = me;
    for (const c of cuts) { if (d < c) { b = add(c, -1); } else { a = c; } }
    if ((b - a) / 864e5 + 1 < 7 && a > ms) b = add(D(y, m + 2, 1), -1);         // tail piece joins next month
    const prevCut = [dstStart(y), dstEnd(y), dstStart(y - 1), dstEnd(y - 1)]
      .find(c => c < ms && (ms - c) / 864e5 < 7 && c.getUTCMonth() === (m + 10) % 12);
    if (prevCut && a.getTime() === ms.getTime()) a = prevCut;                     // this month absorbed last month's tail
    const st = D(...APP_START.split("-").map(Number));
    if (a < st && b >= st) a = st;
    return [a, b];
  }

  const B = (s, e, t, k, al) => { const b = { s: hm(s), e: hm(e), t, k }; if (al) b.a = 1; return b; };

  function buildDays(W, L) {
    const WD = L - 45, ete = Math.min(h("19:30"), L - 105);
    const mode = ete - h("18:00") >= 60 ? "evening" : "morning", notes = [];
    const night = (lo = L) => [B(lo - 45, lo, "Phone away, wind down", "sleep", 1), B(lo, lo, "Lights out", "sleep", 1)];
    const officeMorning = () => [B(W, W + 30, "Wake, pray Fajr", "prayer"), B(W + 30, h("08:15"), "New CFA lesson", "cfa", 1),
      B(h("08:15"), h("08:50"), "Breakfast, get ready", "personal"), B(h("08:50"), h("09:15"), "Leave for office", "commute", 1),
      B(h("09:15"), h("13:30"), "Office (lunch included)", "work"),
      B(h("13:30"), h("14:30"), "CFA revision: lessons from 3, 7, 21 days ago", "cfa", 1), B(h("14:30"), h("17:45"), "Office", "work")];
    const gymMorningOffice = () => { const s = W + 295; return [[B(W, W + 30, "Wake, pray Fajr", "prayer"),
      B(W + 30, W + 45, "Leave for gym", "commute", 1), B(W + 45, W + 135, "Training", "training"),
      B(W + 135, W + 150, "Commute home", "commute"), B(W + 150, W + 180, "Shower, breakfast", "personal"),
      B(W + 180, W + 270, "New CFA lesson", "cfa", 1), B(W + 270, s, "Leave for office", "commute", 1),
      B(s, h("13:30"), "Office (lunch included)", "work"),
      B(h("13:30"), h("14:30"), "CFA revision: lessons from 3, 7, 21 days ago", "cfa", 1), B(h("14:30"), s + 510, "Office", "work")], s + 510]; };

    const days = {};
    const pe = Math.min(h("19:30"), L - 90);
    let tue = [B(h("17:45"), h("18:10"), "Commute home", "commute"), B(h("18:10"), h("18:30"), "Change, snack", "personal")];
    tue = tue.concat(pe - h("18:30") >= 30
      ? [B(h("18:30"), pe, "CFA practice questions on today's lesson", "cfa", 1), B(pe, WD, "Dinner, free time", "off")]
      : [B(h("18:30"), WD, "Dinner, free time", "off")]);
    days[2] = officeMorning().concat(tue, night());
    days[4] = officeMorning().concat([B(h("17:45"), h("18:10"), "Commute home", "commute"), B(h("18:10"), WD, "Evening off: no study", "off")], night());

    const LM = Math.max(L, h("21:20"));
    if (LM > L) notes.push(`Monday night is ${LM - L} min short of 9 hours because of the 7:30 appointment.`);
    const mondayEnd = [B(h("19:30"), h("20:30"), "Appointment", "personal", 1), B(h("20:30"), h("20:50"), "Commute home", "commute"),
      B(h("20:50"), LM, "Light dinner, wind down", "sleep", 1), B(LM, LM, "Lights out", "sleep", 1)];

    if (mode === "evening") {
      const gym = [B(h("17:45"), h("18:00"), "Leave for gym", "commute", 1), B(h("18:00"), ete, "Training", "training"),
        B(ete, ete + 15, "Commute home", "commute"), B(ete + 15, WD, "Shower, dinner", "personal")];
      days[0] = officeMorning().concat(gym, night());
      days[3] = officeMorning().concat(gym, night());
      days[1] = officeMorning().concat([B(h("17:45"), h("18:00"), "Leave for gym", "commute", 1),
        B(h("18:00"), h("19:00"), "Training (1 hour cap)", "training"), B(h("19:00"), h("19:15"), "Shower at gym", "personal"),
        B(h("19:15"), h("19:30"), "Go to appointment", "commute")], mondayEnd);
    } else {
      notes.push("Lights out is early this month, so gym moves to the morning on Sun, Mon and Wed.");
      const [blocks, oe] = gymMorningOffice();
      const evening = [B(oe, oe + 25, "Commute home", "commute"), B(oe + 25, WD, "Dinner, free time", "off")];
      days[0] = blocks.concat(evening, night());
      days[3] = blocks.concat(evening, night());
      days[1] = blocks.concat([B(oe, h("19:30"), "Wrap up, walk to appointment", "personal")], mondayEnd);
    }
    days[5] = [B(W, W + 30, "Wake, pray Fajr", "prayer"), B(W + 30, W + 45, "Coffee, light breakfast", "personal"),
      B(W + 45, W + 165, "New CFA lesson + revisions", "cfa", 1), B(W + 165, W + 285, "Catch-up buffer (only if behind)", "cfa", 1),
      B(W + 285, WD, "Off: rest, family", "off")].concat(night());
    days[6] = [B(W, W + 30, "Wake, pray Fajr", "prayer"), B(W + 30, W + 45, "Leave for gym", "commute", 1),
      B(W + 45, W + 135, "Training", "training"), B(W + 135, W + 150, "Commute home", "commute"),
      B(W + 150, W + 180, "Shower, breakfast", "personal"), B(W + 180, h("11:00"), "New CFA lesson + revisions", "cfa", 1),
      B(h("11:00"), h("11:30"), "Lunch, leave for class", "personal", 1), B(h("12:00"), h("16:00"), "Class", "prayer", 1),
      B(h("16:00"), WD, "Off", "off")].concat(night());
    const out = {}; for (let i = 0; i < 7; i++) out[String(i)] = days[i];
    return [out, mode, notes];
  }

  function cfaHours(days) {
    let t = 0;
    for (const bl of Object.values(days)) for (const b of bl) if (b.k === "cfa" && !b.t.includes("buffer")) t += h(b.e) - h(b.s);
    return Math.round(t / 6) / 10;
  }

  // date: a "YYYY-MM-DD" string, or a local Date
  function planFor(date) {
    const s = typeof date === "string" ? date : `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
    const d = D(...s.split("-").map(Number));
    const [a, b] = periodBounds(d);
    let sr = Infinity;
    for (let x = a; x <= b; x = add(x, 1)) sr = Math.min(sr, sunrise(x));
    const W = Math.floor((sr - 25) / 5) * 5, L = W - 540 + 1440;
    const [days, mode, notes] = buildDays(W, L);
    return { start: iso(a), end: iso(b), utcOffset: offset(a), earliestSunrise: hm(sr), wake: hm(W), lightsOut: hm(L),
      mode, cfaHoursPerWeek: cfaHours(days), notes, days };
  }

  root.DayPlan = { planFor };
  if (typeof module !== "undefined") module.exports = { planFor };
})(typeof window !== "undefined" ? window : globalThis);
