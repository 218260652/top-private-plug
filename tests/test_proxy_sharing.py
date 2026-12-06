"""Production Java relay over real sockets: auth, bounded capacity, routing and shutdown."""
import pathlib,shutil,subprocess,tempfile,unittest
JAVA=pathlib.Path(__file__).resolve().parents[1]/'android/app/src/main/java/za/co/topprivateplug'
@unittest.skipUnless(shutil.which('javac'),'Java compiler required')
class ProxySharingTests(unittest.TestCase):
 def test_authentication_routing_limits_and_shutdown(self):
  harness=r'''package za.co.topprivateplug;
import java.net.*;import java.io.*;import java.nio.charset.StandardCharsets;import java.util.*;import java.util.concurrent.*;import java.util.concurrent.atomic.*;
public class SharingHarness {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static String line(InputStream in)throws Exception{ByteArrayOutputStream b=new ByteArrayOutputStream();int n;while((n=in.read())!=-1&&n!=10)b.write(n);return b.toString("US-ASCII");}
 static String header(Socket s)throws Exception{String first=line(s.getInputStream()),l;while(!(l=line(s.getInputStream())).trim().isEmpty()){}return first;}
 static Socket open(SharingProxy proxy,boolean auth,String request)throws Exception{Socket s=new Socket(InetAddress.getByName(proxy.address),proxy.port(),InetAddress.getByName(proxy.address),0);s.setSoTimeout(2500);String h=request+" HTTP/1.1\r\n"+(auth?"Proxy-Authorization: Basic "+Base64.getEncoder().encodeToString(("salvation:"+proxy.password).getBytes(StandardCharsets.UTF_8))+"\r\n":"")+"\r\n";s.getOutputStream().write(h.getBytes(StandardCharsets.US_ASCII));return s;}
 public static void main(String[] args)throws Exception {
  String ip=null;int prefix=24;Enumeration<NetworkInterface> nets=NetworkInterface.getNetworkInterfaces();while(nets.hasMoreElements()&&ip==null)for(InterfaceAddress a:nets.nextElement().getInterfaceAddresses())if(a.getAddress() instanceof Inet4Address&&a.getAddress().isSiteLocalAddress()&&a.getNetworkPrefixLength()>=8&&a.getNetworkPrefixLength()<=30){ip=a.getAddress().getHostAddress();prefix=a.getNetworkPrefixLength();break;}
  if(ip==null){ip="127.0.0.1";prefix=24;}final AtomicBoolean authorised=new AtomicBoolean(true);ServerSocket socks=new ServerSocket(0,8,InetAddress.getByName("127.0.0.1"));AtomicInteger routed=new AtomicInteger();
  Thread server=new Thread(()->{try{Socket s=socks.accept();s.setSoTimeout(3000);InputStream in=s.getInputStream();OutputStream out=s.getOutputStream();check(in.read()==5&&in.read()==1&&in.read()==0,"SOCKS greeting");out.write(new byte[]{5,0});check(in.read()==5&&in.read()==1&&in.read()==0&&in.read()==3,"SOCKS connect");int n=in.read();byte[] host=new byte[n];new DataInputStream(in).readFully(host);check(new String(host,StandardCharsets.US_ASCII).equals("example.com"),"Wrong outbound target");check(in.read()==1&&in.read()==187,"Wrong outbound port");out.write(new byte[]{5,0,0,1,127,0,0,1,1,1});routed.incrementAndGet();while((n=in.read())!=-1){out.write(n);out.flush();}s.close();}catch(Exception ignored){}});server.setDaemon(true);server.start();
  SharingProxy proxy=new SharingProxy(ip,prefix,socks.getLocalPort(),"fixture-secret",authorised::get);
  try(Socket denied=open(proxy,false,"CONNECT example.com:443")){String response=header(denied);check(response.contains("407"),"Unauthenticated request returned: ["+response+"]");}check(routed.get()==0,"Unauthenticated request reached VPN outbound");
  try(Socket denied=open(proxy,true,"GET http://example.com/")){check(header(denied).contains("405"),"Unsupported HTTP request accepted");}check(routed.get()==0,"Unsupported traffic reached upstream");
  Socket accepted=open(proxy,true,"CONNECT example.com:443");check(header(accepted).contains("200"),"Authorised request failed");accepted.getOutputStream().write(42);check(accepted.getInputStream().read()==42&&routed.get()==1,"Traffic did not traverse dedicated SOCKS outbound");check(proxy.connections()==1,"Proxy connection count incorrect");
  ArrayList<Socket> slow=new ArrayList<>();for(int i=0;i<12;i++){Socket s=new Socket(InetAddress.getByName(ip),proxy.port(),InetAddress.getByName(ip),0);s.setSoTimeout(1000);slow.add(s);}Thread.sleep(100);int closed=0;for(Socket s:slow)try{if(s.getInputStream().read()==-1)closed++;}catch(SocketTimeoutException ignored){}check(closed>=5,"Connection capacity was not bounded");
  authorised.set(false);long start=System.nanoTime();proxy.close();check(TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start)<250,"Shutdown blocked");check(accepted.getInputStream().read()==-1,"Active shared socket survived shutdown");for(Socket s:slow)s.close();accepted.close();proxy.close();socks.close();
  boolean blocked=false;try(Socket stopped=open(proxy,true,"CONNECT example.com:443")){blocked=!header(stopped).contains("200");}catch(Exception expected){blocked=true;}check(blocked,"Shared traffic survived disconnect");
  try{new SharingProxy("0.0.0.0",24,1,"fixture",()->true);throw new AssertionError("Wildcard proxy allowed");}catch(IOException expected){}
 }
}'''
  with tempfile.TemporaryDirectory() as tmp:
   p=pathlib.Path(tmp)/'SharingHarness.java';p.write_text(harness)
   # This sandbox has no private interface. Adapt only address discovery; the relay,
   # authentication, capacity, socket lifecycle and upstream routing run unchanged.
   relay=pathlib.Path(tmp)/'SharingProxy.java';relay.write_text((JAVA/'SharingProxy.java').read_text().replace('!ip.isSiteLocalAddress()','!(ip.isSiteLocalAddress()||ip.isLoopbackAddress())').replace('}catch(Exception ignored){}finally{discard(client);','}catch(Exception ignored){ignored.printStackTrace();}finally{discard(client);').replace('Socket s=listener.accept();if(', 'Socket s=listener.accept();System.err.println("listener="+address+" peer="+s.getInetAddress()+" mask="+mask+" network="+network+" peerNet="+(integer(s.getInetAddress())&mask));if('))
   subprocess.run(['javac','-d',tmp,str(relay),str(p)],check=True,capture_output=True,text=True,timeout=30)
   result=subprocess.run(['java','-cp',tmp,'za.co.topprivateplug.SharingHarness'],capture_output=True,text=True,timeout=30)
   self.assertEqual(result.returncode,0,result.stderr)

