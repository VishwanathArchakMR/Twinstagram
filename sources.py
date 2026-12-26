"""Read-only public metadata. Provider requests never contain account or career details."""
import json
import secrets
import unicodedata
import time

import httpx
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field,HttpUrl,StrictBool

from trust import audit,ensure


class Source(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    consent: StrictBool


class Repository(Source):
    repo: str=Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}$")


class Watch(Source):
    board: str=Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    keyword: str=Field(min_length=2,max_length=60,pattern=r"^[^\x00]*$")


def read_public(url):
    start=time.monotonic()
    with httpx.stream("GET",url,headers={"Accept":"application/json","User-Agent":"Twinstagram-PublicMetadata"},
                      timeout=5,follow_redirects=False,trust_env=False) as response:
        response.raise_for_status()
        result=bytearray()
        for chunk in response.iter_bytes(chunk_size=32768):
            if time.monotonic()-start>10 or len(result)+len(chunk)>3_000_000:
                raise ValueError("Provider limit")
            result.extend(chunk)
        data=json.loads(result)
        if not isinstance(data,dict):
            raise ValueError("Invalid metadata")
        return data


def reserve(db,user):
    with db:
        db.execute("BEGIN IMMEDIATE")
        charge_lookup(db,user)


def charge_lookup(db,user):
    ensure(db.execute("""SELECT count(*) FROM actions WHERE owner=? AND action='Public metadata lookup'
        AND created>unixepoch()-3600""",(user,)).fetchone()[0]<10,429)
    audit(db,user,"Public metadata lookup")


def repository(db,user,data):
    ensure(data.consent,403)
    reserve(db,user)
    try:
        result=read_public("https://api.github.com/repos/"+data.repo)
        if result.get("private") is not False or result["full_name"].casefold()!=data.repo.casefold():
            raise ValueError
        return dict(title=data.repo.split("/")[1][:80],link="https://github.com/"+data.repo)
    except (httpx.HTTPError,ValueError,KeyError,AttributeError,RecursionError) as exc:
        raise HTTPException(502,"Could not confirm that public repository.") from exc


def fetch_jobs(board,keyword):
    result=read_public("https://boards-api.greenhouse.io/v1/boards/"+board+"/jobs")
    jobs=result.get("jobs")
    if not isinstance(jobs,list):
        raise ValueError
    matches=[]
    seen=set()
    terms=unicodedata.normalize("NFC",keyword.casefold()).split()
    for job in jobs:
        if not isinstance(job,dict) or not isinstance(job.get("title"),str):
            continue
        title=job["title"].strip()
        if not title or not isinstance(job.get("absolute_url"),str):
            continue
        location=job.get("location") or {}
        place=str(location.get("name") or "") if isinstance(location,dict) else ""
        text=unicodedata.normalize("NFC",(title+" "+place).casefold())
        if not terms or not all(term in text for term in terms):
            continue
        try:
            url=HttpUrl(job.get("absolute_url"))
        except ValueError:
            continue
        if url.scheme!="https" or url.username or url.password:
            continue
        if str(url) in seen or len(str(url))>2048:
            continue
        seen.add(str(url))
        matches.append(dict(title=title[:160],location=place[:100],link=str(url)))
        if len(matches)==25:
            break
    return matches


def watch(db,user,data):
    ensure(data.consent,403)
    reserve(db,user)
    key=secrets.token_urlsafe(18)
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM job_watches WHERE owner=?",(user,))
        db.execute("INSERT INTO job_watches VALUES(?,?,?,?,unixepoch()+604800,0,NULL,'pending','[]')",
                   (user,key,data.board,data.keyword))
        audit(db,user,"Enabled seven-day job search")
    process(db,key)
    return {}


def stop(db,user):
    with db:
        db.execute("DELETE FROM job_watches WHERE owner=?",(user,))
        audit(db,user,"Stopped job search")
    return {}


def refresh(db,user):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("""SELECT *,unixepoch() AS now FROM job_watches
            WHERE owner=? AND expires>unixepoch()""",(user,)).fetchone()
        ensure(row)
        if row["due"]>row["now"]+3300:
            raise HTTPException(429,"Wait five minutes between board checks.")
        charge_lookup(db,user)
        db.execute("UPDATE job_watches SET due=unixepoch()+3600 WHERE owner=?",(user,))
    retrieve(db,row)
    return {}


def process(db,key=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM job_watches WHERE expires<=unixepoch()")
        sql="SELECT * FROM job_watches WHERE due<=unixepoch()"
        row=db.execute(sql+(" AND version=?" if key else " ORDER BY due LIMIT 1"),(key,) if key else ()).fetchone()
        if not row:
            return False
        db.execute("UPDATE job_watches SET due=unixepoch()+3600 WHERE owner=?",(row["owner"],))
    return retrieve(db,row)


def retrieve(db,row):
    try:
        matches=fetch_jobs(row["board"],row["keyword"])
        status="ready"
    except (httpx.HTTPError,ValueError,TypeError,RecursionError):
        with db:
            db.execute("""UPDATE job_watches SET state='unavailable'
                WHERE owner=? AND version=? AND expires>unixepoch()""",(row["owner"],row["version"]))
        return True
    with db:
        db.execute("BEGIN IMMEDIATE")
        current_row=db.execute("""SELECT results FROM job_watches WHERE owner=? AND version=?
            AND expires>unixepoch()""",(row["owner"],row["version"])).fetchone()
        if not current_row:
            return True
        previous={item["link"]:item for item in json.loads(current_row[0])}
        for item in matches:
            if item["link"] not in previous or previous[item["link"]].get("new"):
                item["new"]=True
        db.execute("""UPDATE job_watches SET checked=unixepoch(),state=?,results=?
            WHERE owner=? AND version=? AND expires>unixepoch()""",
            (status,json.dumps(matches),row["owner"],row["version"]))
    return True


def current(db,user):
    row=db.execute("""SELECT board,keyword,checked,expires,state,results FROM job_watches
        WHERE owner=? AND expires>unixepoch()""",(user,)).fetchone()
    return dict(row,results=json.loads(row["results"])) if row else None


def unread(db,user):
    row=db.execute("""SELECT results FROM job_watches WHERE owner=? AND state='ready'
        AND expires>unixepoch()""",(user,)).fetchone()
    return sum(bool(item.get("new")) for item in json.loads(row[0])) if row else 0


def acknowledge(db,user,links):
    """Clear only the results visible in this person's last view."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        watch=current(db,user)
        ensure(watch)
        for item in watch["results"]:
            if item["link"] in links:
                item.pop("new",None)
        db.execute("UPDATE job_watches SET results=? WHERE owner=?",
                   (json.dumps(watch["results"]),user))
    return {}
