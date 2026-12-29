"""Build GitHub Pages entry points and fixtures from an isolated test database."""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# test_app clears TWIN_* before importing the API and uses a temporary SQLite DB.
if 'app' in sys.modules:
    raise RuntimeError("Run this script in a fresh process")
from test_app import account
from app import DB, briefs
import database

out = ROOT / 'pages'
out.mkdir(exist_ok=True)


def call(user, route, method="GET", **body):
    res = user.request(method, '/api/' + route, json=body or None)
    if not res.is_success:
        raise ValueError((route, res.status_code, res.text[:400]))
    return res.json() if res.content else None


def post(user, route, **body):
    return call(user, route, "POST", **body)


def put(user, route, **body):
    return call(user, route, "PUT", **body)


me, maya, dev, ira = map(account, ["alex", "maya", "dev", "ira"])
cid = post(me, "circles", title="Campus Creators")["id"]
code = call(me, "home")["circles"][0]["invite"]
for person, name, skill in [(maya, "Maya", "Product design"), (dev, "Dev", "Python"),
                            (ira, "Ira", "Film editing"), (me, "Alex", "Web development")]:
    if person != me:
        post(person, "join", code=code)
    put(person, "profile", display=name, bio=skill)
    put(person, "directory", headline=skill, bio=f"{name} · Building campus projects", listed=True)
    post(person, "orbit/" + cid, action="join")
post(maya, "orbit/" + cid, action="move", cell=7, gesture="Wave", color="Coral")
post(maya, "orbit/" + cid, action="add", text="Sketch ideas for our next demo here.")
post(dev, "orbit/" + cid, action="move", cell=11, color="Sky")
post(ira, "orbit/" + cid, action="move", cell=17, color="Amber")
post(me, "network/maya/follow")
post(dev, "network/alex/request")
post(maya, "explore", body="Sharing a prototype at Friday’s campus meetup. Who wants to test it? #design", publish=True)
put(me, "twin", seeking=["Design", "Film"], offering=["Python"], scope=cid)
mid = post(me, "memory", kind="Goal", detail="Design a campus map for new students", scope=cid)["id"]
post(me, "memory", kind="Skill", detail="Python and web development", days=30)


def publish(user, kind, topic, body):
    pid = post(user, f"circles/{cid}/drafts", kind=kind, topic=topic, body=body)["id"]
    post(user, f"posts/{pid}/approve")
    return pid


intro = publish(dev, "Request", "Maps", "Can someone help connect our map to the events calendar?")
post(me, f"posts/{intro}/connect")
thread = call(me, "home")["intros"][0]["id"]
post(dev, f"intros/{thread}/accept")
post(dev, "chat/" + thread, body="Can we test the calendar tomorrow?")
post(me, "chat/" + thread, body="Yes, I will bring the map prototype.")
post(maya, "chat/g." + cid, body="Welcome to Campus Creators! What are you building?")
publish(me, "Request", "Design", "I need feedback on a campus map for new students.")
publish(ira, "Offer", "Film", "I can edit a 30 second video of your project for demo day.")
publish(dev, "Request", "Python", "Looking for a teammate to build an event search API.")
publish(maya, "Offer", "Design", "I can review your mobile layouts and sketch an accessible colour palette.")
post(me, "brief", card=mid, circle=cid, consent=True, kind="Offer")
with database.connect(DB) as db:
    briefs.process(db)
for person, skill, looking in [(me, "Python", "Design"), (maya, "Design", "Python")]:
    put(person, "career/profile", headline=skill + " developer", skills=[skill],
        seeking=[looking], goal="Co-founder", visible=True)
key = post(me, "career/projects", peer="maya", title="Campus map", goal="Help new students", circle=cid)["id"]
post(maya, "career/projects/" + key, action="accept")
post(me, "career/projects/" + key, action="add", value="Test the accessible route")
post(dev, "career/roles", title="Python developer", company="Example Studio", skills=["Python"],
     kind="Job", days=7, circle=cid, link="https://example.org/")
put(me, "wellbeing", consent=True, calm=False)
post(me, "wellbeing/mood", feeling="Good")
post(ira, "moments/" + cid, kind="Story", title="Behind the scenes", body="First cut is ready! #film")
event = post(dev, "moments/" + cid, kind="Event", title="Friday demo night",
             body="Show us your prototype. Five minutes each. #campus", starts=int(time.time())+86400*3)
maya.post("/api/social/" + event["id"] + "/comment", json="I’ll bring sketches.").raise_for_status()
for kind, look, title, body in [
    ("Reel", "Lagoon", "Campus Creators", "Sketch it\nBuild it\nShow it"),
    ("Carousel", "Sunset", "Demo night", "Bring a prototype\nMeet a teammate")]:
    key = post(me, "studio/brief", kind=kind, look=look, title=title, brief=body,
               rights=True, circle=cid, alt=title)["id"]
    post(me, f"studio/{key}/render")
    post(me, f"studio/{key}/review", approve=True)

routes = ["home", "social", "directory", "explore", "creator/analytics", "studio", "twin",
          "intelligence", "memory", "security", "career", "career/resume", "wellbeing", "brief",
          "operations", "notebook", "trial", "circles/" + cid, "chat/" + thread,
          "chat/g." + cid, "orbit/" + cid]
data = {route: call(me, route) for route in routes}
data["home"]["circles"][0]["invite"] = None
data["security"]["devices"][0].update(id="sample", label="Preview browser")
for item in data["studio"]["projects"]:
    item.pop("render_token", None)
data["createdAt"] = int(time.time())
data["media"] = {}
for project in data["studio"]["projects"]:
    for asset in project["assets"]:
        path = f'/api/studio/{project["id"]}/asset/{asset["slot"]}'
        media = me.get(path).raise_for_status()
        ext = media.headers['content-type'].split('/')[1]
        file = f'{project["kind"].lower()}-{asset["slot"]}.{ext}'
        (out / file).write_bytes(media.content)
        data["media"][path] = './pages/' + file
(out / 'sample.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')

# Keep Pages on the real client. Only the HTML entry points need different paths.
for source in (ROOT / "web").glob("*.html"):
    html = source.read_text()
    html = re.sub(r'<link rel="manifest".*?>|<script defer src="/install.js"></script>', '', html)
    html = re.sub(r'(href|src)="/([^"]+\.(?:js|css))"', r'\1="./web/\2"', html)
    html = html.replace('href="/', 'href="./')
    html = html.replace('<head>', """<head>
  <!-- Generated by ops/build_pages.py from the server's web client. -->
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; media-src 'self' blob:; worker-src 'none'">
  <script src="./pages/preview.js"></script>""")
    html = html.replace('</header>', """</header>
<div class="preview-bar">
  <span><strong>App preview</strong> · Sample account. Changes stay on this page. Use test data only.</span>
  <a href="https://github.com/VishwanathArchakMR/Twinstagram/blob/main/ops/FINAL_BUILD.md">Run with server ↗</a>
</div>
<noscript>Enable JavaScript to explore Twinstagram.</noscript>""")
    html = html.replace('</head>', '<link rel="stylesheet" href="./pages/preview.css">\n</head>')
    (ROOT / source.name).write_text('\n'.join(line.rstrip() for line in html.splitlines()) + '\n')
