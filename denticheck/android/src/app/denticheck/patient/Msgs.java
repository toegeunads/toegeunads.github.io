package app.denticheck.patient;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Person;
import android.app.RemoteInput;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.BitmapFactory;
import android.graphics.drawable.Icon;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.TimeZone;

/** 병원 메시지: 새 메시지 찾기, 대화 모양 알림, 알림에서 바로 답장 */
final class Msgs {
    static final String SERVER = "https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app";
    static final int NOTI = 9001, NOTI_FAIL = 9002;
    static final String KEY_REPLY = "reply";

    private Msgs() {
    }

    static String base(String code, String pid) throws Exception {
        return SERVER + "/denticheck/clinics/" + URLEncoder.encode(code, "UTF-8") + "/messages/" + URLEncoder.encode(pid, "UTF-8");
    }

    static String get(String url) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(10000);
        con.setReadTimeout(10000);
        con.setUseCaches(false);
        try {
            if (con.getResponseCode() != 200) throw new Exception("HTTP " + con.getResponseCode());
            ByteArrayOutputStream bo = new ByteArrayOutputStream();
            try (InputStream in = con.getInputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
            }
            return bo.toString("UTF-8").trim();
        } finally {
            con.disconnect();
        }
    }

    static int put(String url, String json) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(8000);
        con.setReadTimeout(8000);
        con.setRequestMethod("PUT");
        con.setDoOutput(true);
        con.setRequestProperty("Content-Type", "application/json; charset=utf-8");
        try {
            try (OutputStream o = con.getOutputStream()) {
                o.write(json.getBytes("UTF-8"));
            }
            return con.getResponseCode();
        } finally {
            con.disconnect();
        }
    }

    static String now() {
        SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US);
        f.setTimeZone(TimeZone.getTimeZone("UTC"));
        return f.format(new Date());
    }

    static long time(String at) {
        try {
            SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US);
            f.setTimeZone(TimeZone.getTimeZone("UTC"));
            return f.parse(at.substring(0, 19)).getTime();
        } catch (Exception e) {
            return System.currentTimeMillis();
        }
    }

    /** 아직 읽지 않은 병원 메시지를 찾아, 알린 적 없는 것이 있으면 알립니다 */
    static synchronized void check(Context c) throws Exception {
        SharedPreferences p = Reminders.prefs(c);
        String code = p.getString("code", ""), pid = p.getString("pid", "");
        if (code.isEmpty() || pid.isEmpty()) return;
        String body = get(base(code, pid) + ".json");
        if (!pid.equals(p.getString("pid", ""))) return;
        JSONObject all = body.isEmpty() || "null".equals(body) ? new JSONObject() : new JSONObject(body);
        List<JSONObject> unread = new ArrayList<>();
        Iterator<String> it = all.keys();
        while (it.hasNext()) {
            JSONObject m = all.optJSONObject(it.next());
            if (m != null && "clinic".equals(m.optString("from")) && m.optString("readAt").isEmpty()) unread.add(m);
        }
        Collections.sort(unread, (a, b) -> a.optString("at").compareTo(b.optString("at")));
        Set<String> noted = new HashSet<>(p.getStringSet("noted", new HashSet<>()));
        Set<String> ids = new HashSet<>();
        boolean fresh = false;
        for (JSONObject m : unread) {
            ids.add(m.optString("id"));
            if (!noted.contains(m.optString("id"))) fresh = true;
        }
        if (MainActivity.visible) {
            MainActivity.poke(); // 앱을 보고 있으면 화면 안에서 알림
        } else if (unread.isEmpty()) {
            nm(c).cancel(NOTI);
        } else if (fresh) {
            if (!Reminders.allowed(c)) return; // 알림이 꺼져 있으면, 켠 뒤에 다시 알림
            show(c, unread);
        }
        p.edit().putStringSet("noted", ids).apply();
    }

    static NotificationManager nm(Context c) {
        return (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
    }

    static String clinic(Context c) {
        String n = Reminders.prefs(c).getString("clinic", "");
        return n.isEmpty() ? "담당 병원" : n;
    }

    static void show(Context c, List<JSONObject> list) {
        Reminders.channels(c);
        String name = clinic(c), last = list.get(list.size() - 1).optString("text");
        Icon face = Icon.createWithBitmap(BitmapFactory.decodeResource(c.getResources(), R.drawable.av_clinic));
        Notification.Builder b = Reminders.builder(c, Reminders.CH_MSG)
                .setContentTitle(name).setContentText(last)
                .setCategory(Notification.CATEGORY_MESSAGE)
                .setContentIntent(Reminders.openTab(c, NOTI, "msg"))
                .setWhen(time(list.get(list.size() - 1).optString("at"))).setShowWhen(true)
                .setNumber(list.size()).setGroup("msg")
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setPublicVersion(Reminders.builder(c, Reminders.CH_MSG).setContentTitle("병원에서 메시지가 왔어요")
                        .setContentText("잠금을 풀면 볼 수 있어요").build());
        if (Build.VERSION.SDK_INT >= 28) {
            Person who = new Person.Builder().setName(name).setIcon(face).setKey("clinic").setImportant(true).build();
            Notification.MessagingStyle st = new Notification.MessagingStyle(new Person.Builder().setName("나").build());
            for (JSONObject m : list.subList(Math.max(0, list.size() - 6), list.size()))
                st.addMessage(m.optString("text"), time(m.optString("at")), who);
            b.setStyle(st);
            if (Build.VERSION.SDK_INT >= 30) {
                try { // 카카오톡처럼 대화 알림으로 보이게
                    Intent open = new Intent(c, MainActivity.class).setAction(Intent.ACTION_MAIN).putExtra("tab", "msg");
                    c.getSystemService(ShortcutManager.class).pushDynamicShortcut(new ShortcutInfo.Builder(c, "clinic")
                            .setShortLabel(name).setLongLived(true).setPerson(who).setIcon(face).setIntent(open).build());
                    b.setShortcutId("clinic");
                } catch (Exception ignored) {
                }
            }
        } else {
            b.setLargeIcon(face).setStyle(new Notification.BigTextStyle().bigText(last));
        }
        JSONArray ids = new JSONArray();
        for (JSONObject m : list) ids.put(m.optString("id"));
        Intent r = new Intent(c, Reminders.class).setAction(Reminders.ACT_REPLY).putExtra("ids", ids.toString());
        int fl = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
        Notification.Action.Builder reply = new Notification.Action.Builder(Icon.createWithResource(c, R.drawable.ic_stat), "답장",
                PendingIntent.getBroadcast(c, NOTI, r, fl))
                .addRemoteInput(new RemoteInput.Builder(KEY_REPLY).setLabel("병원에 보낼 말").build());
        if (Build.VERSION.SDK_INT >= 28) reply.setSemanticAction(Notification.Action.SEMANTIC_ACTION_REPLY);
        b.addAction(reply.build());
        Reminders.addCall(c, b);
        nm(c).notify(NOTI, b.build());
    }

    /** 알림에서 적은 답장을 병원으로 보내고, 받은 메시지를 읽음으로 바꿉니다 */
    static boolean reply(Context c, String text, String idsJson) {
        SharedPreferences p = Reminders.prefs(c);
        String code = p.getString("code", ""), pid = p.getString("pid", "");
        text = text.trim();
        if (text.length() > 1000) text = text.substring(0, 1000);
        if (code.isEmpty() || pid.isEmpty() || text.isEmpty()) return false;
        try {
            String id = "m" + Long.toString(System.currentTimeMillis(), 36) + Long.toString((long) (Math.random() * 2e9) + 1000000, 36);
            JSONObject m = new JSONObject().put("id", id).put("from", "patient").put("text", text).put("at", now()).put("type", "text");
            if (put(base(code, pid) + "/" + id + ".json", m.toString()) != 200) return false;
            try {
                JSONArray ids = new JSONArray(idsJson);
                for (int i = 0; i < ids.length(); i++)
                    put(base(code, pid) + "/" + URLEncoder.encode(ids.getString(i), "UTF-8") + "/readAt.json", JSONObject.quote(now()));
            } catch (Exception ignored) { // 읽음 표시는 앱을 열면 다시 처리됨
            }
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    static void test(Context c) {
        try {
            List<JSONObject> l = new ArrayList<>();
            l.add(new JSONObject().put("id", "test").put("at", now()).put("text", "시험 알림이에요. 병원 메시지가 오면 이렇게 알려 드려요."));
            show(c, l);
        } catch (Exception ignored) {
        }
    }
}
