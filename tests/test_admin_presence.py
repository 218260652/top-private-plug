"""Account-card telemetry reflects shared trials, paid devices and lease expiry."""
import tempfile,unittest
from pathlib import Path
from backend.store import Store
from backend import xray
from tests.test_control import device,proof
from tests.test_api import imported_config

class AdminPresenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.clock=[1800000000]
        self.store=Store(Path(self.tmp.name)/'presence.sqlite',lambda:self.clock[0])
        self.profile=xray.save(self.store,dict(name='Telemetry fixture',carrier='MTN',config=imported_config(),enabled=True))
    def tearDown(self):self.store.close();self.tmp.cleanup()
    def issue(self,kind):
        return self.store.issue(dict(label=kind,kind=kind,carrier='MTN',profile_ids=[self.profile['id']],duration_seconds=3600,quota_bytes=1000000000))
    def activate(self,item):
        private,public=device();data=self.store.activate(dict(proof(self.store,private,public,'activate'),code=item['code']))
        return private,public,data['token']
    def connect(self,identity):
        private,public,token=identity
        return xray.connect(self.store,token,dict(proof(self.store,private,public,'connect'),profile_id=self.profile['id']))
    def row(self,item):return next(a for a in self.store.accounts() if a['id']==item['account']['id'])
    def test_shared_trial_registered_live_and_used_are_independent(self):
        item=self.issue('trial');identities=[self.activate(item) for _ in range(3)]
        leases=[self.connect(i) for i in identities[:2]]
        xray.heartbeat(self.store,identities[0][2],dict(lease=leases[0]['lease'],up=2000000,down=7000000))
        row=self.row(item)
        self.assertEqual((row['device_count'],row['registered_devices'],row['connected_devices']),(3,3,2))
        self.assertEqual((row['used'],row['uploaded_bytes'],row['downloaded_bytes']),(9000000,2000000,7000000))
        self.assertTrue(row['online']);self.assertEqual(row['last_seen_at'],self.clock[0])
        self.assertNotIn('key',row);self.assertNotIn('code_hash',row);self.assertNotIn('device_key',row)
        self.clock[0]+=30
        row=self.row(item);self.assertEqual(row['connected_devices'],0);self.assertFalse(row['online']);self.assertEqual(row['registered_devices'],3)
        self.connect(identities[2]);self.assertEqual(self.row(item)['connected_devices'],1)
    def test_disconnect_and_reset_preserve_usage(self):
        item=self.issue('trial');identity=self.activate(item);lease=self.connect(identity)
        xray.heartbeat(self.store,identity[2],dict(lease=lease['lease'],up=500,down=700))
        xray.disconnect(self.store,identity[2],dict(lease=lease['lease']))
        row=self.row(item);self.assertEqual((row['registered_devices'],row['connected_devices'],row['used']),(1,0,1200))
        self.store.update_account(item['account']['id'],dict(reset_device=True))
        row=self.row(item);self.assertEqual((row['registered_devices'],row['connected_devices'],row['used']),(0,0,1200))
    def test_paid_counts_one_and_non_active_accounts_are_not_live(self):
        item=self.issue('paid');self.assertEqual(self.row(item)['registered_devices'],0)
        identity=self.activate(item);self.connect(identity)
        row=self.row(item);self.assertEqual((row['registered_devices'],row['connected_devices']),(1,1))
        self.assertEqual(self.store.account(item['account']['id'])['connected_devices'],1)
        self.store.update_account(item['account']['id'],dict(access_state='paused'))
        row=self.row(item);self.assertEqual(row['connected_devices'],0);self.assertFalse(row['online'])
        self.assertFalse(self.store.account(item['account']['id'])['online'])
    def test_duplicate_legacy_lease_is_not_a_second_paid_device(self):
        item=self.issue('paid');identity=self.activate(item);self.connect(identity)
        with self.store.db() as db:
            db.execute('INSERT INTO sessions(id,account,profile,version,slot,started,seen) VALUES(?,?,?,?,?,?,?)',('fixture',item['account']['id'],self.profile['id'],1,123,self.clock[0],self.clock[0]))
        self.assertEqual(self.row(item)['connected_devices'],1)
        self.clock[0]+=31
        with self.store.db() as db:db.execute('UPDATE sessions SET seen=? WHERE id=?',(self.clock[0],'fixture'))
        self.assertEqual(self.row(item)['connected_devices'],1)
    def test_stale_or_unregistered_trial_lease_is_not_counted(self):
        item=self.issue('trial');identity=self.activate(item);self.connect(identity)
        with self.store.db() as db:db.execute('DELETE FROM trial_devices WHERE account=?',(item['account']['id'],))
        row=self.row(item);self.assertEqual((row['registered_devices'],row['connected_devices']),(0,0))
