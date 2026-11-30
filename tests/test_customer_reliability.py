"""Execute production dialog and lease-release methods with controlled adapters."""
from pathlib import Path
import shutil,subprocess,tempfile,unittest
from tests.test_android_lifecycle import method
ROOT=Path(__file__).resolve().parents[1];JAVA=ROOT/'android/app/src/main/java/za/co/topprivateplug'

@unittest.skipUnless(shutil.which('javac'),'JDK required')
class CustomerReliabilityTests(unittest.TestCase):
    def test_activation_ok_is_clickable_while_activation_callback_is_busy(self):
        source=(JAVA/'MainActivity.java').read_text();start=source.index('    void activationSuccess(){');end=source.index('    boolean balanceFresh()',start)
        harness='''package za.co.topprivateplug;
class AlertDialog {
 boolean dismissed;void dismiss(){dismissed=true;}
 interface Click {void onClick(AlertDialog d,int button);}
 static Builder latest;static int shows;
 static class Builder {
  Click click;AlertDialog dialog;
  Builder(Object owner){}Builder setTitle(String t){return this;}Builder setMessage(String m){return this;}
  Builder setPositiveButton(String text,Click listener){if(!text.equals("OK"))throw new AssertionError();click=listener;return this;}
  AlertDialog show(){latest=this;shows++;return dialog=new AlertDialog();}
 }
}
public class DialogHarness {
 boolean busy=true,finishing,destroyed;boolean isFinishing(){return finishing;}boolean isDestroyed(){return destroyed;}
 public static void main(String[] args){
  DialogHarness h=new DialogHarness();h.activationSuccess();
  if(AlertDialog.shows!=1||AlertDialog.latest.click==null)throw new AssertionError();
  AlertDialog.latest.click.onClick(AlertDialog.latest.dialog,0);
  if(!AlertDialog.latest.dialog.dismissed||!h.busy)throw new AssertionError("dialog depended on network busy state");
  h.finishing=true;h.activationSuccess();h.finishing=false;h.destroyed=true;h.activationSuccess();
  if(AlertDialog.shows!=1)throw new AssertionError("dialog opened after activity destruction");
 }
'''+source[start:end]+'}'
        self.run_java('DialogHarness',harness)

    def test_lease_release_is_async_once_and_does_not_hold_cleanup(self):
        source=(JAVA/'TunnelService.java').read_text()
        harness='''package za.co.topprivateplug;
import java.util.concurrent.*;import java.util.concurrent.atomic.*;import org.json.JSONObject;
class Api {
 static CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);static AtomicInteger requests=new AtomicInteger();
 Api leaseReleaseClient(){return this;}void request(String path,org.json.JSONObject data,boolean auth)throws Exception{
  requests.incrementAndGet();entered.countDown();release.await();
 }
}
public class ReleaseHarness {
 String xrayLease="test-lease";Api activeApi=new Api();final AtomicBoolean releasingLease=new AtomicBoolean(false);
 public static void main(String[] args)throws Exception{
  ReleaseHarness h=new ReleaseHarness();long start=System.nanoTime();h.releaseLeaseAsync();
  if((System.nanoTime()-start)/1000000>250)throw new AssertionError("local stop waited for backend");
  if(!Api.entered.await(2,TimeUnit.SECONDS))throw new AssertionError();
  h.releaseLeaseAsync();if(Api.requests.get()!=1)throw new AssertionError("duplicate release");
  Api.release.countDown();
 }
'''+method(source,'releaseLeaseAsync')+'}'
        self.run_java('ReleaseHarness',harness,{'org/json/JSONObject.java':'package org.json;public class JSONObject {public JSONObject put(String k,Object v){return this;}}'})

    def run_java(self,name,source,extra=None):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/(name+'.java');p.write_text(source)
            for name2,body in (extra or {}).items():
                f=root/name2;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(body)
            result=subprocess.run(['javac','-d',temp]+[str(f) for f in root.rglob('*.java')],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run(['java','-cp',temp,'za.co.topprivateplug.'+name],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
