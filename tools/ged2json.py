#!/usr/bin/env python3
"""genealogy/family.ged -> static/tree/family.json (данные для страницы «Древо»).

Запуск из любого каталога: python3 tools/ged2json.py
Для людей с меткой «RESN privacy» в JSON попадает только имя.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MONTHS = dict(JAN="января", FEB="февраля", MAR="марта", APR="апреля", MAY="мая", JUN="июня",
              JUL="июля", AUG="августа", SEP="сентября", OCT="октября", NOV="ноября", DEC="декабря")
MONTHS_NOM = dict(JAN="январь", FEB="февраль", MAR="март", APR="апрель", MAY="май", JUN="июнь",
                  JUL="июль", AUG="август", SEP="сентябрь", OCT="октябрь", NOV="ноябрь", DEC="декабрь")
PREFIX = dict(ABT="около ", CAL="ок. ", EST="предположительно ", BEF="до ", AFT="после ")
LABELS = dict(BIRT="Рождение", DEAT="Смерть", BURI="Похороны", RESI="Место жительства", OCCU="Занятие")


class Node:
    def __init__(self, tag, value="", xref=None):
        self.tag, self.value, self.xref, self.kids = tag, value, xref, []

    def all(self, tag):
        return [k for k in self.kids if k.tag == tag]

    def get(self, tag):
        return next((k.value for k in self.kids if k.tag == tag), "")


def parse(path):
    records, stack = [], []
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        m = re.match(r"\s*(\d+) (?:(@[^@]+@) )?(\w+)(?: (.*))?$", line)
        if not m:
            raise SystemExit(f"{path}:{n}: непонятная строка: {line}")
        level, node = int(m[1]), Node(m[3], m[4] or "", m[2])
        del stack[level:]
        if level == 0:
            records.append(node)
        elif node.tag in ("CONC", "CONT"):
            stack[-1].value += ("\n" if node.tag == "CONT" else "") + node.value
            continue
        else:
            stack[-1].kids.append(node)
        stack.append(node)
    return records


def date_ru(d):
    m = re.fullmatch(r"BET (.+) AND (.+)", d)
    if m:
        return f"{date_ru(m[1])} – {date_ru(m[2])}"
    head, _, rest = d.partition(" ")
    if head in PREFIX:
        return PREFIX[head] + date_ru(rest)
    parts = d.split()
    if len(parts) == 3 and parts[1] in MONTHS:
        return f"{int(parts[0])} {MONTHS[parts[1]]} {parts[2]}"
    if len(parts) == 2 and parts[0] in MONTHS_NOM:
        return f"{MONTHS_NOM[parts[0]]} {parts[1]}"
    return d


def year(events, tag):
    d = next((e.get("DATE") for e in events if e.tag == tag and e.get("DATE")), "")
    years = re.findall(r"\d{4}", d)
    if not years:
        return ""
    if d.startswith("BET") and len(years) == 2:
        return "–".join(years) if tag == "BIRT" else f"{years[0]}/{years[1][2:]}"
    return {"BEF": "до ", "AFT": "после ", "CAL": "ок. ", "ABT": "ок. ", "EST": "ок. "}.get(d[:3], "") + years[0]


def norm(s):
    return " ".join(s.lower().replace("ё", "е").split())


def pages():
    found = {}
    for f in sorted((ROOT / "content/post").glob("*/index.md")):
        m = re.search(r"^title\s*=\s*['\"](.+)['\"]", f.read_text(encoding="utf-8"), re.M)
        if m:
            found[norm(m[1])] = f"post/{f.parent.name}/"
    return found


def main():
    records = parse(ROOT / "genealogy/family.ged")
    fams = {r.xref: r for r in records if r.tag == "FAM"}
    titles = {r.xref: r.get("TITL") for r in records if r.tag == "SOUR"}
    site = pages()
    out = []
    for r in (r for r in records if r.tag == "INDI"):
        private = r.get("RESN") == "privacy"
        names = []
        for n in r.all("NAME"):
            m = re.match(r"([^/]*)/?([^/]*)/?", n.value)
            names.append((m[1].strip(), m[2].strip()))
        given, surname = names[0]
        married = [s for _, s in names[1:] if s and s != surname]
        links = [site[k] for g, s in names if (k := norm(f"{s} {g}")) in site]
        rels = dict(parents=[], spouses=[], children=[])
        for f in (fams[x.value] for x in r.all("FAMC")):
            rels["parents"] += [v for v in (f.get("HUSB"), f.get("WIFE")) if v]
        for f in (fams[x.value] for x in r.all("FAMS")):
            rels["spouses"] += [v for v in (f.get("HUSB"), f.get("WIFE")) if v and v != r.xref]
            rels["children"] += [c.value for c in f.all("CHIL")]
        data = dict(gender=r.get("SEX"), given=given, surname=surname, married=married,
                    page=links[0] if links else "", private=private, birth="", death="", events=[], notes=[], sources=[])
        if not private:
            events = [k for k in r.kids if k.tag in LABELS or k.tag == "EVEN"]
            data["birth"], data["death"] = year(events, "BIRT"), year(events, "DEAT")
            for e in events:
                data["events"].append(dict(
                    label=e.get("TYPE") if e.tag == "EVEN" else LABELS[e.tag], value=e.value,
                    date=date_ru(e.get("DATE")), place=e.get("PLAC"), note=e.get("NOTE")))
            data["notes"] = [n.value for n in r.all("NOTE")]
            used = {s.value for k in [r, *r.kids] for s in k.all("SOUR")}
            data["sources"] = [t for x, t in titles.items() if x in used]
        out.append(dict(id=r.xref.strip("@"), data=data,
                        rels={k: [v.strip("@") for v in vs] for k, vs in rels.items()}))
    target = ROOT / "static/tree/family.json"
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {len(out)} человек, со страницами на сайте: {sum(bool(p['data']['page']) for p in out)}")


if __name__ == "__main__":
    main()
