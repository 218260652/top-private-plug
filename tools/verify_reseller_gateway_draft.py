"""Loopback-only Xray data-path test; no customer/supplier secrets or public ports."""
import copy, json, os, socket, subprocess, tempfile, threading, time, uuid
from pathlib import Path
from backend.reseller_gateway_draft import build_client,build_gateway

XRAY=os.environ.get('XRAY_BIN','xray')
def free_port():
 s=socket.socket();s.bind(('127.0.0.1',0));p=s.getsockname()[1];s.close();return p

def wait_port(port):
 for _ in range(100):
  try:
   with socket.create_connection(('127.0.0.1',port),.1):return
  except OSError:time.sleep(.1)
 raise RuntimeError('Loopback Xray listener did not start')

def main():
 echo_port,supplier_port,gateway_port,client_port=[free_port() for _ in range(4)]
 supplier_id=str(uuid.uuid4());account_id=str(uuid.uuid4());client_id=str(uuid.uuid4())
 upstream={'outbounds':[{'protocol':'vless','settings':{'vnext':[{'address':'supplier.example.com','port':443,'users':[{'id':supplier_id,'encryption':'none'}]}]},'streamSettings':{'network':'ws','security':'tls','tlsSettings':{'serverName':'supplier.example.com'},'wsSettings':{'path':'/supplier'}}}]}
 gateway=build_gateway(upstream,[{'account_id':account_id,'client_id':client_id}],'vpn.example.com',local_port=gateway_port)
 client=build_client('vpn.example.com',client_id)
 rogue_port=free_port()
 # Only the loopback test fixture disables TLS and the private-address block.
 # Production generator does neither, and this is never a deploy configuration.
 gateway['outbounds'][0]['settings']['vnext'][0].update(address='127.0.0.1',port=supplier_port)
 gateway['outbounds'][0]['streamSettings']={'network':'ws','security':'none','wsSettings':{'path':'/supplier'}}
 gateway['routing']['rules']=[r for r in gateway['routing']['rules'] if 'ip' not in r]
 client['settings']['vnext'][0].update(address='127.0.0.1',port=gateway_port)
 client['streamSettings']={'network':'ws','security':'none','wsSettings':{'path':'/data-saver'}}
 supplier={'log':{'loglevel':'debug'},'inbounds':[{'listen':'127.0.0.1','port':supplier_port,'protocol':'vless','settings':{'clients':[{'id':supplier_id}],'decryption':'none'},'streamSettings':{'network':'ws','wsSettings':{'path':'/supplier'}}}], 'outbounds':[{'protocol':'freedom','settings':{'finalRules':[{'action':'allow','network':'tcp','ip':['127.0.0.1/32'],'port':str(echo_port)}]}}]}
 gateway['log']={'loglevel':'debug'}
 customer={'log':{'loglevel':'debug'},'inbounds':[{'listen':'127.0.0.1','port':client_port,'protocol':'socks','settings':{'auth':'noauth'}}],'outbounds':[client]}
 rogue=copy.deepcopy(customer);rogue['inbounds'][0]['port']=rogue_port;rogue['outbounds'][0]['settings']['vnext'][0]['users'][0]['id']=str(uuid.uuid4())
 received=threading.Event()
 listener=socket.socket();listener.bind(('127.0.0.1',echo_port));listener.listen(1);listener.settimeout(15)
 def echo():
  try:
   conn,_=listener.accept();received.set()
   with conn:conn.sendall(conn.recv(4096))
  except OSError:pass
 thread=threading.Thread(target=echo,daemon=True);thread.start();processes=[]
 try:
  with tempfile.TemporaryDirectory() as tmp:
   for index,config in enumerate((supplier,gateway,customer,rogue)):
    filename=Path(tmp)/f'{index}.json';filename.write_text(json.dumps(config))
    check=subprocess.run([XRAY,'run','-test','-config',str(filename)],capture_output=True,text=True,timeout=20)
    if check.returncode:raise RuntimeError('Xray rejected fixture configuration: '+check.stderr+check.stdout)
    processes.append(subprocess.Popen([XRAY,'run','-config',str(filename)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True))
   wait_port(client_port);wait_port(rogue_port)
   # A different UUID must not reach the fixture destination.
   with socket.create_connection(('127.0.0.1',rogue_port),timeout=5) as denied:
    denied.settimeout(2);denied.sendall(b'\x05\x01\x00');assert denied.recv(2)==b'\x05\x00'
    denied.sendall(b'\x05\x01\x00\x01\x7f\x00\x00\x01'+echo_port.to_bytes(2,'big'))
    response=denied.recv(10)
    if response[:2]==b'\x05\x00':
     denied.sendall(b'not-authorized')
     try:assert denied.recv(1)==b''
     except (ConnectionResetError,TimeoutError):pass
   assert not received.wait(.7), 'Unrecognised credential reached the supplier'
   with socket.create_connection(('127.0.0.1',client_port),timeout=10) as s:
    s.settimeout(10);s.sendall(b'\x05\x01\x00');assert s.recv(2)==b'\x05\x00'
    s.sendall(b'\x05\x01\x00\x01\x7f\x00\x00\x01'+echo_port.to_bytes(2,'big'))
    reply=s.recv(10);assert len(reply)>=2 and reply[:2]==b'\x05\x00',repr(reply)
    data=b'isolated-gateway-round-trip';s.sendall(data);assert s.recv(len(data))==data
   print('Unknown customer rejected; loopback customer -> gateway -> supplier fixture -> echo round trip passed')
 finally:
  listener.close()
  for p in processes:p.terminate()
  for p in processes:
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:p.kill();p.wait()
   if p.stdout: print(p.stdout.read()[-12000:])
if __name__=='__main__':main()
