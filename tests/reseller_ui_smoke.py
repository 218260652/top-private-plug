import subprocess,tempfile,time,os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
p=Path(tempfile.mkdtemp())/'ui.sqlite'
from backend.store import Store
from backend import xray
s=Store(p);s.bootstrap('admin','test password long enough')
xray.save(s,{'name':'MTN','carrier':'MTN','enabled':True,'config':{'outbounds':[{'protocol':'trojan','settings':{'servers':[{'address':'vpn.example.com','port':443,'password':'local-test-only'}]},'streamSettings':{'network':'tcp','security':'tls','tlsSettings':{'serverName':'vpn.example.com'}}}]}})
env=dict(os.environ,TPP_DB=str(p),TPP_LOCAL_DEV='1',TPP_HTTP_PORT='18885',TPP_PUBLIC_ORIGIN='http://127.0.0.1:18885')
server=subprocess.Popen([sys.executable,'-m','backend.app'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 time.sleep(1)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':390,'height':844})
  errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
  page.goto('http://127.0.0.1:18885/admin/');page.locator('#login-form [name=username]').fill('admin');page.locator('#login-form [name=password]').fill('test password long enough');page.locator('#login-form button').click();page.locator('#workspace').wait_for(state='visible');page.locator('nav [data-view=resellers]').click();page.locator('#resellers-view').wait_for(state='visible')
  f=page.locator('#reseller-create');f.locator('[name=display_name]').fill('Partner');f.locator('[name=username]').fill('partner');f.locator('[name=password]').fill('test reseller password');f.locator('[name=account_limit]').fill('2');f.locator('button').click();page.get_by_text('partner · 0 / 2 accounts').wait_for();page.goto('http://127.0.0.1:18885/reseller/');page.locator('#login-form [name=username]').fill('partner');page.locator('#login-form [name=password]').fill('test reseller password');page.locator('#login-form button').click();page.locator('#app').wait_for(state='visible');page.locator('#create-form [name=label]').fill('Customer One');page.locator('#create-form button').click();page.locator('#code-box').wait_for(state='visible');assert page.locator('#code').text_content().startswith('TPP-');page.get_by_role('heading',name='Customer One').wait_for();assert page.locator('#used').text_content()=='1';assert not errors,errors
  print('Mobile browser flow passed: admin login, create reseller, reseller login, create customer and code.');browser.close()
finally:server.terminate();server.wait(timeout=5)
