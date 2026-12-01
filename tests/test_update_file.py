from pathlib import Path
import shutil,subprocess,tempfile,unittest
JAVA=Path(__file__).resolve().parents[1]/'android/app/src/main/java/za/co/topprivateplug'
@unittest.skipUnless(shutil.which('javac'),'Java compiler required')
class UpdateFileTests(unittest.TestCase):
 def test_stream_validation_cancellation_and_interruption(self):
  harness=r'''package za.co.topprivateplug;
import java.io.*;import java.security.*;import java.util.*;import java.util.concurrent.atomic.*;
public class UpdateFileHarness {
 interface Attempt {void run()throws Exception;}
 static void rejects(Attempt attempt)throws Exception {try{attempt.run();throw new AssertionError("Invalid update accepted");}catch(IOException expected){}}
 public static void main(String[] args)throws Exception {
 byte[] data=new byte[100000];new Random(7).nextBytes(data);StringBuilder s=new StringBuilder();for(byte b:MessageDigest.getInstance("SHA-256").digest(data))s.append(String.format("%02x",b&255));String hash=s.toString();AtomicInteger progress=new AtomicInteger();ByteArrayOutputStream out=new ByteArrayOutputStream();
 UpdateFile.copy(new ByteArrayInputStream(data),out,data.length,hash,()->false,p->progress.set(p));if(!Arrays.equals(out.toByteArray(),data)||progress.get()!=100)throw new AssertionError("Download differs");
 rejects(()->UpdateFile.copy(new ByteArrayInputStream(data),new ByteArrayOutputStream(),data.length-1,hash,()->false,p->{}));
 rejects(()->UpdateFile.copy(new ByteArrayInputStream(data),new ByteArrayOutputStream(),data.length+1,hash,()->false,p->{}));
 rejects(()->UpdateFile.copy(new ByteArrayInputStream(data),new ByteArrayOutputStream(),data.length,new String(new char[64]).replace('\0','a'),()->false,p->{}));
 rejects(()->UpdateFile.copy(new ByteArrayInputStream(data),new ByteArrayOutputStream(),data.length,hash,()->true,p->{}));
 AtomicBoolean cancelled=new AtomicBoolean();rejects(()->UpdateFile.copy(new ByteArrayInputStream(data),new ByteArrayOutputStream(),data.length,hash,cancelled::get,p->cancelled.set(true)));
 InputStream broken=new InputStream(){public int read()throws IOException{throw new IOException("Interrupted connection");}};rejects(()->UpdateFile.copy(broken,new ByteArrayOutputStream(),data.length,hash,()->false,p->{}));
 File file=File.createTempFile("vpn-update-test",".apk");try{try(FileOutputStream f=new FileOutputStream(file)){f.write(data);}UpdateFile.verify(file,data.length,hash,()->false);try(RandomAccessFile f=new RandomAccessFile(file,"rw")){f.seek(123);f.writeByte(0);}rejects(()->UpdateFile.verify(file,data.length,hash,()->false));}finally{file.delete();}
 }
}'''
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'UpdateFileHarness.java';f.write_text(harness)
   subprocess.run(['javac','-d',tmp,str(JAVA/'UpdateFile.java'),str(f)],check=True,capture_output=True,text=True,timeout=30)
   subprocess.run(['java','-cp',tmp,'za.co.topprivateplug.UpdateFileHarness'],check=True,capture_output=True,text=True,timeout=10)
