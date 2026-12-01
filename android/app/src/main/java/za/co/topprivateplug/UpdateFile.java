package za.co.topprivateplug;
import java.io.*;
import java.security.MessageDigest;

/** Streaming byte validation; nothing is staged or installable until this succeeds. */
final class UpdateFile {
    interface Cancel {boolean cancelled();}
    interface Progress {void percent(int value);}
    static void copy(InputStream in,OutputStream out,long size,String hash,Cancel cancel,Progress progress)throws Exception {
        if(size<1)throw new IOException("Invalid size");
        MessageDigest digest=MessageDigest.getInstance("SHA-256");byte[] b=new byte[32768];long total=0;int n,last=-1;
        while((n=in.read(b))!=-1){if(cancel.cancelled())throw new InterruptedIOException();total+=n;if(total>size)throw new IOException("Incorrect update size");digest.update(b,0,n);out.write(b,0,n);int percent=(int)(100*total/size);if(percent!=last){last=percent;progress.percent(percent);}}
        if(cancel.cancelled())throw new InterruptedIOException();
        if(total!=size||!hex(digest.digest()).equals(hash))throw new IOException("Update checksum or size mismatch");
    }
    static void verify(File file,long size,String hash,Cancel cancel)throws Exception {
        try(InputStream in=new FileInputStream(file)){copy(in,new OutputStream(){public void write(int b){}public void write(byte[] b,int off,int len){}},size,hash,cancel,p->{});}
    }
    private static String hex(byte[] data){StringBuilder s=new StringBuilder();for(byte b:data)s.append(String.format(java.util.Locale.ROOT,"%02x",b&255));return s.toString();}
}
