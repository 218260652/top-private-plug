"""Exercise threshold arithmetic and one-time alerts for paid and trial balances."""
from pathlib import Path
import shutil, subprocess, tempfile, unittest
JAVA=Path(__file__).resolve().parents[1]/'android/app/src/main/java/za/co/topprivateplug'
@unittest.skipUnless(shutil.which('javac'),'Java compiler required')
class UsageThresholdTests(unittest.TestCase):
 def test_threshold_crossings_and_extreme_values(self):
  source='''package za.co.topprivateplug;
public class UsageThresholdHarness {
 static void eq(int a,int b){if(a!=b)throw new AssertionError(a+" != "+b);}
 public static void main(String[] args){
  for(String kind:new String[]{"paid","trial"}){
   eq(UsageThresholds.reached(1000,751),0);eq(UsageThresholds.reached(1000,750),1);
   eq(UsageThresholds.reached(1000,500),3);eq(UsageThresholds.reached(1000,250),7);eq(UsageThresholds.reached(1000,0),15);
   eq(UsageThresholds.newlyReached(1000,250,3),4);eq(UsageThresholds.newlyReached(1000,0,15),0);
  }
  eq(UsageThresholds.reached(0,0),0);eq(UsageThresholds.reached(10,-1),0);
  eq(UsageThresholds.reached(3,2),1);eq(UsageThresholds.reached(3,1),3);eq(UsageThresholds.reached(3,0),15);
  eq(UsageThresholds.reached(Long.MAX_VALUE,0),15);eq(UsageThresholds.reached(Long.MAX_VALUE,Long.MAX_VALUE),0);
 }
}'''
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'UsageThresholdHarness.java';f.write_text(source)
   subprocess.run(['javac','-d',d,str(JAVA/'UsageThresholds.java'),str(f)],check=True,capture_output=True,text=True)
   subprocess.run(['java','-cp',d,'za.co.topprivateplug.UsageThresholdHarness'],check=True,capture_output=True,text=True)
