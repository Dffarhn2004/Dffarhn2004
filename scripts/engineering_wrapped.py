#!/usr/bin/env python3
"""Public-profile contribution recap; no PAT or repository access required."""
import argparse
import calendar
import datetime as dt
import html
from html.parser import HTMLParser
from pathlib import Path
import re
import urllib.request
from urllib.parse import urlencode

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = {}
        self.tips = {}
        self.tip = None
        self.buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and "ContributionCalendar-day" in (a.get("class") or "") and a.get("data-date"):
            self.cells[a["data-date"]] = a
        if tag == "tool-tip" and a.get("for"):
            self.tip = a["for"]
            self.buf = []

    def handle_data(self, data):
        if self.tip is not None:
            self.buf.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tip is not None:
            self.tips[self.tip] = " ".join(self.buf)
            self.tip = None

def parse_calendar(raw, start, end):
    p = CalendarParser()
    p.feed(raw)
    out = {}
    for i in range((end-start).days+1):
        day = start + dt.timedelta(days=i)
        a = p.cells.get(day.isoformat())
        if a is None:
            raise ValueError("Missing calendar cell: " + str(day))
        label = p.tips.get(a.get("id"), "") + " " + (a.get("aria-label") or "") + " " + (a.get("title") or "")
        m = re.search(r"(\d[\d,]*|no)\s+contributions?\b", label, re.I)
        if m:
            count = 0 if m[1].lower() == "no" else int(m[1].replace(",", ""))
        elif a.get("data-count") is not None:
            count = int(a["data-count"])
        else:
            raise ValueError("Missing exact contribution count: " + str(day))
        if count < 0 or (a.get("data-level") == "0" and count != 0) or (a.get("data-level") in ("1","2","3","4") and count == 0):
            raise ValueError("Invalid count for " + str(day))
        out[day] = count
    return out

def fetch(user, start, end):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", user):
        raise ValueError("Invalid username")
    url = "https://github.com/users/" + user + "/contributions?" + urlencode({"from":str(start),"to":str(end)})
    req = urllib.request.Request(url, headers={"User-Agent":"EngineeringWrapped/1.0", "Accept":"text/html", "Accept-Language":"en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return parse_calendar(r.read().decode("utf-8"), start, end)

def stats(days):
    total = sum(days.values())
    active = sum(n > 0 for n in days.values())
    run = longest = 0
    months = {}
    for day, n in days.items():
        run = run+1 if n else 0
        longest = max(longest,run)
        months[day.month] = months.get(day.month,0)+n
    peak = max(days, key=days.get)
    best_month = max(months,key=months.get)
    return total, active, longest, peak, best_month, months

def render(days, user, year, end):
    total, active, longest, peak, best_month, months = stats(days)
    W,H=960,590
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Engineering Wrapped {year}">',
           '<rect width="960" height="590" rx="26" fill="#0b1220"/>',
           '<rect x="1" y="1" width="958" height="588" rx="25" fill="none" stroke="#27364a"/>']
    def t(x,y,s,size=16,color="#dbeafe",weight=400):
        parts.append(f'<text x="{x}" y="{y}" font-family="Arial,Helvetica,sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}">{html.escape(str(s))}</text>')
    def rect(x,y,w,h,fill,rx=4):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>')
    t(32,40,"DFFARHN2004 / ENGINEERING WRAPPED",15,"#67e8f9",700)
    t(32,89,f"{year}. A YEAR OF BUILDING.",37,"#f8fafc",700)
    t(32,118,"Beyond commits. Building real systems.",18,"#a5b4fc")
    rect(32,140,896,102,"#14233a",14)
    t(52,181,f"{total:,}",38,"#5eead4",700)
    t(52,211,"TOTAL CONTRIBUTIONS",13,"#a3b6cf",700)
    t(410,179,f"{active} / {len(days)}",29,"#f8fafc",700)
    t(410,209,"ACTIVE DAYS",13,"#a3b6cf",700)
    t(716,179,f"{longest} days",29,"#f8fafc",700)
    t(716,209,"LONGEST STREAK",13,"#a3b6cf",700)
    t(32,273,"THE BUILDING RHYTHM",16,"#67e8f9",700)
    start=dt.date(year,1,1)
    offset=(start.weekday()+1)%7
    maximum=max(days.values())
    palette=["#1e293b","#164e63","#0e7490","#06b6d4","#5eead4"]
    for i in range((dt.date(year,12,31)-start).days+1):
        d=start+dt.timedelta(days=i)
        n=days.get(d)
        level=0 if not n else min(4,1+int(3*n/maximum))
        x=32+((i+offset)//7)*16
        y=304+((i+offset)%7)*16
        if d.day==1:
            t(x,296,calendar.month_abbr[d.month],10,"#94a3b8")
        rect(x,y,12,12,palette[level] if n is not None else "#111a29",2)
    t(32,443,"MONTHLY CONTRIBUTIONS",13,"#a3b6cf",700)
    peak_month=max(months.values()) or 1
    for m in range(1,13):
        x=35+(m-1)*74
        h=round(51*months.get(m,0)/peak_month)
        rect(x,508-h,45,max(h,2),"#5eead4" if m==best_month and total else "#256780",3)
        t(x,526,calendar.month_abbr[m],11,"#94a3b8")
    t(32,554,f"Peak day: {peak:%d %b} ({days[peak]:,})" if total else "Peak day: none",13)
    t(380,554,f"Best month: {calendar.month_name[best_month]}" if total else "Best month: none",13)
    t(680,554,f"Avg/day: {total/len(days):.1f}",13)
    t(32,577,f"Public GitHub calendar • through {end.isoformat()} UTC • private activity included only if shared",11,"#94a3b8")
    parts.append("</svg>")
    return "\n".join(parts)+"\n"

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--user",default="Dffarhn2004")
    cli.add_argument("--year",type=int,default=2026)
    cli.add_argument("--output",default="assets/engineering-wrapped.svg")
    args=cli.parse_args()
    start=dt.date(args.year,1,1)
    end=min(dt.date(args.year,12,31),dt.datetime.now(dt.timezone.utc).date())
    if end<start:
        raise ValueError("Future year")
    days=fetch(args.user,start,end)
    svg=render(days,args.user,args.year,end)
    target=Path(args.output)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(svg,encoding="utf-8")
    print(f"Generated from {len(days)} days; {sum(days.values())} contributions")

if __name__=="__main__":
    main()
