package app.denticheck.patient;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.RemoteInput;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.BitmapFactory;
import android.graphics.drawable.Icon;
import android.media.AudioAttributes;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * 병원에서 입력한 일정(약 시간, 회복 확인일, 실밥·내원일, 정기검진)을 휴대폰 알림으로 보냅니다.
 * 웹 화면이 DentiApp.setReminders(json)으로 일정을 넘겨 주면 여기에 저장하고 알람을 맞춥니다.
 */
public class Reminders extends BroadcastReceiver {
    static final String PREF = "denticheck";
    static final String CH_MSG = "clinic_msg", CH_CARE = "care", CH_LIVE = "live";
    static final String ACT_REPLY = "app.denticheck.patient.REPLY", ACT_DONE = "app.denticheck.patient.DONE", ACT_LATER = "app.denticheck.patient.LATER";
    static final String ACT_FIRE = "app.denticheck.patient.REMIND";
    static final int JOB_ID = 7001;

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREF, Context.MODE_PRIVATE);
    }

    static boolean allowed(Context c) {
        NotificationManager m = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        return m.areNotificationsEnabled();
    }

    static Uri sound(Context c, int res) {
        return Uri.parse("android.resource://" + c.getPackageName() + "/" + res);
    }

    /** 알림 종류를 나눠, 휴대폰 설정에서 따로 켜고 끌 수 있게 합니다 */
    static void channels(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager m = c.getSystemService(NotificationManager.class);
        m.deleteNotificationChannel("denticheck_main");
        AudioAttributes aa = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
        NotificationChannel a = new NotificationChannel(CH_MSG, "병원 메시지", NotificationManager.IMPORTANCE_HIGH);
        a.setDescription("병원에서 보낸 메시지");
        a.setSound(sound(c, R.raw.dc_message), aa);
        a.enableVibration(true);
        a.setVibrationPattern(new long[]{0, 90, 90, 160});
        a.enableLights(true);
        a.setLightColor(0xFF3170FA);
        NotificationChannel b = new NotificationChannel(CH_CARE, "약, 회복 확인, 병원 방문", NotificationManager.IMPORTANCE_HIGH);
        b.setDescription("약 드실 시간, 회복 상태 보내기, 병원 가는 날");
        b.setSound(sound(c, R.raw.dc_care), aa);
        b.enableVibration(true);
        b.setVibrationPattern(new long[]{0, 220});
        NotificationChannel l = new NotificationChannel(CH_LIVE, "메시지 실시간 연결", NotificationManager.IMPORTANCE_MIN);
        l.setDescription("병원 메시지를 바로 받기 위해 연결을 유지합니다. 소리는 나지 않아요");
        l.setShowBadge(false);
        m.createNotificationChannel(a);
        m.createNotificationChannel(b);
        m.createNotificationChannel(l);
    }

    static Notification.Builder builder(Context c, String ch) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, ch) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_stat).setColor(0xFF3170FA).setAutoCancel(true).setGroup(ch);
        if (Build.VERSION.SDK_INT < 26) {
            if (CH_LIVE.equals(ch)) b.setPriority(Notification.PRIORITY_MIN);
            else b.setPriority(Notification.PRIORITY_HIGH).setVibrate(new long[]{0, 90, 90, 160})
                    .setSound(sound(c, CH_MSG.equals(ch) ? R.raw.dc_message : R.raw.dc_care));
        }
        return b;
    }

    static PendingIntent openTab(Context c, int id, String tab) {
        Intent open = new Intent(c, MainActivity.class).putExtra("tab", tab)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(c, id, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static Notification.Action action(Context c, String label, PendingIntent pi) {
        return new Notification.Action.Builder(Icon.createWithResource(c, R.drawable.ic_stat), label, pi).build();
    }

    static void addCall(Context c, Notification.Builder b) {
        String tel = prefs(c).getString("phone", "").replaceAll("[^0-9+]", "");
        if (tel.length() < 8) return;
        b.addAction(action(c, "병원에 전화", PendingIntent.getActivity(c, 9003, new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + tel)),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE)));
    }

    static PendingIntent fireIntent(Context c, int id, String title, String body, String kind) {
        return intent(c, ACT_FIRE, id, title, body, kind);
    }

    static PendingIntent intent(Context c, String act, int id, String title, String body, String kind) {
        Intent i = new Intent(c, Reminders.class).setAction(act)
                .putExtra("id", id).putExtra("title", title).putExtra("body", body).putExtra("kind", kind);
        return PendingIntent.getBroadcast(c, id, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static String tabFor(String kind) {
        if ("check".equals(kind) || "brush".equals(kind)) return "recover";
        if ("med".equals(kind)) return "home";
        return "clinic";
    }

    /** 저장된 일정으로 알람을 다시 맞춥니다 (이전 알람은 모두 지움) */
    static void schedule(Context c) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        SharedPreferences p = prefs(c);
        try {
            JSONArray old = new JSONArray(p.getString("ids", "[]"));
            for (int k = 0; k < old.length(); k++) am.cancel(fireIntent(c, old.getInt(k), "", "", ""));
        } catch (Exception ignored) {
        }
        JSONArray ids = new JSONArray();
        long now = System.currentTimeMillis();
        try {
            JSONArray a = new JSONArray(p.getString("reminders", "[]"));
            boolean exact = Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms();
            for (int k = 0; k < a.length(); k++) {
                JSONObject r = a.getJSONObject(k);
                long at = r.optLong("at");
                if (at <= now) continue;
                int id = r.optInt("id", 1000 + k);
                PendingIntent pi = fireIntent(c, id, r.optString("title"), r.optString("body"), r.optString("kind"));
                if (exact) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
                else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
                ids.put(id);
            }
        } catch (Exception ignored) {
        }
        p.edit().putString("ids", ids.toString()).apply();
        scheduleJob(c);
        LiveService.sync(c);
    }

    /** 병원 답장을 주기적으로 확인합니다 (연결된 환자일 때만) */
    static void scheduleJob(Context c) {
        JobScheduler js = (JobScheduler) c.getSystemService(Context.JOB_SCHEDULER_SERVICE);
        if (prefs(c).getString("pid", "").isEmpty()) {
            js.cancel(JOB_ID);
            return;
        }
        if (js.getPendingJob(JOB_ID) != null) return;
        JobInfo job = new JobInfo.Builder(JOB_ID, new ComponentName(c, MsgJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(15 * 60 * 1000L)
                .setPersisted(true)
                .build();
        js.schedule(job);
    }

    static void notify(Context c, int id, String title, String body, String kind) {
        if (!allowed(c)) return;
        channels(c);
        String k = kind == null ? "" : kind;
        Notification.Builder b = builder(c, CH_CARE).setContentTitle(title).setContentText(body)
                .setLargeIcon(BitmapFactory.decodeResource(c.getResources(), R.drawable.av_care))
                .setStyle(new Notification.BigTextStyle().bigText(body))
                .setCategory(Notification.CATEGORY_REMINDER).setShowWhen(true).setWhen(System.currentTimeMillis())
                .setContentIntent(openTab(c, id, tabFor(k)));
        if ("med".equals(k) || "brush".equals(k)) {
            b.addAction(action(c, "med".equals(k) ? "먹었어요" : "닦았어요", intent(c, ACT_DONE, id, title, body, k)));
            b.addAction(action(c, "30분 뒤 다시", intent(c, ACT_LATER, id, title, body, k)));
        } else if ("check".equals(k)) {
            b.addAction(action(c, "지금 보내기", openTab(c, id, "recover")));
        } else addCall(c, b);
        Msgs.nm(c).notify(id, b.build());
    }

    @Override
    public void onReceive(final Context c, final Intent i) {
        String a = i.getAction();
        final int id = i.getIntExtra("id", 1);
        String title = i.getStringExtra("title"), body = i.getStringExtra("body"), kind = i.getStringExtra("kind");
        if (ACT_FIRE.equals(a)) {
            notify(c, id, title, body, kind);
        } else if (ACT_DONE.equals(a)) {
            Msgs.nm(c).cancel(id);
        } else if (ACT_LATER.equals(a)) {
            Msgs.nm(c).cancel(id);
            /* 일정이 다시 맞춰져도 지워지지 않게 다른 번호로 예약 */
            ((AlarmManager) c.getSystemService(Context.ALARM_SERVICE)).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,
                    System.currentTimeMillis() + 30 * 60000L, fireIntent(c, 5000 + id % 1000, title, body, kind));
            Toast.makeText(c, "30분 뒤에 다시 알려 드릴게요", Toast.LENGTH_SHORT).show();
        } else if (ACT_REPLY.equals(a)) {
            Bundle in = RemoteInput.getResultsFromIntent(i);
            final CharSequence t = in == null ? null : in.getCharSequence(Msgs.KEY_REPLY);
            if (t == null) return;
            final PendingResult pr = goAsync();
            final String ids = i.getStringExtra("ids");
            new Thread(() -> {
                final boolean ok = Msgs.reply(c, t.toString(), ids);
                new Handler(Looper.getMainLooper()).post(() -> {
                    Msgs.nm(c).cancel(Msgs.NOTI);
                    if (ok) Toast.makeText(c, "병원에 답장을 보냈어요", Toast.LENGTH_SHORT).show();
                    else {
                        channels(c);
                        Msgs.nm(c).notify(Msgs.NOTI_FAIL, builder(c, CH_MSG).setContentTitle("답장을 보내지 못했어요")
                                .setContentText("눌러서 앱에서 다시 보내 주세요: " + t).setContentIntent(openTab(c, Msgs.NOTI_FAIL, "msg")).build());
                    }
                    pr.finish();
                });
            }).start();
        } else {
            schedule(c);
        }
    }
}
