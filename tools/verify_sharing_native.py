import argparse,datetime,http.server,json,select,socket,socketserver,ssl,subprocess,threading,time,tempfile
from pathlib import Path
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
parser=argparse.ArgumentParser(description="Verify production sharing routing and quota counters against a local HTTPS fixture")
parser.add_argument('--xray',required=True,type=Path);parser.add_argument('--json-jar',required=True,type=Path);parser.add_argument('--javac',default='javac');parser.add_argument('--report',type=Path)
args=parser.parse_args();temporary=tempfile.TemporaryDirectory();root=Path(temporary.name);source=Path(__file__).resolve().parents[1];(root/'classes').mkdir()
subprocess.run([args.javac,'-cp',str(args.json_jar),'-d',str(root/'classes'),str(source/'tools/SharingConfigHarness.java'),str(source/'android/app/src/main/java/za/co/topprivateplug/TunnelConfig.java'),str(source/'android/app/src/main/java/za/co/topprivateplug/ControlPolicy.java')],check=True,capture_output=True)
key=rsa.generate_private_key(public_exponent=65537,key_size=2048);name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'fixture.example')]);now=datetime.datetime.now(datetime.timezone.utc)
cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1)).not_valid_after(now+datetime.timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.DNSName('fixture.example')]),critical=False).add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True).sign(key,hashes.SHA256());(root/'fixture.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM));(root/'fixture-key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));(root/'fixture-key.pem').chmod(0o600)
class HTTPS(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.send_header('Content-Length','15');self.end_headers();self.wfile.write(b'fixture success')
 def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),HTTPS);context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(root/'fixture.pem',root/'fixture-key.pem');server.socket=context.wrap_socket(server.socket,server_side=True);threading.Thread(target=server.serve_forever,daemon=True).start()
requests=[]
class Proxy(socketserver.BaseRequestHandler):
 def handle(self):
  try:
   self.request.settimeout(5);header=b''
   while not header.endswith(b'\r\n\r\n'):
    b=self.request.recv(1)
    if not b:return
    header+=b
    if len(header)>8192:return
   first=header.split(b'\r\n')[0];requests.append(first.decode())
   if first not in (b'CONNECT fixture.example:443 HTTP/1.1',b'CONNECT 203.0.113.10:443 HTTP/1.1'):return
   with socket.create_connection(('127.0.0.1',server.server_port)) as upstream:
    self.request.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
    while True:
     ready,_,_=select.select([self.request,upstream],[],[],5)
     if not ready:return
     for source in ready:
      data=source.recv(16384)
      if not data:return
      (upstream if source is self.request else self.request).sendall(data)
  except (OSError,ValueError):pass
proxy=socketserver.ThreadingTCPServer(('127.0.0.1',0),Proxy);proxy.daemon_threads=True;threading.Thread(target=proxy.serve_forever,daemon=True).start()
ports=[]
for _ in range(3):
 with socket.socket() as s:s.bind(('127.0.0.1',0));ports.append(s.getsockname()[1])
api,control,sharing=ports
config={'log':{'loglevel':'none'},'dns':{'hosts':{'fixture.example':'203.0.113.10'},'servers':[]},'inbounds':[{'tag':'tun-inbound','protocol':'tun','settings':{'name':'tpp0'}}],'outbounds':[{'tag':'trojan','protocol':'http','settings':{'servers':[{'address':'127.0.0.1','port':proxy.server_address[1]}]}},{'tag':'block','protocol':'blackhole'}],'stats':{},'policy':{'system':{'statsOutboundUplink':True,'statsOutboundDownlink':True}},'routing':{'rules':[]}}
base=root/'fixture-base.json';base.write_text(json.dumps(config));r=subprocess.run(['java','-cp',str(root/'classes')+':'+str(args.json_jar),'za.co.topprivateplug.SharingConfigHarness',str(base),str(control),str(sharing)],capture_output=True,text=True,check=True)
c=json.loads(r.stdout);c['inbounds']=[i for i in c['inbounds'] if i['tag']!='tun-inbound'];c['inbounds'].append({'tag':'api','listen':'127.0.0.1','port':api,'protocol':'dokodemo-door','settings':{'address':'127.0.0.1'}});c['api']={'tag':'api','services':['StatsService']};c['routing']['rules'].insert(0,{'type':'field','inboundTag':['api'],'outboundTag':'api'});f=root/'fixture-sharing.json';f.write_text(json.dumps(c));subprocess.run([str(args.xray),'run','-test','-config',str(f)],check=True,capture_output=True);process=subprocess.Popen([str(args.xray),'run','-config',str(f)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 time.sleep(.5)
 response=subprocess.run(['curl','--proxy','socks5h://127.0.0.1:'+str(sharing),'--noproxy','','--max-time','10','--fail','--silent','--cacert',str(root/'fixture.pem'),'https://fixture.example/'],capture_output=True)
 if response.returncode or response.stdout!=b'fixture success':raise RuntimeError('Fixture shared HTTPS failed: '+str(response.returncode))
 prior=len(requests)
 for port,url in [(sharing,'https://127.0.0.1:'+str(server.server_port)),(control,'https://fixture.example/')]:
  denied=subprocess.run(['curl','--proxy',('socks5h' if port==sharing else 'http')+'://127.0.0.1:'+str(port),'--noproxy','','--max-time','3','--fail','--silent',url],capture_output=True)
  if not denied.returncode:raise RuntimeError('Blocked route escaped')
 if len(requests)!=prior:raise RuntimeError('Blocked route reached sharing outbound')
 stats=subprocess.run([str(args.xray),'api','statsquery','--server=127.0.0.1:'+str(api)],capture_output=True,text=True,check=True);values=json.loads(stats.stdout).get('stat',[])
 totals={direction:sum(int(s.get('value',0)) for s in values if s.get('name')=='outbound>>>trojan>>>traffic>>>'+direction) for direction in ('uplink','downlink')}
 if not all(v>0 for v in totals.values()):raise RuntimeError('Shared traffic missing from quota outbound')
 result={'fixture':'local HTTPS via assigned outbound tag; not a real country test','https':True,'private_destinations_blocked':True,'control_proxy_isolated':True,'quota_counters':totals};print(json.dumps(result,indent=2))
 if args.report:args.report.write_text(json.dumps(result,indent=2))
finally:
 process.terminate();process.wait(timeout=3);server.shutdown();proxy.shutdown();temporary.cleanup()
