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
