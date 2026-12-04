"""Exercise executable update trust boundaries and all advertised purchase variants."""
from pathlib import Path
import shutil, subprocess, tempfile, unittest
JAVA=Path(__file__).resolve().parents[1]/'android/app/src/main/java/za/co/topprivateplug'
@unittest.skipUnless(shutil.which('javac'),'JDK required; explicitly run in CI')
class PremiumPolicyTests(unittest.TestCase):
 def test_update_sources_and_purchase_variants(self):
  source='''package za.co.topprivateplug;
import java.net.URLDecoder;
public class PremiumHarness {
 public static void main(String[] args)throws Exception {
  int[][] wanted={{50,30,7},{100,50,30},{135,80,30},{200,120,30}};
  for(String network:new String[]{"MTN","Telkom","Cell C"})for(int i=0;i<4;i++){
   PlanCatalog.Plan p=PlanCatalog.PLANS[i];if(p.gigabytes!=wanted[i][0]||p.rand!=wanted[i][1]||p.days!=wanted[i][2])throw new AssertionError("Plan mismatch");
   String selection=p.gigabytes+" GB • R"+p.rand+" • "+p.days+" days",url=PurchaseRequest.url(false,selection,network,null),decoded=URLDecoder.decode(url,"UTF-8");
   if(!url.startsWith("https://wa.me/27810089597?text=")||!decoded.contains(selection)||!decoded.contains("Network: "+network))throw new AssertionError(url);
  }
  for(int contact=0;contact<2;contact++) {
   String phone=contact==0?"27810089597":"27735076076";
   if(!PurchaseRequest.supportUrl(contact,"Cell C",null).startsWith("https://wa.me/"+phone+"?text=") || !PurchaseRequest.url(contact,false,"30 days","Cell C",null).startsWith("https://wa.me/"+phone+"?text="))throw new AssertionError("Incorrect contact");
  }
  for(String network:new String[]{"MTN","Telkom","Cell C"})if(!URLDecoder.decode(PurchaseRequest.supportUrl(network,null),"UTF-8").contains("Network: "+network))throw new AssertionError("Support network");
  TrafficMeter meter=new TrafficMeter();meter.sample(true,0,0,0);for(int t=1000;t<6000;t+=1000)meter.sample(true,0,0,t);meter.sample(true,6000000,12000000,6000);
  if(Math.abs(meter.uploadMbps-8)>0.0001||Math.abs(meter.downloadMbps-16)>0.0001)throw new AssertionError("Batched counter rate");
  meter.sample(true,6000000,12000000,7000);if(meter.downloadMbps!=16)throw new AssertionError("Hold latest measurement");
  meter.sample(true,6000000,12000000,19000);if(meter.downloadMbps!=0)throw new AssertionError("Stale rate");meter.sample(false,0,0,20000);if(meter.uploadMbps!=0)throw new AssertionError("Disconnected rate");
  if(!URLDecoder.decode(PurchaseRequest.supportUrl("Telkom",null),"UTF-8").contains("I need help"))throw new AssertionError("Support request");
  String good="https://"+UpdatePolicy.HOST+"/downloads/Salvation-Mahumane-VPN-1.0.0-arm64-v8a.apk",hash=new String(new char[64]).replace('\\0','a');
  if(!UpdatePolicy.manifestFor(new String[]{"arm64-v8a","armeabi-v7a"}).endsWith("/arm64-v8a.json"))throw new AssertionError("64-bit update feed");
  if(!UpdatePolicy.manifestFor(new String[]{"armeabi-v7a"}).endsWith("/armeabi-v7a.json"))throw new AssertionError("32-bit update feed");
  if(!UpdatePolicy.manifestFor(new String[]{"x86_64","x86"}).endsWith("/x86_64.json"))throw new AssertionError("Intel update feed");
  UpdatePolicy.validate(16,"0.1.15-pilot",good,hash,43000000);
  String storage="https://"+UpdatePolicy.STORAGE_HOST+UpdatePolicy.PREFIX+"/downloads/Salvation-Mahumane-VPN-1.0.6-arm64-v8a.apk";UpdatePolicy.validate(106,"1.0.6",storage,hash,18000000);
  for(String rejected:new String[]{storage.replace("vpn-releases","other-bucket"),storage.replace(UpdatePolicy.STORAGE_HOST,"other.supabase.co"),storage+"?token=x",storage.replace("/downloads/","/downloads/../downloads/"),storage.replace("https:","http:")}){boolean bad=false;try{UpdatePolicy.validate(106,"1.0.6",rejected,hash,18000000);}catch(Exception e){bad=true;}if(!bad)throw new AssertionError(rejected);}

  for(String bad:new String[]{good.replace("https:","http:"),good.replace(UpdatePolicy.HOST,"evil.example"),good+"?redirect=evil",good+"#fragment",good.replace("/downloads/","/../downloads/"),good.replace("https://","https://user@"),good.replace(UpdatePolicy.HOST,UpdatePolicy.HOST+":8443")}){
   boolean reject=false;try{UpdatePolicy.validate(16,"next",bad,hash,43000000);}catch(Exception e){reject=true;}if(!reject)throw new AssertionError(bad);
  }
  for(long size:new long[]{0,9999,104857601}){boolean reject=false;try{UpdatePolicy.validate(16,"next",good,hash,size);}catch(Exception e){reject=true;}if(!reject)throw new AssertionError("Size");}
  boolean reject=false;try{UpdatePolicy.validate(16,"next",good,"bad",43000000);}catch(Exception e){reject=true;}if(!reject)throw new AssertionError("Hash");
 }
}'''
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'PremiumHarness.java';f.write_text(source)
   subprocess.run(['javac','-d',tmp,*map(str,[JAVA/'UpdatePolicy.java',JAVA/'PlanCatalog.java',JAVA/'PurchaseRequest.java',JAVA/'TrafficMeter.java',f])],check=True,capture_output=True,text=True)
   subprocess.run(['java','-cp',tmp,'za.co.topprivateplug.PremiumHarness'],check=True,capture_output=True,text=True)

