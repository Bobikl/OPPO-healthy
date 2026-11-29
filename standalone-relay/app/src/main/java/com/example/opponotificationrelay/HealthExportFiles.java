package com.example.opponotificationrelay;

import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.function.BooleanSupplier;

/** Writes only newly created export documents and verifies the provider's stored bytes. */
final class HealthExportFiles {
    interface Destination {
        OutputStream create(String name)throws Exception;
        InputStream read(String name)throws Exception;
    }
    static void check(BooleanSupplier active)throws InterruptedIOException {
        if(!active.getAsBoolean()||Thread.currentThread().isInterrupted())throw new InterruptedIOException("EXPORT_CANCELLED");
    }
    private static String hex(byte[] bytes){StringBuilder value=new StringBuilder();for(byte b:bytes)value.append(String.format(java.util.Locale.ROOT,"%02x",b&255));return value.toString();}
    private static JSONObject write(String name,InputStream source,Destination destination,BooleanSupplier active)throws Exception {
        MessageDigest digest=MessageDigest.getInstance("SHA-256");long bytes=0;
        try(InputStream in=source){
            check(active);try(OutputStream out=destination.create(name)){
                byte[] buffer=new byte[65536];int n;while((n=in.read(buffer))!=-1){check(active);out.write(buffer,0,n);digest.update(buffer,0,n);bytes+=n;}
                check(active);out.flush();
            }
        }
        String expected=hex(digest.digest());digest.reset();long stored=0;check(active);
        try(InputStream in=destination.read(name)){
            byte[] buffer=new byte[65536];int n;while((n=in.read(buffer))!=-1){check(active);digest.update(buffer,0,n);stored+=n;}
        }
        if(stored!=bytes||!expected.equals(hex(digest.digest())))throw new IOException("EXPORT_VERIFY");
        check(active);return new JSONObject().put("file",name).put("bytes",bytes).put("sha256",expected);
    }
    static JSONObject copy(File file,String name,Destination destination,BooleanSupplier active)throws Exception {
        return write(name,new FileInputStream(file),destination,active);
    }
    static JSONObject text(String name,String text,Destination destination,BooleanSupplier active)throws Exception {
        return write(name,new ByteArrayInputStream(text.getBytes(StandardCharsets.UTF_8)),destination,active);
    }
}
