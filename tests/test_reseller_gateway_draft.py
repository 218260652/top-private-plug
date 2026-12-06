import json, unittest, uuid
from backend.reseller_gateway_draft import build_gateway,build_client
from backend.store import Fault

def source():
 return {'outbounds':[{'protocol':'vless','settings':{'vnext':[{'address':'supplier.example.com','port':443,'users':[{'id':'b86a1bf2-ec09-490c-ac58-4a6a4852093c','encryption':'none'}]}]},'streamSettings':{'network':'ws','security':'tls','tlsSettings':{'serverName':'supplier.example.com'},'wsSettings':{'path':'/private','headers':{'Host':'private.example.com'}}}}]}

def customer():return {'account_id':str(uuid.uuid4()),'client_id':str(uuid.uuid4())}

class GatewayDraftTests(unittest.TestCase):
 def test_separate_secrets_and_local_ports(self):
  c=customer();supplier=source();g=build_gateway(supplier,[c],'vpn.example.com');client=build_client('vpn.example.com',c['client_id'])
  self.assertNotIn('supplier.example.com',json.dumps(client));self.assertNotIn('b86a1bf2',json.dumps(client));self.assertIn('b86a1bf2',json.dumps(g))
  self.assertEqual(g['inbounds'][0]['listen'],'127.0.0.1');self.assertEqual(g['inbounds'][1]['listen'],'127.0.0.1')
  self.assertEqual(g['routing']['rules'][-1]['outboundTag'],'trojan');self.assertFalse(any(o['protocol']=='freedom' for o in g['outbounds']))
  self.assertFalse(client['streamSettings']['tlsSettings']['allowInsecure'])
 def test_insecure_supplier_and_duplicates_are_rejected(self):
  s=source();s['outbounds'][0]['streamSettings']['tlsSettings']['allowInsecure']=True
  with self.assertRaises(Fault):build_gateway(s,[customer()],'vpn.example.com')
  c=customer()
  with self.assertRaises(Fault):build_gateway(source(),[c,c],'vpn.example.com')
  with self.assertRaises(Fault):build_gateway(source(),[customer()],'127.0.0.1')
  with self.assertRaises(Fault):build_client('vpn.example.com',str(uuid.uuid1()))
 def test_output_does_not_mutate_original(self):
  s=source();before=json.dumps(s,sort_keys=True);build_gateway(s,[customer()],'vpn.example.com');self.assertEqual(before,json.dumps(s,sort_keys=True))
