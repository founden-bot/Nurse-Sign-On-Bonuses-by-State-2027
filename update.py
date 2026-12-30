#!/usr/bin/env python3
"""Rebuilds the public list of nurse sign-on bonuses in the US from the file NursingJobs.Now publishes: README.md, one page per
state, per kind of nursing work and per employer, and the same rows as data. Standard library only.

    LIST=bonuses python3 update.py

Which jobs state a bonus, the amount and every figure come from that file (https://nursingjobs.now/nurse-sign-on-bonuses.json).
This script only lays them out, and writes nothing when the file looks broken, so the last good list stays.

WHY A LIST (29 Dec 2026): asked for hospitals with nurse sign-on bonuses by state and amount, the web search an AI assistant uses
found none and answered with news from years ago.
"""
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request

SITE = "https://nursingjobs.now"
OWNER = "founden-bot"
ROOT = os.environ.get("ROOT", os.path.dirname(os.path.abspath(__file__)))
LISTS = {"bonuses": {"repo": "Nurse-Sign-On-Bonuses-by-State-2027", "title": "Nurse Sign-On Bonuses by State and Hospital, 2027", "tag": "bonus-list"}}
ME = LISTS["bonuses"]
PAGE_CHARS = 90_000  # an AI assistant reads the first 100,000 characters of a page and no more
FEWEST = 1500       # fewer jobs than this is a broken file, not a list
EMPLOYER_MIN = 5    # an employer has its own page from this many jobs with a bonus
EMPLOYERS_SHOWN = 60  # on the front page
TOP_JOBS = 60
NURSES = "nurses"


def text(value):
    """A title or a name as one plain table cell: no table, link, emphasis or template marks of its own."""
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    value = value.replace("|", "/").replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    value = value.replace("<", "").replace(">", "").replace("`", "'").replace("\u2014", "-").replace("\u2013", "-")
    return re.sub(r"([*_~#\\])", r"\\\1", value)


def day(iso, year=False):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if year or abs((dt.date.today() - d).days) > 300 else "")


def usd(n):
    return f"${n:,.0f}"


def link(url):
    url = url if url.startswith("http") else SITE + url
    return f"{url}{'&' if '?' in url else '?'}utm_source=github&utm_medium={ME['tag']}"


