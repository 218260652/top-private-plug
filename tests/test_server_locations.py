import json
import tempfile
import unittest
from pathlib import Path
from backend.store import Store,Fault
from backend import xray,server_locations
from tests.test_xray import config

class ServerLocationTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.store=Store(Path(self.temp.name)/'db')
  self.profile=xray.save(self.store,{'name':'Assigned server','carrier':'MTN','config':config()})
 def tearDown(self):self.store.close();self.temp.cleanup()
 def evidence(self,**updates):
  data=dict(display_name='South Africa 1',country='ZA',verified_at='2026-11-30',exit_ip='8.8.8.8',evidence=json.dumps(dict(source_1='Fixture source A',source_2='Fixture source B',provider='Fixture only',result='Test evidence, not a real ZA assertion')),conflict=False);data.update(updates);return data
 def test_unknown_by_default_and_metadata_never_changes_assignments(self):
  self.assertFalse(self.profile['location']['verified'])
  issued=self.store.issue(dict(label='Test',kind='trial',carrier='MTN',profile_ids=[self.profile['id']],duration_seconds=3600,quota_bytes=1000000))
  before=self.store.accounts();version=self.profile['version'];changed=server_locations.save(self.store,self.profile['id'],self.evidence())
  self.assertTrue(changed['location']['verified']);self.assertEqual(changed['version'],version);self.assertEqual(self.store.accounts(),before)
 def test_conflict_is_never_advertised_verified(self):
  changed=server_locations.save(self.store,self.profile['id'],self.evidence(conflict=True));self.assertFalse(changed['location']['verified'])
 def test_require_complete_public_exit_evidence(self):
  for changes in [dict(verified_at=''),dict(exit_ip='192.168.1.1'),dict(evidence='{}'),dict(country='South Africa'),dict(verified_at='2099-01-01')]:
   with self.subTest(changes=changes),self.assertRaises(Fault):server_locations.save(self.store,self.profile['id'],self.evidence(**changes))
 def test_replacement_invalidates_location_and_preserves_identity(self):
  server_locations.save(self.store,self.profile['id'],self.evidence())
  changed=xray.save(self.store,{'name':'Assigned server','carrier':'MTN','config':config()},self.profile['id'])
  self.assertEqual(changed['id'],self.profile['id']);self.assertFalse(changed['location']['verified'])
 def test_schema_upgrade_preserves_existing_records(self):
  self.store.close();self.store=Store(Path(self.temp.name)/'db')
  self.assertEqual(self.store.get_profile(self.profile['id'])['id'],self.profile['id'])

 def test_one_endpoint_cannot_be_advertised_as_two_servers(self):
  server_locations.save(self.store,self.profile['id'],self.evidence())
  duplicate=xray.save(self.store,{'name':'Second import','carrier':'Telkom','config':config()})
  with self.assertRaises(Fault):server_locations.save(self.store,duplicate['id'],self.evidence(display_name='South Africa 2',exit_ip='1.1.1.1'))
  with self.assertRaises(Fault):server_locations.save(self.store,self.profile['id'],self.evidence(country='US'))
