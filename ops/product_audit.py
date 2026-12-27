"""Validate the release inventory and print a reproducible status breakdown."""
from collections import Counter
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
STATES=("Pilot","Partial","External","Open")
RANGES=(12,29,43,56,70,80,91,103,118,135,146,157,168,181)


def inventory(text):
    areas=[]
    entries=[]
    for line in text.splitlines():
        section=re.fullmatch(r"## (\d+)\. (.+)",line)
        if section:
            if int(section[1])!=len(areas)+1:
                raise ValueError("Unexpected product section")
            areas.append((section[2],Counter()))
        elif re.match(r"^\|\s*\d+",line):
            ident,title,status=(s.strip() for s in line.strip("|").split("|"))
            if (not areas or not title or int(ident)!=len(entries)+1 or status not in STATES
                    or len(areas)!=1+sum(int(ident)>last for last in RANGES)):
                raise ValueError("Invalid release entry "+ident)
            entries.append(status)
            areas[-1][1][status]+=1
    if len(areas)!=len(RANGES) or len(entries)!=RANGES[-1]:
        raise ValueError("Incomplete release inventory")
    return areas+[("Total",Counter(entries))]


def table():
    lines=["| Product area | Pilot | Partial | External | Open |","|---|---:|---:|---:|---:|"]
    for area,counts in inventory((ROOT/"BACKLOG.md").read_text()):
        lines.append("| "+area+" | "+" | ".join(str(counts[k]) for k in STATES)+" |")
    return "\n".join(lines)


if __name__=="__main__":
    print(table())
