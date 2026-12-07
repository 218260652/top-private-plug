"""Verify support URL and customer-facing menu/network wiring."""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
source=root/'android/app/src/main/java/za/co/topprivateplug'
activity=(source/'MainActivity.java').read_text()
assert '"Plans"' not in activity
assert 'new String[]{"MTN","Cell C","Telkom"}' in activity
assert 'networkLogo("Cell C")' in activity
assert 'PurchaseRequest.supportUrl' in activity
java='''package za.co.topprivateplug;
public class SupportCheck { public static void main(String[] a) {
 String url=PurchaseRequest.supportUrl("MTN",null);
 if (!url.startsWith("https://wa.me/27735076076?")) throw new AssertionError("Incorrect support destination");
 if (!url.contains("Data%20Saver")) throw new AssertionError("Incorrect support message");
 System.out.println("WhatsApp destination and Data Saver message verified"); }}'''
with tempfile.TemporaryDirectory() as tmp:
 test=Path(tmp)/'SupportCheck.java';test.write_text(java)
 subprocess.run(['javac','-d',tmp,str(source/'PurchaseRequest.java'),str(test)],check=True)
 subprocess.run(['java','-cp',tmp,'za.co.topprivateplug.SupportCheck'],check=True)
print('Plans removed and all three network options present')
