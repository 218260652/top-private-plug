"""Local-only fixture server for admin browser verification. Never used in production."""
import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiohttp import web
from backend.store import Store
from backend.app import create_app
from backend import xray
from tests.test_control import device,proof
from tests.test_api import imported_config
now=int(time.time());path=Path('/tmp/dashboard-preview.sqlite');path.unlink(missing_ok=True)
s=Store(path,lambda:now);s.bootstrap('admin','Preview password only 2026!')
p=xray.save(s,dict(name='South Africa · Primary',carrier='MTN',config=imported_config(),enabled=True))
fixtures=[('Family shared trial','trial',3,2,12400000000,20000000000,'active'),('Monthly premium','paid',1,1,15900000000,25000000000,'active'),('Weekend trial','trial',5,0,2800000000,5000000000,'active'),('New customer','paid',0,0,0,10000000000,'pending'),('Test paused access','trial',2,1,800000000,3000000000,'paused'),('<img src=x onerror=alert(1)>','paid',1,0,900000000,2000000000,'active')]
for label,kind,count,live,used,quota,status in fixtures:
 item=s.issue(dict(label=label,kind=kind,carrier='MTN',profile_ids=[p['id']],duration_seconds=7*86400,quota_bytes=quota))
 for i in range(count):
  private,public=device();a=s.activate(dict(proof(s,private,public,'activate'),code=item['code']))
  if i<live:xray.connect(s,a['token'],dict(proof(s,private,public,'connect'),profile_id=p['id']))
 with s.db() as db:
  db.execute('UPDATE accounts SET used=? WHERE id=?',(used,item['account']['id']))
  if used:db.execute('INSERT INTO usage(account,at,up,down) VALUES(?,?,?,?)',(item['account']['id'],now//60*60,used//4,used-used//4))
 if status=='paused':s.update_account(item['account']['id'],dict(access_state='paused'))
web.run_app(create_app(s,'http://127.0.0.1:8088',False),host='127.0.0.1',port=8088,print=None)
