package com.example.opponotificationrelay;

import android.security.keystore.*;
import android.util.AtomicFile;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.Arrays;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

/** Shared authenticated file format; callers own their file lock, alias and audience. */
final class PrivateJsonFile {
    private static synchronized SecretKey key(String alias,boolean create)throws Exception {
        KeyStore store=KeyStore.getInstance("AndroidKeyStore");store.load(null);
        if(store.containsAlias(alias))return (SecretKey)store.getKey(alias,null);
        if(!create)throw new IOException("SESSION_KEY_MISSING");
        KeyGenerator generator=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
        return generator.generateKey();
    }
    static JSONObject read(AtomicFile storage,String alias,byte[] aad)throws Exception {
        byte[] stored;
        try{stored=storage.readFully();}catch(FileNotFoundException missing){if(storage.getBaseFile().exists())throw missing;return null;}
        if(stored.length<30||stored.length>65536||stored[0]!=1)throw new IOException("SESSION_FORMAT");
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,key(alias,false),new GCMParameterSpec(128,Arrays.copyOfRange(stored,1,13)));cipher.updateAAD(aad);
        byte[] plain=cipher.doFinal(stored,13,stored.length-13);
        try{return new JSONObject(new String(plain,StandardCharsets.UTF_8));}finally{Arrays.fill(plain,(byte)0);}
    }
    static void write(AtomicFile storage,String alias,byte[] aad,JSONObject value)throws Exception {
        byte[] plain=value.toString().getBytes(StandardCharsets.UTF_8);FileOutputStream out=null;
        try{
            if(plain.length+29>65536)throw new IOException("SESSION_FORMAT");
            Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key(alias,true));cipher.updateAAD(aad);
            byte[] iv=cipher.getIV();if(iv.length!=12)throw new IOException("SESSION_IV");
            byte[] encrypted=cipher.doFinal(plain);out=storage.startWrite();out.write(1);out.write(iv);out.write(encrypted);storage.finishWrite(out);out=null;
        }finally{Arrays.fill(plain,(byte)0);if(out!=null)storage.failWrite(out);}
    }
}
