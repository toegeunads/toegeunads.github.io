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
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.tts.TextToSpeech;
import android.speech.tts.Voice;
import android.util.Base64;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.lang.ref.WeakReference;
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
    static final int REQ_CAM = 52;

    static volatile boolean visible;
    static WeakReference<MainActivity> self = new WeakReference<>(null);

    /** 앱을 보고 있을 때 새 메시지가 오면 화면에 바로 알립니다 */
    static void poke() {
        MainActivity a = self.get();
        if (a != null) a.js("window.dcPoke&&dcPoke()");
    }

    void js(String code) {
        runOnUiThread(() -> {
            if (web != null) web.evaluateJavascript(code, null);
        });
    }

    WebView web;
    TextToSpeech tts;
    boolean ttsReady;
    ValueCallback<Uri[]> fileCb;
    PermissionRequest camReq;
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
        s.setUserAgentString(s.getUserAgentString() + " DentiCheckApp/1.4");

        web.addJavascriptInterface(new Bridge(), "DentiApp");
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chrome());

        startTts("com.google.android.tts");

        self = new WeakReference<>(this);
        Reminders.channels(this);
        Intent in = getIntent();
        boolean asked = in != null && (in.getData() != null || in.getStringExtra("tab") != null);
        if (b != null && !asked) web.restoreState(b);
        else open(in);
    }

    @Override
    protected void onResume() {
        super.onResume();
        visible = true;
        LiveService.sync(this);
        js("window.dcNotif&&dcNotif()");
    }

    @Override
    protected void onPause() {
        visible = false;
        super.onPause();
    }

    @Override
    public void onRequestPermissionsResult(int req, String[] p, int[] g) {
        super.onRequestPermissionsResult(req, p, g);
        if (req == REQ_CAM) {
            if (camReq != null) {
                if (g.length > 0 && g[0] == 0) camReq.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                else camReq.deny();
                camReq = null;
            }
            return;
        }
        LiveService.sync(this);
        js("window.dcNotif&&dcNotif()");
    }

    /** 구글 음성이 있으면 그것을, 없으면 휴대폰 기본 음성을 쓰고 한국어 중 가장 좋은 목소리를 고릅니다 */
    void startTts(final String engine) {
        TextToSpeech.OnInitListener on = st -> new Handler(Looper.getMainLooper()).post(() -> {
            boolean ok = st == TextToSpeech.SUCCESS && tts != null && tts.setLanguage(Locale.KOREA) >= TextToSpeech.LANG_AVAILABLE;
            if (!ok) {
                if (engine != null) {
                    if (tts != null) tts.shutdown();
                    startTts(null);
                }
                return;
            }
            try {
                Voice best = null;
                for (Voice v : tts.getVoices()) {
                    if (!"ko".equals(v.getLocale().getLanguage()) || v.isNetworkConnectionRequired()
                            || v.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)) continue;
                    if (best == null || v.getQuality() > best.getQuality()) best = v;
                }
                if (best != null && (tts.getVoice() == null || best.getQuality() > tts.getVoice().getQuality())) tts.setVoice(best);
            } catch (Exception ignored) {
            }
            ttsReady = true;
        });
        tts = engine == null ? new TextToSpeech(this, on) : new TextToSpeech(this, on, engine);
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
        /** 등록 QR을 찍을 때만 카메라를 씁니다 (우리 화면에서 부른 것만 허용) */
        @Override
        public void onPermissionRequest(final PermissionRequest r) {
            runOnUiThread(() -> {
                boolean cam = false;
                for (String s : r.getResources()) if (PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(s)) cam = true;
                if (!cam || !HOST.equals(r.getOrigin().getHost())) {
                    r.deny();
                } else if (checkSelfPermission("android.permission.CAMERA") == 0) {
                    r.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                } else {
                    camReq = r;
                    requestPermissions(new String[]{"android.permission.CAMERA"}, REQ_CAM);
                }
            });
        }

        @Override
        public void onPermissionRequestCanceled(PermissionRequest r) {
            camReq = null;
        }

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
            boolean changed = !pid.equals(p.getString("pid", "")) || !code.equals(p.getString("code", ""));
            if (changed) {
                p.edit().remove("seenAt").remove("noted").commit();
                Msgs.nm(MainActivity.this).cancel(Msgs.NOTI);
            }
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

        /** 알림 상태를 화면에 알려 줍니다 */
        @JavascriptInterface
        public String notifInfo() {
            try {
                PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
                boolean msg = true;
                if (Build.VERSION.SDK_INT >= 26) {
                    android.app.NotificationChannel ch = Msgs.nm(MainActivity.this).getNotificationChannel(Reminders.CH_MSG);
                    msg = ch == null || ch.getImportance() != android.app.NotificationManager.IMPORTANCE_NONE;
                }
                return new JSONObject().put("allowed", Reminders.allowed(MainActivity.this)).put("msg", msg)
                        .put("live", LiveService.connected).put("battery", pm.isIgnoringBatteryOptimizations(getPackageName())).toString();
            } catch (Exception e) {
                return "{}";
            }
        }

        @JavascriptInterface
        public void setClinicPhone(String phone) {
            Reminders.prefs(MainActivity.this).edit().putString("phone", phone == null ? "" : phone).apply();
        }

        /** 병원 메시지를 바로 받을지 (회복 기간 동안) */
        @JavascriptInterface
        public void setLive(boolean on) {
            Reminders.prefs(MainActivity.this).edit().putBoolean("live", on).apply();
            LiveService.sync(MainActivity.this);
        }

        /** 알림 허용 창을 띄우고, 더는 띄울 수 없으면 휴대폰 설정을 엽니다 */
        @JavascriptInterface
        public void askNotif() {
            runOnUiThread(() -> {
                SharedPreferences p = Reminders.prefs(MainActivity.this);
                String perm = "android.permission.POST_NOTIFICATIONS";
                if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(perm) != 0
                        && (!p.getBoolean("asked", false) || shouldShowRequestPermissionRationale(perm))) {
                    p.edit().putBoolean("asked", true).apply();
                    requestPermissions(new String[]{perm}, 51);
                    return;
                }
                Intent i = Build.VERSION.SDK_INT >= 26
                        ? new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())
                        : new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()));
                try {
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
        }

        /** 절전 때문에 연결이 끊기지 않게 허용을 요청합니다 */
        @JavascriptInterface
        public void askBattery() {
            runOnUiThread(() -> {
                try {
                    startActivity(new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())));
                } catch (Exception ignored) {
                }
            });
        }

        @JavascriptInterface
        public void testNotif() {
            Msgs.test(MainActivity.this);
        }

        /** 메시지 화면을 열면 알림을 치웁니다 */
        @JavascriptInterface
        public void clearMsg() {
            Msgs.nm(MainActivity.this).cancel(Msgs.NOTI);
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
