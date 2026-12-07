import tempfile, unittest, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from aiohttp.test_utils import TestClient, TestServer
from backend.store import Store, Fault
from backend.resellers import Resellers
from backend.app import create_app
from backend import xray

class ResellerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.now=1800000000
        self.store=Store(Path(self.tmp.name)/'test.db',clock=lambda:self.now)
        self.store.bootstrap('admin','a secure admin password')
        self.r=Resellers(self.store)
        self.a=self.r.create(dict(username='alice',password='a secure reseller password',display_name='Alice',account_limit=1))['id']
        self.b=self.r.create(dict(username='bob',password='a secure reseller password',display_name='Bob',account_limit=2))['id']
        config={'outbounds':[{'protocol':'trojan','settings':{'servers':[{'address':'vpn.example.com','port':443,'password':'private-server-secret'}]},'streamSettings':{'network':'tcp','security':'tls','tlsSettings':{'serverName':'vpn.example.com'}}}]}
        profile=xray.save(self.store,{'name':'MTN','carrier':'MTN','config':config,'enabled':True})
        os.environ['RESELLER_MTN_PROFILE_ID']=profile['id']
        self.addCleanup(os.environ.pop,'RESELLER_MTN_PROFILE_ID',None)
        self.client=TestClient(TestServer(create_app(self.store,'https://test.example',False)));await self.client.start_server()
        self.h={'Origin':'https://test.example','X-TPP-Request':'1'}
    async def asyncTearDown(self): await self.client.close();self.tmp.cleanup()
    def data(self,kind='paid'):
        return dict(label='Customer',carrier='MTN',kind=kind,duration_seconds=86400,quota_bytes=1000000000)
    async def test_cap_delete_and_expiry(self):
        one=self.r.issue(self.a,self.data('trial'))['account']['id']
        with self.assertRaises(Fault):self.r.issue(self.a,self.data())
        self.r.delete(self.a,one)
        two=self.r.issue(self.a,self.data())['account']['id']
        with self.store.db() as db:db.execute('UPDATE accounts SET activated=?,expires=? WHERE id=?',(self.now-100,self.now-1,two))
        self.assertEqual(self.r.listing()[1]['used_slots'],0)
        self.r.issue(self.a,self.data())
        with self.assertRaises(Fault):self.r.update(self.a,two,{'extend_seconds':86400})
        with self.assertRaises(Fault):self.store.update_account(two,{'extend_seconds':86400})
    async def test_tenant_boundary_and_auth(self):
        aid=self.r.issue(self.a,self.data())['account']['id']
        self.assertEqual(self.r.state(self.b)['accounts'],[])
        with self.assertRaises(Fault):self.r.delete(self.b,aid)
        with self.assertRaises(Fault):self.r.update(self.b,aid,{'access_state':'paused'})
        response=await self.client.post('/reseller/api/login',headers=self.h,json={'username':'alice','password':'a secure reseller password'});self.assertEqual(response.status,200)
        state=await (await self.client.get('/reseller/api/state')).json()
        self.assertNotIn('profile_ids',state['accounts'][0]);self.assertNotIn('private-server-secret',str(state))
        response=await self.client.get('/admin/api/state');self.assertEqual(response.status,401)
        response=await self.client.post('/reseller/api/accounts',json=self.data());self.assertEqual(response.status,403)
        self.r.edit(self.a,{'enabled':False})
        response=await self.client.get('/reseller/api/state');self.assertEqual(response.status,401)
    async def test_reseller_code_creation(self):
        response=await self.client.post('/reseller/api/login',headers=self.h,json={'username':'alice','password':'a secure reseller password'})
        self.assertEqual(response.status,200)
        response=await self.client.post('/reseller/api/accounts',headers=self.h,json=self.data())
        self.assertEqual(response.status,201)
        self.assertEqual(self.r.state(self.a)['used_slots'],1)
    async def test_simultaneous_creation_is_atomic(self):
        def create(_):
            try:self.r.issue(self.a,self.data());return True
            except Fault:return False
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(create,range(2)))
        self.assertEqual(sum(results),1)
    async def test_limit_enforced(self):
        for n in [0,201]:
            with self.assertRaises(Fault):self.r.edit(self.a,{'account_limit':n})
        a=self.r.issue(self.a,self.data())['account']['id']
        self.r.update(self.a,a,{'access_state':'paused'})
        self.assertEqual(self.r.count(self.store_connection(),self.a),1)
    def store_connection(self):
        import sqlite3
        db=sqlite3.connect(self.store.path);db.row_factory=sqlite3.Row;self.addCleanup(db.close);return db
