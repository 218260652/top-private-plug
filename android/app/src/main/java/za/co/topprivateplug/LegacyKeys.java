package za.co.topprivateplug;

import android.content.Context;
import android.security.KeyPairGeneratorSpec;
import java.math.BigInteger;
import java.security.*;
import java.util.Calendar;
import javax.security.auth.x500.X500Principal;

/** Android 5 keystore keys stay non-exportable; no plaintext fallback keys. */
@SuppressWarnings("deprecation")
final class LegacyKeys {
    static void generate(Context context,String alias,String algorithm,int bits) throws Exception {
        Calendar start=Calendar.getInstance(),end=Calendar.getInstance();end.add(Calendar.YEAR,30);
        KeyPairGeneratorSpec spec=new KeyPairGeneratorSpec.Builder(context)
            .setAlias(alias).setKeyType(algorithm).setKeySize(bits)
            .setSubject(new X500Principal("CN="+alias)).setSerialNumber(BigInteger.ONE)
            .setStartDate(start.getTime()).setEndDate(end.getTime()).build();
        KeyPairGenerator generator=KeyPairGenerator.getInstance(algorithm,"AndroidKeyStore");
        generator.initialize(spec);generator.generateKeyPair();
    }
}
