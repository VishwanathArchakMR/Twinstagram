import urllib.request
import tempfile,subprocess,os,time,sys
from playwright.sync_api import sync_playwright
with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
 proc=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--port','8356'],env={**{k:v for k,v in os.environ.items() if not k.startswith("TWIN_")},"TWIN_DB":d+"/tmp.sqlite"})
 try:
  b=p.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=['--disable-gpu'])
  t=b.new_page()
  t.set_default_timeout(5000)
  t.on('pageerror',lambda e:print('ERROR',e))
  t.on('dialog',lambda dialog:dialog.accept(''))
  c=t.context.new_cdp_session(t)
  c.send('WebAuthn.enable')
  c.send('WebAuthn.addVirtualAuthenticator',{'options':dict(protocol='ctap2',transport='internal',hasResidentKey=True,hasUserVerification=True,isUserVerified=True,automaticPresenceSimulation=True)})
  for _ in range(100):
   if proc.poll() is not None:
    raise RuntimeError("API stopped")
   try:
    with urllib.request.urlopen('http://localhost:8356/healthz',timeout=1):
     break
   except OSError:
    time.sleep(.1)
  t.goto('http://localhost:8356')
  def click(label):t.get_by_role('button',name=label,exact=True).click()
  click('Create account')
  t.fill('[name=name]','sampletest')
  t.fill('[name=password]','random sample secret')
  click('Create account')
  click('Safety')
  click('Disable AI model requests')
  t.get_by_text('AI model requests · Off').wait_for()
  t.reload()
  click('Safety')
  click('Enable AI model requests')
  t.get_by_text('AI model requests · On').wait_for()
  click('Sign out all other devices')
  t.fill('dialog[open] input','random sample secret')
  click('Continue')
  t.get_by_text('Other sessions signed out · 0').wait_for()
  click('Add passkey')
  t.fill('dialog[open] input','random sample secret')
  click('Continue')
  time.sleep(1); print(t.inner_text("#error"))
  t.get_by_text('Remove passkey').wait_for()
  click('Sign out')
  click('Use passkey')
  click('Safety')
  t.get_by_text('Remove passkey').wait_for()
  print('Virtual authenticator browser flow passed')
 finally:
  proc.terminate()
  proc.wait()
