package za.co.topprivateplug;

import java.net.URLEncoder;

/** Opens a customer-authored request; never confirms payment or sends a message. */
final class PurchaseRequest {
    static final String PHONE = "27810089597";
    static final String[] PHONES = {"27810089597", "27735076076"};
    static final String[] DISPLAY_PHONES = {"081 008 9597", "073 507 6076"};
    static final String DISPLAY_PHONE = "081 008 9597 / 073 507 6076";

    static String message(boolean topUp, String selection, String carrier, String accountId) {
        if (selection == null || selection.length() > 100) throw new IllegalArgumentException("Invalid plan selection");
        if (!"MTN".equals(carrier) && !"Telkom".equals(carrier) && !"Cell C".equals(carrier)) carrier = "Not selected";
        String result = "Hi, I would like to " + (topUp ? "top up or renew my" : "buy") + " Salvation Mahumane VPN access.\n"
            + "Request: " + selection + "\nNetwork: " + carrier;
        if (accountId != null && accountId.matches("[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}"))
            result += "\nAccount reference: " + accountId;
        return result + "\nPlease confirm available data bundles, price and payment instructions.";
    }

    static String supportUrl(String carrier,String accountId) { return supportUrl(0, carrier, accountId); }
    static String supportUrl(int contact, String carrier,String accountId) {
        String text="Hi, I need help with Salvation Mahumane VPN.\nNetwork: "+("MTN".equals(carrier)||"Telkom".equals(carrier)||"Cell C".equals(carrier)?carrier:"Not selected");
        if(accountId!=null&&accountId.matches("[a-fA-F0-9-]{36}"))text+="\nAccount reference: "+accountId;
        try{return "https://wa.me/"+PHONES[contact]+"?text="+URLEncoder.encode(text,"UTF-8").replace("+","%20");}catch(java.io.UnsupportedEncodingException error){throw new IllegalStateException(error);}
    }
    static String url(boolean topUp, String selection, String carrier, String accountId) { return url(0, topUp, selection, carrier, accountId); }
    static String url(int contact, boolean topUp, String selection, String carrier, String accountId) {
        try {
            return "https://wa.me/" + PHONES[contact] + "?text=" + URLEncoder.encode(message(topUp, selection, carrier, accountId), "UTF-8").replace("+", "%20");
        } catch (java.io.UnsupportedEncodingException error) { throw new IllegalStateException(error); }
    }
}


