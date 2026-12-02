package com.aditya.srtvideostudio;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.TextView;
import android.widget.Toast;
import android.content.ClipData;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

public class MainActivity extends Activity {
    private static final String TAG = "SRTStudio";
    private static final int FILE_CHOOSER_REQUEST = 4102;
    private static final int DOWNLOAD_CREATE_REQUEST = 4103;
    private static final String LOCAL_SERVER = "http://127.0.0.1:8765";
    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private String pendingDownloadUrl;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView loading = new TextView(this);
        loading.setText("Starting SRT Video Studio…");
        loading.setPadding(32, 64, 32, 32);
        setContentView(loading);
        if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
        new Thread(() -> {
            try {
                Python.getInstance().getModule("android_bootstrap")
                    .callAttr("start_server", getFilesDir().getAbsolutePath(), getAssets());
                runOnUiThread(this::showWebView);
            } catch (Exception e) {
                Log.e(TAG, "App startup failed", e);
                runOnUiThread(() -> loading.setText("App startup failed: " + e.getMessage()));
            }
        }).start();
    }

    private void showWebView() {
        webView = new WebView(this);
        webView.getSettings().setJavaScriptEnabled(true);
        webView.getSettings().setDomStorageEnabled(true);
        webView.getSettings().setAllowFileAccess(true);
        webView.getSettings().setAllowContentAccess(true);
        webView.getSettings().setMediaPlaybackRequiresUserGesture(false);
        webView.setWebViewClient(new WebViewClient());
        webView.setDownloadListener((url, userAgent, contentDisposition, mimeType, contentLength) -> {
            pendingDownloadUrl = url;
            String filename = URLUtil.guessFileName(url, contentDisposition, "video/mp4");
            Intent create = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            create.addCategory(Intent.CATEGORY_OPENABLE);
            create.setType("video/mp4");
            create.putExtra(Intent.EXTRA_TITLE, filename);
            try {
                startActivityForResult(create, DOWNLOAD_CREATE_REQUEST);
            } catch (Exception e) {
                pendingDownloadUrl = null;
                Toast.makeText(this, "Unable to open save location.", Toast.LENGTH_LONG).show();
                Log.e(TAG, "Unable to launch save dialog", e);
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                    FileChooserParams params) {
                Log.i(TAG, "WebView requested file picker; mode=" + params.getMode());
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = callback;
                try {
                    Intent intent = params.createIntent();
                    startActivityForResult(intent, FILE_CHOOSER_REQUEST);
                    return true;
                } catch (Exception chooserError) {
                    Log.w(TAG, "WebView chooser intent unavailable; using Android document picker", chooserError);
                    try {
                        Intent fallback = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                        fallback.addCategory(Intent.CATEGORY_OPENABLE);
                        fallback.setType("*/*");
                        fallback.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                        fallback.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,
                                params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                        startActivityForResult(fallback, FILE_CHOOSER_REQUEST);
                        return true;
                    } catch (Exception fallbackError) {
                        Log.e(TAG, "Unable to launch Android file picker", fallbackError);
                        filePathCallback = null;
                        callback.onReceiveValue(null);
                        Toast.makeText(MainActivity.this,
                                "File picker could not be opened. Please update Android System WebView.",
                                Toast.LENGTH_LONG).show();
                        return false;
                    }
                }
            }
        });
        setContentView(webView);
        webView.loadUrl(LOCAL_SERVER + "/");
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == DOWNLOAD_CREATE_REQUEST) {
            Uri destination = resultCode == RESULT_OK && data != null ? data.getData() : null;
            String source = pendingDownloadUrl;
            pendingDownloadUrl = null;
            if (destination == null || source == null) {
                Toast.makeText(this, "Download cancelled.", Toast.LENGTH_SHORT).show();
                return;
            }
            Toast.makeText(this, "Saving MP4…", Toast.LENGTH_SHORT).show();
            new Thread(() -> copyVideoToUri(source, destination)).start();
            return;
        }
        if (requestCode != FILE_CHOOSER_REQUEST || filePathCallback == null) return;
        Uri[] results = null;
        if (resultCode == RESULT_OK && data != null) {
            ClipData clip = data.getClipData();
            if (clip != null && clip.getItemCount() > 0) {
                results = new Uri[clip.getItemCount()];
                for (int i = 0; i < clip.getItemCount(); i++) results[i] = clip.getItemAt(i).getUri();
            } else if (data.getData() != null) {
                results = new Uri[] { data.getData() };
            }
        }
        Log.i(TAG, "Android picker returned " + (results == null ? 0 : results.length) + " file(s)");
        filePathCallback.onReceiveValue(results);
        filePathCallback = null;
    }

    private void copyVideoToUri(String sourceUrl, Uri destination) {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(sourceUrl).openConnection();
            connection.setConnectTimeout(15000);
            connection.setReadTimeout(120000);
            connection.setRequestMethod("GET");
            int status = connection.getResponseCode();
            if (status != HttpURLConnection.HTTP_OK) {
                throw new IllegalStateException("Server returned HTTP " + status);
            }
            try (InputStream input = connection.getInputStream();
                 OutputStream output = getContentResolver().openOutputStream(destination, "w")) {
                if (output == null) throw new IllegalStateException("Could not open selected save location");
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
                output.flush();
            }
            runOnUiThread(() -> Toast.makeText(this, "MP4 saved successfully.", Toast.LENGTH_LONG).show());
        } catch (Exception e) {
            Log.e(TAG, "MP4 download failed", e);
            runOnUiThread(() -> Toast.makeText(this, "MP4 save failed: " + e.getMessage(), Toast.LENGTH_LONG).show());
        } finally {
            if (connection != null) connection.disconnect();
        }
    }

    @Override public void onBackPressed() {
        if (webView != null && webView.canGoBack()) webView.goBack();
        else super.onBackPressed();
    }

    @Override protected void onDestroy() {
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
            filePathCallback = null;
        }
        super.onDestroy();
    }
}
