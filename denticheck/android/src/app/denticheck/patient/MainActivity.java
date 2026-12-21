package app.denticheck.patient;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.speech.tts.TextToSpeech;
import android.util.Base64;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.util.Locale;

/**
 * 덴티체크 환자 앱 (안드로이드)
 * 웹 환자 앱(toegeunads.github.io/denticheck/patient/)을 그대로 보여 주고,
 * 웹에서 안 되는 기능(음성안내, 사진첩 저장, 전화 연결, 사진 첨부)을 휴대폰 기능으로 연결합니다.
 */
public class MainActivity extends Activity {
    static final String HOST = "toegeunads.github.io";
    static final String HOME = "https://" + HOST + "/denticheck/patient/";
    static final int REQ_FILE = 41;

    WebView web;
    TextToSpeech tts;
    boolean ttsReady;
    ValueCallback<Uri[]> fileCb;
    String lastUrl = HOME;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        web = new WebView(this);
        web.setBackgroundColor(0xFF3170FA);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setTextZoom(100);
        s.setUserAgentString(s.getUserAgentString() + " DentiCheckApp/1.1");

        web.addJavascriptInterface(new Bridge(), "DentiApp");
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());

        tts = new TextToSpeech(this, st -> {
            if (st == TextToSpeech.SUCCESS) {
                tts.setLanguage(Locale.KOREAN);
                ttsReady = true;
            }
        });

        if (b != null) web.restoreState(b);
        else open(getIntent());
    }

    /** 링크로 들어왔으면 그 링크(병원코드·고유번호 포함)를, 아니면 첫 화면을 엽니다 */
    void open(Intent i) {
        Uri u = i != null ? i.getData() : null;
        String url = HOME;
        String tab = i != null ? i.getStringExtra("tab") : null;
        if (tab != null && tab.matches("[a-z]+")) url = HOME + "?tab=" + tab;
        if (u != null && "https".equals(u.getScheme()) && HOST.equals(u.getHost())
                && u.getPath() != null && u.getPath().startsWith("/denticheck/patient")) {
            url = u.toString();
        }
        lastUrl = url;
        web.loadUrl(url);
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        setIntent(i);
        if (i != null && i.getData() != null) open(i);
        else if (i != null && i.getStringExtra("tab") != null) {
            String tab = i.getStringExtra("tab").replaceAll("[^a-z]", "");
            web.evaluateJavascript("window.dcTab&&dcTab('" + tab + "')", null);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        if (tts != null) tts.shutdown();
        web.destroy();
        super.onDestroy();
    }

    static boolean ours(Uri u) {
        return u != null && "https".equals(u.getScheme()) && HOST.equals(u.getHost())
                && u.getPath() != null && u.getPath().startsWith("/denticheck/");
    }

    void external(Uri u) {
        try {
            String sc = u.getScheme();
            Intent i = "tel".equals(sc) ? new Intent(Intent.ACTION_DIAL, u) : new Intent(Intent.ACTION_VIEW, u);
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        } catch (ActivityNotFoundException ignored) {
        }
    }

    class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (ours(u)) return false;
            if ("file".equals(u.getScheme())) return false;
            external(u);
            return true;
        }

        @Override
        public void onPageFinished(WebView v, String url) {
            if (url != null && url.startsWith("https://")) lastUrl = url;
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (r.isForMainFrame()) v.loadUrl("file:///android_asset/offline.html");
        }
    }

    class Chrome extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
            if (fileCb != null) fileCb.onReceiveValue(null);
            fileCb = cb;
            try {
                Intent i = p.createIntent();
                i.addCategory(Intent.CATEGORY_OPENABLE);
                startActivityForResult(Intent.createChooser(i, "사진 선택"), REQ_FILE);
                return true;
            } catch (ActivityNotFoundException e) {
                fileCb = null;
                return false;
            }
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == REQ_FILE && fileCb != null) {
            fileCb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(res, data));
            fileCb = null;
            return;
        }
        super.onActivityResult(req, res, data);
    }

    /** 웹 화면에서 window.DentiApp 으로 부르는 기능 */
    class Bridge {
        @JavascriptInterface
        public void speak(String text, float rate) {
            if (!ttsReady || text == null) return;
            tts.setSpeechRate(rate > 0 ? rate : 0.9f);
            tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "dc");
        }

        /** 이 폰에 연결된 환자 (병원 답장 확인용) */
        @JavascriptInterface
        public void setIdentity(String code, String pid, String clinic) {
            SharedPreferences p = Reminders.prefs(MainActivity.this);
            if (!pid.equals(p.getString("pid", ""))) p.edit().remove("seenAt").apply();
            p.edit().putString("code", code).putString("pid", pid).putString("clinic", clinic == null ? "" : clinic).apply();
        }

        /** 병원이 입력한 일정으로 휴대폰 알림을 맞춥니다 */
        @JavascriptInterface
        public void setReminders(String json) {
            Reminders.prefs(MainActivity.this).edit().putString("reminders", json == null ? "[]" : json).apply();
            Reminders.schedule(MainActivity.this);
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0
                    && !Reminders.prefs(MainActivity.this).getBoolean("asked", false)) {
                Reminders.prefs(MainActivity.this).edit().putBoolean("asked", true).apply();
                runOnUiThread(() -> requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 51));
            }
        }

        @JavascriptInterface
        public void stop() {
            if (tts != null) tts.stop();
        }

        @JavascriptInterface
        public void retry() {
            runOnUiThread(() -> web.loadUrl(lastUrl != null ? lastUrl : HOME));
        }

        /** 카드 이미지를 사진첩의 DentiCheck 폴더에 저장합니다 */
        @JavascriptInterface
        public boolean saveImage(String dataUrl, String name) {
            try {
                int c = dataUrl.indexOf(',');
                byte[] png = Base64.decode(dataUrl.substring(c + 1), Base64.DEFAULT);
                String file = (name == null || name.isEmpty() ? "implant_card.png" : name).replaceAll("[\\\\/:*?\"<>|]", "_");
                if (Build.VERSION.SDK_INT >= 29) {
                    ContentValues cv = new ContentValues();
                    cv.put(MediaStore.Images.Media.DISPLAY_NAME, file);
                    cv.put(MediaStore.Images.Media.MIME_TYPE, "image/png");
                    cv.put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/DentiCheck");
                    Uri u = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, cv);
                    if (u == null) return false;
                    try (OutputStream o = getContentResolver().openOutputStream(u)) {
                        o.write(png);
                    }
                } else {
                    File dir = new File(getExternalFilesDir(Environment.DIRECTORY_PICTURES), "DentiCheck");
                    if (!dir.exists() && !dir.mkdirs()) return false;
                    try (FileOutputStream o = new FileOutputStream(new File(dir, file))) {
                        o.write(png);
                    }
                }
                return true;
            } catch (Exception e) {
                return false;
            }
        }
    }
}
