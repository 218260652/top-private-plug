"""Execute production download/install/close orchestration with a controllable verifier.

Android package verification and UI dispatch are adapters; production transfer,
byte verification, cancellation, staging and duplicate-action logic run unchanged.
"""
from pathlib import Path
import shutil,subprocess,tempfile,unittest
JAVA=Path(__file__).resolve().parents[1]/'android/app/src/main/java/za/co/topprivateplug'
def method(source,signature):
 start=source.index(signature);brace=source.index('{',start);end=brace+1;depth=1
 while depth:
  depth+=(source[end]=='{')-(source[end]=='}');end+=1
 return source[start:end]
@unittest.skipUnless(shutil.which('javac'),'Java compiler required')
class UpdateLifecycleTests(unittest.TestCase):
 def test_queued_close_verification_cancel_and_duplicate_installer_actions(self):
  source=(JAVA/'UpdateController.java').read_text()
  harness=r'''package za.co.topprivateplug;
import java.io.*;import java.net.*;import java.security.*;import java.security.cert.Certificate;import java.util.*;import java.util.concurrent.*;import javax.net.ssl.HttpsURLConnection;
public class UpdateController {
 static final Semaphore transfer=new Semaphore(1);
 static byte[] payload=new byte[1024];
 final ExecutorService worker=Executors.newSingleThreadExecutor();
 final Main a;JSONObject release;volatile boolean closed,cancelled,installing,checking,downloading;
 volatile String status="";volatile HttpsURLConnection activeConnection;
 volatile boolean blockVerification;final CountDownLatch entered=new CountDownLatch(1),resume=new CountDownLatch(1);
 int verifications,handoffs;
 UpdateController(File root)throws Exception{a=new Main(root);release=new JSONObject().put("apk_url","https://fixture.example/update.apk").put("size",(long)payload.length).put("sha256",hex(MessageDigest.getInstance("SHA-256").digest(payload)));}
 static class JSONObject {final Map<String,Object> data=new HashMap<>();JSONObject put(String k,Object v){data.put(k,v);return this;}String getString(String k){return (String)data.get(k);}long getLong(String k){return (Long)data.get(k);}}
 static class Prefs {String hash="";Prefs edit(){return this;}Prefs putString(String key,String value){hash=value;return this;}void apply(){}}
 static class Main {final File root;final UI handler=new UI();final Prefs prefs=new Prefs();Main(File root){this.root=root;root.mkdirs();}File getFilesDir(){return root;}void message(String m){}}
 static class UI {final Queue<Runnable> tasks=new ConcurrentLinkedQueue<>();void post(Runnable r){tasks.add(r);}void drain(){Runnable r;while((r=tasks.poll())!=null)r.run();}}
 static class Connection extends HttpsURLConnection {Connection()throws Exception{super(new URL("https://fixture.example"));}public void disconnect(){}public boolean usingProxy(){return false;}public void connect(){}public int getResponseCode(){return 200;}public InputStream getInputStream(){return new ByteArrayInputStream(payload);}public String getCipherSuite(){return "fixture";}public Certificate[] getLocalCertificates(){return null;}public Certificate[] getServerCertificates(){return null;}}
 void paint(){}boolean available(){return true;}boolean ready(){return apk().isFile()&&release.getString("sha256").equals(a.prefs.hash);}File apk(){return new File(a.root,"updates/pilot.apk");}
 void validate(JSONObject selected){}HttpsURLConnection open(String url)throws Exception{activeConnection=new Connection();return activeConnection;}
 void disconnectActive(){if(activeConnection!=null)activeConnection.disconnect();}
 void verifyApk(File f,JSONObject selected)throws Exception {verifications++;if(blockVerification){entered.countDown();if(!resume.await(3,TimeUnit.SECONDS))throw new IOException("Test verifier timeout");}}
 void handoff(){handoffs++;}
 static String hex(byte[] b){StringBuilder s=new StringBuilder();for(byte v:b)s.append(String.format("%02x",v&255));return s.toString();}
 static void check(boolean b,String detail){if(!b)throw new AssertionError(detail);}
 void idle()throws Exception{worker.submit(()->{}).get(3,TimeUnit.SECONDS);}
 void finish()throws Exception{worker.shutdown();check(worker.awaitTermination(3,TimeUnit.SECONDS),"Worker leaked");}
 public static void main(String[] args)throws Exception{
  File root=new File(args[0]);
  UpdateController queued=new UpdateController(new File(root,"queued"));CountDownLatch blocked=new CountDownLatch(1),unblock=new CountDownLatch(1);
  queued.worker.execute(()->{blocked.countDown();try{unblock.await();}catch(Exception ignored){}});blocked.await();queued.download();check(transfer.availablePermits()==0,"Download did not reserve transfer");queued.close();unblock.countDown();check(queued.worker.awaitTermination(3,TimeUnit.SECONDS),"Closed worker leaked");check(transfer.availablePermits()==1,"Activity destruction leaked transfer permit");check(!queued.apk().exists(),"Destroyed activity staged an APK");
  UpdateController cancelled=new UpdateController(new File(root,"cancelled"));cancelled.blockVerification=true;cancelled.download();check(cancelled.entered.await(3,TimeUnit.SECONDS),"Verifier did not start");cancelled.cancel();cancelled.resume.countDown();cancelled.finish();cancelled.a.handler.drain();check(!cancelled.apk().exists(),"Cancellation during verification staged an APK");check(cancelled.handoffs==0,"Cancelled download launched installer");check(transfer.availablePermits()==1,"Cancelled download leaked transfer permit");
  UpdateController normal=new UpdateController(new File(root,"normal"));normal.download();normal.idle();check(normal.apk().isFile(),"Verified APK was not staged");normal.a.handler.drain();normal.idle();check(normal.installing,"Installer gate opened before UI handoff");normal.install();normal.idle();check(normal.verifications==2,"Duplicate tap scheduled another verification");normal.a.handler.drain();check(normal.handoffs==1&&!normal.installing,"Installer handoff duplicated or gate stuck");normal.close();normal.finish();
  UpdateController destroyed=new UpdateController(new File(root,"destroyed"));destroyed.download();destroyed.idle();destroyed.a.handler.drain();destroyed.idle();destroyed.close();destroyed.a.handler.drain();destroyed.finish();check(destroyed.handoffs==0,"Destroyed activity launched installer");
 }
'''
  harness+='\n'.join(method(source,s) for s in ('    void download(){','    void install(){','    synchronized void cancel(){','    synchronized void close(){'))+'\n}\n'
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'UpdateController.java';f.write_text(harness)
   result=subprocess.run(['javac','-d',tmp,str(f),str(JAVA/'UpdateFile.java')],capture_output=True,text=True,timeout=30)
   self.assertEqual(result.returncode,0,result.stderr)
   result=subprocess.run(['java','-cp',tmp,'za.co.topprivateplug.UpdateController',str(Path(tmp)/'files')],capture_output=True,text=True,timeout=20)
   self.assertEqual(result.returncode,0,result.stderr)
