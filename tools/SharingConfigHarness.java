package za.co.topprivateplug;
import org.json.*;import java.nio.file.*;
public class SharingConfigHarness {public static void main(String[] args)throws Exception {JSONObject config=new JSONObject(new String(Files.readAllBytes(Paths.get(args[0])),"UTF-8"));config=TunnelConfig.control(config,"https://account.example",Integer.parseInt(args[1]),false);System.out.println(TunnelConfig.sharing(config,Integer.parseInt(args[2])).toString());}}
