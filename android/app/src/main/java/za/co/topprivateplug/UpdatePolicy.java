package za.co.topprivateplug;
import java.net.URI;

/** Executable update sources are pinned to the owner project and release paths. */
final class UpdatePolicy {
    static final int VERSION_CODE=107;
    static final String VERSION_NAME="1.0.7";
    static final String HOST="salvation-mahumane-vpn.ramashiaandrew3.chatgpt.site";
    static final String STORAGE_HOST="wfqsmsmozqvwuejpftfh.supabase.co";
    static final String PREFIX="/storage/v1/object/public/vpn-releases";
    static final String MANIFEST="https://"+STORAGE_HOST+PREFIX+"/updates/latest.json";
    static String manifestFor(String[] abis){for(String abi:abis)if("arm64-v8a".equals(abi)||"armeabi-v7a".equals(abi)||"x86".equals(abi)||"x86_64".equals(abi))return "https://"+STORAGE_HOST+PREFIX+"/updates/"+abi+".json";return MANIFEST;}
    static boolean source(String value)throws Exception{
        URI u=new URI(value);if(!"https".equals(u.getScheme())||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||(u.getPort()!=-1&&u.getPort()!=443))return false;
        String path=u.getPath();if(STORAGE_HOST.equals(u.getHost())){if(!path.startsWith(PREFIX+"/"))return false;path=path.substring(PREFIX.length());}else if(!HOST.equals(u.getHost()))return false;
        return path.matches("/updates/(latest|arm64-v8a|armeabi-v7a|x86|x86_64)\\.json")||path.matches("/downloads/Salvation-Mahumane-VPN-[0-9]+\\.[0-9]+\\.[0-9]+(-(arm64-v8a|armeabi-v7a|x86|x86_64))?\\.apk");
    }
    static void validate(int code,String name,String url,String hash,long size)throws Exception{
        if(code<1||name==null||name.isEmpty()||name.length()>60||!source(url)||!new URI(url).getPath().endsWith(".apk")||hash==null||!hash.matches("[0-9a-f]{64}")||size<10000||size>100*1024*1024L)throw new Exception("The update information was rejected. Please contact support.");
    }
}
