package za.co.topprivateplug;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Bounded, authenticated HTTPS CONNECT relay. Only Xray's dedicated SOCKS inbound is reachable upstream. */
final class SharingProxy implements Closeable {
    interface Permission { boolean allowed(); }
    private final ServerSocket listener;
    private final int upstreamPort;
    private final byte[] authorization;
    private final Permission permission;
    private final Set<Socket> sockets=new HashSet<>();
    private final ThreadPoolExecutor sessions=new ThreadPoolExecutor(8,8,0,TimeUnit.SECONDS,new SynchronousQueue<Runnable>());
    private final ExecutorService pumps=Executors.newFixedThreadPool(8);
    private final AtomicInteger connections=new AtomicInteger();
    private volatile boolean closed;
    private final int network,mask;
    final String address,password;
    SharingProxy(String address,int prefix,int upstreamPort,String password,Permission permission) throws Exception {
        InetAddress ip=InetAddress.getByName(address);
        if(!(ip instanceof Inet4Address)||!ip.isSiteLocalAddress()||prefix<8||prefix>30)throw new IOException("Choose a private hotspot or Wi-Fi IPv4 interface.");
        this.address=address;this.upstreamPort=upstreamPort;this.password=password;this.permission=permission;
        mask=-1 << (32-prefix);network=integer(ip)&mask;
        authorization=("Basic "+encode(("salvation:"+password).getBytes(StandardCharsets.UTF_8))).getBytes(StandardCharsets.US_ASCII);
        listener=new ServerSocket();listener.bind(new InetSocketAddress(ip,0),8);
        Thread accept=new Thread(this::accept,"vpn-sharing-listener");accept.setDaemon(true);accept.start();
    }
    private static int integer(InetAddress ip){byte[] b=ip.getAddress();return (b[0]&255)<<24|(b[1]&255)<<16|(b[2]&255)<<8|(b[3]&255);}
    private static String encode(byte[] b){String a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";StringBuilder s=new StringBuilder();for(int i=0;i<b.length;i+=3){int n=(b[i]&255)<<16;if(i+1<b.length)n|=(b[i+1]&255)<<8;if(i+2<b.length)n|=b[i+2]&255;s.append(a.charAt(n>>>18)).append(a.charAt((n>>>12)&63)).append(i+1<b.length?a.charAt((n>>>6)&63):'=').append(i+2<b.length?a.charAt(n&63):'=');}return s.toString();}
    int port(){return listener.getLocalPort();}
    int connections(){return connections.get();}
    private synchronized boolean track(Socket s){if(closed||!permission.allowed()){quietClose(s);return false;}sockets.add(s);return true;}
    private void accept(){while(!closed)try{Socket s=listener.accept();if(!(s.getInetAddress() instanceof Inet4Address)||(integer(s.getInetAddress())&mask)!=network||!track(s)){quietClose(s);continue;}try{sessions.execute(()->serve(s));}catch(RejectedExecutionException full){discard(s);}}catch(IOException e){if(!closed)close();}}
    private static void quietClose(Socket s){try{s.close();}catch(Exception ignored){}}
    private void discard(Socket s){synchronized(this){sockets.remove(s);}quietClose(s);}
    private static String line(InputStream in)throws IOException{ByteArrayOutputStream b=new ByteArrayOutputStream();int c;while((c=in.read())!=-1){if(c==10)break;if(b.size()>=2048)throw new IOException();b.write(c);}if(c==-1)throw new EOFException();return new String(b.toByteArray(),StandardCharsets.US_ASCII).replace("\r","");}
    private static void reply(Socket s,String text)throws IOException{s.getOutputStream().write(text.getBytes(StandardCharsets.US_ASCII));s.getOutputStream().flush();}
    private void serve(Socket client){Socket remote=null;boolean counted=false;try{
        if(!permission.allowed())return;client.setSoTimeout(10000);InputStream in=client.getInputStream();String[] request=line(in).split(" ");String auth="";int total=0;
        for(int count=0;count<40;count++){String h=line(in);total+=h.length();if(total>8192)throw new IOException();if(h.isEmpty())break;if(count==39)throw new IOException();int i=h.indexOf(':');if(i>0&&h.substring(0,i).equalsIgnoreCase("Proxy-Authorization"))auth=h.substring(i+1).trim();}
        if(!MessageDigest.isEqual(authorization,auth.getBytes(StandardCharsets.US_ASCII))){reply(client,"HTTP/1.1 407 Proxy Authentication Required\r\nProxy-Authenticate: Basic realm=\"Salvation VPN\"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");return;}
        if(request.length!=3||!"CONNECT".equals(request[0])||!request[1].matches("[A-Za-z0-9.-]{1,253}:443")){reply(client,"HTTP/1.1 405 Method Not Allowed\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");return;}
        String host=request[1].substring(0,request[1].length()-4);if(host.equalsIgnoreCase("localhost")||host.endsWith(".local"))throw new IOException();byte[] domain=host.getBytes(StandardCharsets.US_ASCII);
        remote=new Socket();if(!track(remote))return;remote.connect(new InetSocketAddress("127.0.0.1",upstreamPort),5000);remote.setSoTimeout(10000);InputStream response=remote.getInputStream();OutputStream out=remote.getOutputStream();
        out.write(new byte[]{5,1,0});out.flush();if(response.read()!=5||response.read()!=0)throw new IOException();out.write(new byte[]{5,1,0,3,(byte)domain.length});out.write(domain);out.write(new byte[]{1,(byte)187});out.flush();
        if(response.read()!=5||response.read()!=0||response.read()!=0)throw new IOException();int kind=response.read(),length=kind==1?4:kind==4?16:kind==3?response.read():-1;if(length<0)throw new IOException();for(int i=0;i<length+2;i++)if(response.read()<0)throw new EOFException();
        if(closed||!permission.allowed())return;reply(client,"HTTP/1.1 200 Connection Established\r\n\r\n");client.setSoTimeout(60000);remote.setSoTimeout(60000);connections.incrementAndGet();counted=true;
        final Socket upstream=remote;Future<?> reverse=pumps.submit(()->{try{copy(upstream,client);}catch(Exception ignored){}finally{discard(client);discard(upstream);}});
        try{copy(client,remote);}finally{discard(client);discard(remote);reverse.cancel(true);}
    }catch(Exception ignored){}finally{discard(client);if(remote!=null)discard(remote);if(counted)connections.decrementAndGet();}}
    private void copy(Socket from,Socket to)throws IOException{byte[] b=new byte[16384];int n;while(!closed&&permission.allowed()&&(n=from.getInputStream().read(b))!=-1){if(closed||!permission.allowed())return;to.getOutputStream().write(b,0,n);}}
    @Override public synchronized void close(){if(closed)return;closed=true;try{listener.close();}catch(Exception ignored){}for(Socket s:sockets)quietClose(s);sockets.clear();sessions.shutdownNow();pumps.shutdownNow();}
}
