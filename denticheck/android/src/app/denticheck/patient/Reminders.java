package app.denticheck.patient;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

/**
 * 병원에서 입력한 일정(약 시간, 회복 확인일, 실밥·내원일, 정기검진)을 휴대폰 알림으로 보냅니다.
 * 웹 화면이 DentiApp.setReminders(json)으로 일정을 넘겨 주면 여기에 저장하고 알람을 맞춥니다.
 */
public class Reminders extends BroadcastReceiver {
    static final String PREF = "denticheck";
    static final String CH = "denticheck_main";
    static final String ACT_FIRE = "app.denticheck.patient.REMIND";
    static final int JOB_ID = 7001;

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREF, Context.MODE_PRIVATE);
    }

    static void channel(Context c) {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(CH, "덴티체크 알림", NotificationManager.IMPORTANCE_HIGH);
            ch.setDescription("약 시간, 병원 방문일, 병원 답장 알림");
            c.getSystemService(NotificationManager.class).createNotificationChannel(ch);
        }
    }

    static PendingIntent fireIntent(Context c, int id, String title, String body, String tab) {
        Intent i = new Intent(c, Reminders.class).setAction(ACT_FIRE)
                .putExtra("id", id).putExtra("title", title).putExtra("body", body).putExtra("tab", tab);
        return PendingIntent.getBroadcast(c, id, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static String tabFor(String kind) {
        if ("check".equals(kind)) return "recover";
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
                PendingIntent pi = fireIntent(c, id, r.optString("title"), r.optString("body"), tabFor(r.optString("kind")));
                if (exact) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
                else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi);
                ids.put(id);
            }
        } catch (Exception ignored) {
        }
        p.edit().putString("ids", ids.toString()).apply();
        scheduleJob(c);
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

    static void notify(Context c, int id, String title, String body, String tab) {
        if (Build.VERSION.SDK_INT >= 33 && c.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0) return;
        channel(c);
        Intent open = new Intent(c, MainActivity.class).putExtra("tab", tab)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(c, id, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, CH) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_stat).setColor(0xFF3B71FE)
                .setContentTitle(title).setContentText(body)
                .setStyle(new Notification.BigTextStyle().bigText(body))
                .setAutoCancel(true).setContentIntent(pi);
        if (Build.VERSION.SDK_INT < 26) b.setPriority(Notification.PRIORITY_HIGH).setDefaults(Notification.DEFAULT_ALL);
        ((NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE)).notify(id, b.build());
    }

    @Override
    public void onReceive(Context c, Intent i) {
        String a = i.getAction();
        if (ACT_FIRE.equals(a)) {
            notify(c, i.getIntExtra("id", 1), i.getStringExtra("title"), i.getStringExtra("body"), i.getStringExtra("tab"));
        } else {
            schedule(c);
        }
    }
}
