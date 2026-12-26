import unittest
from unittest.mock import patch

from test_app import app,TestClient,folder
import database
import sources


class SourceTests(unittest.TestCase):
    def test_search_and_revoke(self):
        c=TestClient(app,headers={"X-Twin":"web"},client=("source",50100))
        c.post("/api/auth/register",json=dict(name="watch12",password="synthetic password")).raise_for_status()
        path="/api/career/watch"
        params=dict(board="example",keyword="Intern",consent=True)
        self.assertEqual(c.put(path,json=dict(params,board="../bad")).status_code,422)
        self.assertEqual(c.put(path,json=dict(params,consent=False)).status_code,403)
        data=dict(jobs=[dict(title="Intern",absolute_url="https://example.org/jobs/1"),
                        dict(title="Intern",absolute_url="javascript:alert(1)"),
                        dict(title="Student",absolute_url="https://example.org/jobs/2")])
        with patch("sources.read_public",return_value=data) as read:
            c.put(path,json=params).raise_for_status()
            read.assert_called_once_with("https://boards-api.greenhouse.io/v1/boards/example/jobs")
            results=c.get("/api/career").json()["watch"]["results"]
            self.assertEqual([j["title"] for j in results],["Intern"])
            self.assertEqual(c.get("/api/home").json()["openings"],1)
            c.post(path+"/seen",json=[results[0]["link"]]).raise_for_status()
            self.assertEqual(c.get("/api/home").json()["openings"],0)
            data["jobs"].append(dict(title="Intern",absolute_url="https://example.org/jobs/3"))
            with database.connect(folder.name+"/test.sqlite") as db:
                with db:
                    db.execute("UPDATE job_watches SET due=0 WHERE owner='watch12'")
                self.assertTrue(sources.process(db))
            c.post(path+"/seen",json=[results[0]["link"]]).raise_for_status()
            self.assertEqual(c.get("/api/home").json()["openings"],1)
            def cancel(url):
                c.delete(path).raise_for_status()
                return data
            read.side_effect=cancel
            with database.connect(folder.name+"/test.sqlite") as db:
                with db:
                    db.execute("UPDATE job_watches SET due=0 WHERE owner='watch12'")
                self.assertTrue(sources.process(db))
                self.assertFalse(sources.process(db))
            self.assertIsNone(c.get("/api/career").json()["watch"])
            read.side_effect=None
            read.return_value=dict(private=False,full_name="example/tool")
            r=c.post("/api/career/github",json=dict(repo="example/tool",consent=True)).raise_for_status()
            self.assertEqual(r.json()["link"],"https://github.com/example/tool")
            self.assertFalse(c.get("/api/career").json()["portfolio"])
            read.return_value["private"]=True
            self.assertEqual(c.post("/api/career/github",json=dict(repo="example/tool",consent=True)).status_code,502)

    def test_last_good_refresh_and_expiry(self):
        c=TestClient(app,headers={"X-Twin":"web"},client=("refresh",50200))
        c.post("/api/auth/register",json=dict(name="fresh12",password="synthetic password")).raise_for_status()
        path="/api/career/watch"
        job=dict(title="Python intern",location={"name":"Remote"},absolute_url="https://example.org/intern")
        results=dict(jobs=[job,job,dict(job,title=""),dict(job,location=None),dict(job,absolute_url="http://example.org")])
        def watch():
            return c.get("/api/career").raise_for_status().json()["watch"]
        with patch("sources.read_public",return_value=results) as read:
            c.put(path,json=dict(board="demo",keyword="remote PYTHON",consent=True)).raise_for_status()
            before=watch()
            self.assertEqual(len(before["results"]),1)
            self.assertEqual(c.post(path+"/refresh").status_code,429)
            self.assertEqual(read.call_count,1)
            with database.connect(folder.name+"/test.sqlite") as db:
                def charges():
                    return db.execute("""SELECT count(*) FROM actions WHERE owner='fresh12'
                        AND action='Public metadata lookup'""").fetchone()[0]
                self.assertEqual(charges(),1)
                with db:
                    db.execute("UPDATE job_watches SET due=0 WHERE owner='fresh12'")
                read.side_effect=ValueError("offline")
                c.post(path+"/refresh").raise_for_status()
                self.assertEqual(watch(),dict(before,state="unavailable"))
                with db:
                    db.execute("UPDATE job_watches SET expires=0 WHERE owner='fresh12'")
                self.assertEqual(c.post(path+"/refresh").status_code,404)
                self.assertIsNone(watch())
                self.assertEqual(read.call_count,2)
                self.assertEqual(charges(),2)
                sources.process(db)
                self.assertFalse(db.execute("SELECT 1 FROM job_watches WHERE owner='fresh12'").fetchone())