def middle(some):
    ordered = sorted(j["bonus"] for j in some)
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def main():
    source = os.environ.get("SOURCE") or f"{SITE}/nurse-sign-on-bonuses.json"
    if source.startswith("http"):
        req = urllib.request.Request(source, headers={"User-Agent": "nursingjobsnow-public-list/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            doc = json.load(r)
    else:
        with open(source) as f:
            doc = json.load(f)
    jobs = list({j["url"]: j for j in doc["jobs"]}.values())
    if len(jobs) < FEWEST or len(doc["states"]) < 30:
        sys.exit(f"{len(jobs)} jobs in {len(doc['states'])} states read: keeping the last list")
    read = day(doc["read"], year=True)
    kinds = {k["kind"]: k for k in doc["kinds"]}
    all_nurses = kinds[NURSES]
    states = {s["code"]: s for s in doc["states"]}
    by_employer = {}
    for j in jobs:
        by_employer.setdefault(j["employer_slug"], []).append(j)
    paged = {slug for slug, some in by_employer.items() if len(some) >= EMPLOYER_MIN}
    note = f"\"Posted on\" is the day the job went up, never a last day to apply. Every job here was open and stated its bonus when we last read it, on {read}."
    careful = ("**Before you count on a bonus:** ask how long you must stay for it, when it is paid (often in parts, over one or two years) and what you owe if you leave early. Of $10,000 you see "
               "about $7,000: employers usually hold back 22% for federal income tax and 7.65% for Social Security and Medicare, and most states take more.")
    help_links = (f"[What hospitals ask back when a nurse leaves early, by hospital](https://github.com/{OWNER}/us-nursing-sign-on-bonuses-2027) · [What each state's law allows](https://github.com/{OWNER}/us-nurse-contract-laws) · "
                  f"[Compare two offers after tax]({link('/sign-on-bonus-comparison')})")

    def bonus(j):
        return ("up to " if j["up_to"] else "") + usd(j["bonus"])

    def employer(slug, name, up):
        return f"[{text(name)}]({up}employers/{slug}.md)" if slug in paged else f"[{text(name)}]({link(doc['employers'][slug])})"

    def rows(some, up, with_employer=True):
        out = [f"| Bonus | Job |{' Employer |' if with_employer else ''} Where | Pay in the posting | Stay for it | Posted on |", f"|---|---|{'---|' if with_employer else ''}---|---|---|---|"]
        for j in some:
            stay = f"{j['stay_months']} months" if j["stay_months"] else ""
            out.append(f"| **{bonus(j)}** | [{text(j['title'])}]({link(j['url'])}) |{' ' + employer(j['employer_slug'], j['employer'], up) + ' |' if with_employer else ''} {text(j['where'])} | {text(j['pay'])} | {stay} | {day(j['posted'])} |")
        return out

    def employers_table(some, up, most=None):
        groups = {}
        for j in some:
            groups.setdefault(j["employer_slug"], []).append(j)
        ranked = sorted(groups.items(), key=lambda x: (-len(x[1]), x[1][0]["employer"]))[:most]
        return ["| Employer | Jobs with a bonus | Middle bonus | Largest |", "|---|---|---|---|",
                *[f"| {employer(slug, own[0]['employer'], up)} | {len(own):,} | {usd(middle(own))} | {bonus(max(own, key=lambda j: j['bonus']))} |" for slug, own in ranked]]

    def fit(before, table, after, whole):
        """As many rows as the page has room for, the largest bonuses first, and where the rest are."""
        room = PAGE_CHARS - len("\n".join(before + after)) - 400
        used, n = 0, 0
        for line in table:
            used += len(line) + 1
            if used > room:
                break
            n += 1
        cut = n < len(table)
        return before + table[:n] + (["", f"The {n - 2:,} largest of {len(table) - 2:,}. [All of them, with filters]({whole})."] if cut else []) + after

    written = {}

    def page(path, title, description, lines):
        head = ["---", f"title: {json.dumps(title)}", f"description: {json.dumps(description)}", "---", "", f"# {title}", ""]
        written[path] = "\n".join(head + lines + [""])

    back = "[Every state, kind of work and employer](../README.md)"
    in_state = {code: [j for j in jobs if code in j["states"]] for code in states}
    for code, s in states.items():
        some = in_state[code]
        own = [j for j in some if j["kind"] == NURSES]
        if not own:
            continue
        others = [(kinds[k]["name"], [j for j in some if j["kind"] == k]) for k in kinds if k != NURSES]
        others = [(n, r) for n, r in others if r]
        top = own[0]
        site = f"[Every sign-on bonus job in {s['name']}, with filters]({link(s['url'])})" if s["url"] else ""
        before = [
            f"**{plural(s['jobs'], 'open RN and LPN job')} in {s['name']} {'states' if s['jobs'] == 1 else 'state'} a sign-on bonus, at {plural(s['employers'], 'employer')}. The middle bonus is {usd(s['median'])}, and the largest is {bonus(top)} ({text(top['employer'])}). Updated {read}.**", "",
            *([site + " on NursingJobs.Now.", ""] if site else []), careful, "", note, "",
            "## By employer", "", "Registered nurses and LPNs, the employers with the most jobs first.", "", *employers_table(own, "../"), "",
            *[line for n, r in others for line in (f"## {n}", "", *rows(r[:40], "../"), "", *([f"The 40 largest of {len(r)}.", ""] if len(r) > 40 else []))],
            "## Every RN and LPN job with a bonus, the largest first", ""]
        after = ["", f"{help_links}", "", f"[All registered nurse jobs in {s['name']}](https://github.com/{OWNER}/Registered-Nurse-Jobs-2027/blob/main/states/{s['slug']}.md) · {back}"]
        page(f"states/{s['slug']}.md", f"Nurse Sign-On Bonuses in {s['name']} (2027)",
             f"{plural(s['jobs'], 'open nurse job')} in {s['name']} with a sign-on bonus, {usd(s['median'])} in the middle, by hospital and amount. Updated every day.",
             fit(before, rows(own, "../"), after, link(s["url"] or doc["source"]["url"])))

    work = [{"slug": r["slug"], "name": r["name"], "url": r["url"], "figures": r, "jobs": [j for j in jobs if r["slug"] in j["roles"]]} for r in doc["roles"]]
    work += [{"slug": k, "name": {"nurse-practitioners": "Nurse practitioner", "nursing-assistants": "CNA"}.get(k, v["name"]), "url": v["url"], "figures": v, "jobs": [j for j in jobs if j["kind"] == k]} for k, v in kinds.items() if k != NURSES]
    work = sorted((w for w in work if w["jobs"]), key=lambda w: -w["figures"]["jobs"])
    for w in work:
        f, some = w["figures"], w["jobs"]
        name = w["name"]
        before = [
            f"**{plural(f['jobs'], 'open job')} state a sign-on bonus, at {plural(f['employers'], 'employer')}. The middle bonus is {usd(f['median'])}, half are between {usd(f['p25'])} and {usd(f['p75'])}. Updated {read}.**", "",
            f"[{name} jobs with a sign-on bonus, with filters]({link(w['url'])}) on NursingJobs.Now.", "", careful, "", note, "",
            "## By employer", "", *employers_table(some, "../", 40), "", "## The jobs, the largest bonus first", ""]
        page(f"work/{w['slug']}.md", f"{name[0].upper() + name[1:]} Sign-On Bonus Jobs by Hospital (2027)",
             f"{plural(f['jobs'], 'open ' + name + ' job')} with a sign-on bonus, {usd(f['median'])} in the middle, by employer and amount. Updated every day.",
             fit(before, rows(some, "../"), ["", help_links, "", back], link(w["url"])))

    for slug in sorted(paged):
        some = by_employer[slug]
        name = some[0]["employer"]
        where = sorted({states[c]["name"] for j in some for c in j["states"] if c in states})
        before = [
            f"**{plural(len(some), 'open nursing job')} at {text(name)} state a sign-on bonus: {usd(middle(some))} in the middle, {bonus(some[0])} at most. Updated {read}.**", "",
            f"In {', '.join(where)}. [{text(name)} on NursingJobs.Now]({link(doc['employers'][slug])}), with its pay and every open job.", "", careful, "", note, ""]
        page(f"employers/{slug}.md", f"{name}: Nurse Sign-On Bonuses (2027)",
             f"{plural(len(some), 'open nursing job')} at {name} with a sign-on bonus, up to {usd(some[0]['bonus'])}. Updated every day.",
             fit(before, rows(some, "../", with_employer=False), ["", help_links, "", back], link(doc["employers"][slug])))

    ranked_states = [s for s in doc["states"] if f"states/{s['slug']}.md" in written]
    shown_work = work
    front = [
        f"# {ME['title']}", "",
        f"**{all_nurses['jobs']:,} open RN and LPN jobs at {all_nurses['employers']} US employers state a sign-on bonus. The middle bonus is {usd(all_nurses['median'])}, and half are between {usd(all_nurses['p25'])} and {usd(all_nurses['p75'])}. Updated {read}.**", "",
        f"[NursingJobs.Now]({link('/sign-on-bonus-jobs')}) reads the employers' own job sites every night, and this list follows once a day. A job is here only when its own posting states the amount, and leaves when the employer takes it down. "
        f"With {plural(sum(k['jobs'] for x, k in kinds.items() if x == 'nurse-practitioners'), 'nurse practitioner job')} and {plural(sum(k['jobs'] for x, k in kinds.items() if x == 'nursing-assistants'), 'nursing assistant job')} on pages of their own.", "",
        careful, "", help_links, "",
        "Jump to: [by state](#by-state), [by kind of work](#by-kind-of-work), [by employer](#by-employer), [the largest](#the-largest-bonuses-for-rns-and-lpns)", "",
        "## By state", "", "Registered nurses and LPNs. Each state's page has every employer, and its jobs with the largest bonus first.", "",
        "| State | Jobs with a bonus | Middle bonus | Half are between | Largest | Employers |", "|---|---|---|---|---|---|",
        *[f"| [{s['name']}](states/{s['slug']}.md) | {s['jobs']:,} | **{usd(s['median'])}** | {usd(s['p25'])} to {usd(s['p75'])} | {usd(s['max'])} | {s['employers']} |" for s in ranked_states], "",
        "## By kind of work", "", "| Work | Jobs with a bonus | Middle bonus | Half are between | Employers |", "|---|---|---|---|---|",
        *[f"| [{w['name'][0].upper() + w['name'][1:]}](work/{w['slug']}.md) | {w['figures']['jobs']:,} | **{usd(w['figures']['median'])}** | {usd(w['figures']['p25'])} to {usd(w['figures']['p75'])} | {w['figures']['employers']} |" for w in shown_work], "",
        "## By employer", "", f"The {min(EMPLOYERS_SHOWN, len(by_employer))} with the most nursing jobs that state a bonus, of {len(by_employer)}. The state pages have the others.", "",
        *employers_table(jobs, "", EMPLOYERS_SHOWN), "",
        "## The largest bonuses for RNs and LPNs", "", f"> {note}", ""]
    end = [
        "", "## Other lists", "", f"- [Registered nurse jobs by state](https://github.com/{OWNER}/Registered-Nurse-Jobs-2027), [LPN and LVN jobs](https://github.com/{OWNER}/LPN-LVN-Jobs-2027), [nurse practitioner jobs](https://github.com/{OWNER}/Nurse-Practitioner-Jobs-2027)",
        f"- [Travel nurse pay by state and city](https://github.com/{OWNER}/Travel-Nurse-Pay-by-State-2027): a bonus against a travel contract, [compared by state]({link('/travel-or-staff')})",
        f"- [New grad nurse jobs and residencies](https://github.com/{OWNER}/2027-New-Grad-Nurse-Jobs)", f"- [New jobs by email, three times a week]({link('/alerts')})", "",
        "The same list as data: [data/bonuses.csv](data/bonuses.csv), free to reuse with credit (CC BY 4.0). Is your hospital missing, or a job closed? Write to hello@nursingjobs.now.", ""]
    # The largest bonuses of many employers, not one system's whole list.
    few, seen = [], {}
    for j in jobs:
        if j["kind"] == NURSES and seen.get(j["employer_slug"], 0) < 3:
            seen[j["employer_slug"]] = seen.get(j["employer_slug"], 0) + 1
            few.append(j)
    written["README.md"] = "\n".join(front + rows(few[:TOP_JOBS], "") + end)
    long = [p for p, body in written.items() if len(body) > PAGE_CHARS + 1000]
    if long:
        sys.exit(f"too long to be read whole: {', '.join(long[:5])}")

    f = io.StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["bonus_usd", "up_to", "stay_months", "title", "employer", "where", "states", "pay_in_posting", "kind", "posted_on", "url"])
    w.writerows([j["bonus"], "yes" if j["up_to"] else "no", j["stay_months"] or "", j["title"], j["employer"], j["where"], " ".join(j["states"]), j["pay"] or "", j["kind"], j["posted"], link(j["url"])] for j in jobs)
    written["data/bonuses.csv"] = f.getvalue()
    base = f"https://{OWNER}.github.io/{ME['repo']}/"
    written["data/pages.txt"] = "\n".join([base] + sorted(base + p[:-3] + ".html" for p in written if p.endswith(".md") and p != "README.md")) + "\n"
    # A page that no longer has a job would show closed jobs as open.
    for folder in ("states", "work", "employers"):
        old = os.path.join(ROOT, folder)
        for name in os.listdir(old) if os.path.isdir(old) else []:
            if name.endswith(".md") and f"{folder}/{name}" not in written:
                os.remove(os.path.join(old, name))
    for path, body in written.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as out:
            out.write(body)
    print(f"{len(jobs):,} jobs, {len(ranked_states)} states, {len(work)} kinds of work, {len(paged)} employer pages, front page {len(written['README.md'])} characters, longest page {max(len(b) for p, b in written.items() if p.endswith('.md'))}")


if __name__ == "__main__":
    main()
