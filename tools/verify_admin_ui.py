"""Browser checks against tools/admin_preview.py on localhost:8088. Set CHROME_BIN if needed."""
from playwright.sync_api import sync_playwright
import json,os
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get('CHROME_BIN'),headless=True,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1440,'height':1100},device_scale_factor=1)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto('http://127.0.0.1:8088/admin/');page.locator('#login-panel').wait_for(state='visible')
 page.locator('[name=username]').fill('admin');page.locator('[name=password]').fill('Preview password only 2026!')
 page.locator('#login-form button').click();page.locator('#workspace').wait_for(state='visible')
 assert page.locator('#stat-total').inner_text()=='6'
 assert page.locator('#stat-live').inner_text()=='3'
 assert page.locator('#stat-registered').inner_text()=='12'
 page.wait_for_timeout(400);page.screenshot(path='/tmp/dashboard-overview-desktop.png',full_page=True)
 page.get_by_role('button',name='Access accounts',exact=False).first.click()
 assert page.locator('.account-row').count()==6
 assert page.locator('#account-list img').count()==0
 page.get_by_role('button',name='Trials',exact=True).click();assert page.locator('.account-row').count()==3
 row=page.locator('.account-row').filter(has_text='Family shared trial');assert row.locator('.device-metrics strong').first.inner_text()=='2'
 row.locator('summary').click();page.locator('#refresh-dashboard').click();page.wait_for_timeout(500)
 assert page.locator('.account-row details[open]').count()==1
 page.screenshot(path='/tmp/dashboard-accounts-desktop.png',full_page=True)
 page.locator('#account-status').select_option('paused');assert page.locator('.account-row').count()==1
 page.locator('#account-status').select_option('all');page.get_by_role('button',name='Paid access',exact=True).click();assert page.locator('.account-row').count()==3
 page.locator('#search').fill('no matching name');assert page.locator('.empty-state').count()>=1
 page.locator('#search').fill('');page.get_by_role('button',name='All accounts',exact=True).click()
 page.locator('[data-edit-account]').first.click();page.locator('#edit-dialog').wait_for(state='visible')
 assert page.locator('#edit-form [name=label]').input_value()!=''
 page.locator('#edit-cancel').click();assert not page.locator('#edit-dialog').is_visible()
 page.set_viewport_size({'width':320,'height':740});assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth');page.set_viewport_size({'width':390,'height':844});page.screenshot(path='/tmp/dashboard-accounts-mobile.png',full_page=True)
 assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'), 'mobile horizontal overflow'
 page.get_by_role('button',name='Overview',exact=False).first.click();page.screenshot(path='/tmp/dashboard-overview-mobile.png',full_page=True)
 assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
 page.emulate_media(reduced_motion='reduce');assert page.locator('.welcome-orbit>span').last.evaluate('(el)=>getComputedStyle(el).animationName')=='none'
 page.locator('[data-view=profiles]').first.click();assert page.locator('#xray-form').is_visible()
 page.locator('#vless-template').click();assert 'outbounds' in page.locator('textarea[name=config]').input_value()
 page.locator('#validate-import').click()
 page.locator('[data-view=activity]').first.click();assert page.locator('#audit-list .audit-row').count()>0
 snapshot=page.request.get('http://127.0.0.1:8088/admin/api/state').json();pending=[]
 page.route('**/admin/api/state',lambda route:pending.append(route))
 page.evaluate('void refresh()');page.wait_for_timeout(150)
 assert pending,'refresh not intercepted'
 page.locator('#logout-mobile').click();page.locator('#login-panel').wait_for(state='visible');page.wait_for_timeout(100)
 pending[0].fulfill(status=200,content_type='application/json',body=json.dumps(snapshot));page.wait_for_timeout(200)
 assert page.locator('#workspace').is_hidden()
 assert not errors,errors
 print(json.dumps({'desktop':'passed','mobile_390':'passed','filters':'passed','details_persist_refresh':'passed','editor':'passed','reduced_motion':'passed','import_template':'passed','xss_label_escaped':'passed','logout':'passed','javascript_errors':errors}))
 browser.close()
