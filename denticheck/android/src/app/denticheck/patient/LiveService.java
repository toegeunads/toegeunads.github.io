package app.denticheck.patient;

import android.app.Notification;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;

/** 병원 메시지를 바로 받기 위해 서버와 연결을 유지합니다 (회복 기간 동안, 설정에서 끌 수 있음) */
public class LiveService extends Service {
    static volatile boolean connected, ready;
    private volatile String key = "";
    private volatile boolean stop;
    private volatile HttpURLConnection con;
    private Thread th;

    /** 저장된 설정에 맞춰 켜거나 끕니다 */
    static void sync(Context c) {
        SharedPreferences p = Reminders.prefs(c);
        Intent i = new Intent(c, LiveService.class);
        boolean on = p.getBoolean("live", true) && !p.getString("pid", "").isEmpty() && Reminders.allowed(c);
        try {
            if (!on) {
                if (ready) c.stopService(i); // 켜지는 중이면 onStartCommand가 설정을 보고 스스로 끝냄
            }
            else if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i);
            else c.startService(i);
        } catch (Exception ignored) { // 앱이 뒤에 있어 못 켜는 때: 15분 확인이 대신함
        }
    }

    @Override
    public IBinder onBind(Intent i) {
        return null;
    }

    @Override
    public int onStartCommand(Intent in, int flags, int id) {
        Reminders.channels(this);
        Notification n = Reminders.builder(this, Reminders.CH_LIVE)
                .setContentTitle("병원 메시지를 기다리고 있어요")
                .setContentText("회복 기간이 끝나면 저절로 사라져요")
                .setShowWhen(false).setOngoing(true)
                .setContentIntent(Reminders.openTab(this, 9100, "settings")).build();
        try {
            if (Build.VERSION.SDK_INT >= 34) startForeground(9100, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            else startForeground(9100, n);
        } catch (Exception e) {
            stopSelf();
            return START_NOT_STICKY;
        }
        ready = true;
        SharedPreferences p = Reminders.prefs(this);
        String now = p.getString("code", "") + "/" + p.getString("pid", "");
        if (p.getString("pid", "").isEmpty() || !p.getBoolean("live", true)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (th != null && !now.equals(key)) { // 연결된 환자가 바뀌면 새로 연결
            final HttpURLConnection k = con;
            if (k != null) new Thread(k::disconnect).start();
        }
        if (th == null) {
            th = new Thread(this::loop, "live");
            th.start();
        }
        return START_STICKY;
    }

    void loop() {
        long wait = 3000;
        while (!stop) {
            long t0 = System.currentTimeMillis();
            try {
                listen();
            } catch (Exception ignored) {
            }
            connected = false;
            if (stop) break;
            wait = System.currentTimeMillis() - t0 > 60000 ? 3000 : Math.min(wait * 2, 120000);
            try {
                Thread.sleep(wait);
            } catch (InterruptedException e) {
                break;
            }
        }
    }

    void listen() throws Exception {
        SharedPreferences p = Reminders.prefs(this);
        String code = p.getString("code", ""), pid = p.getString("pid", "");
        if (code.isEmpty() || pid.isEmpty()) return;
        key = code + "/" + pid;
        con = (HttpURLConnection) new URL(Msgs.base(code, pid) + ".json").openConnection();
        con.setRequestProperty("Accept", "text/event-stream");
        con.setRequestProperty("Accept-Encoding", "identity");
        con.setUseCaches(false);
        con.setConnectTimeout(15000);
        con.setReadTimeout(75000); // 서버가 30초마다 신호를 보냄
        try {
            if (con.getResponseCode() != 200) return;
            BufferedReader r = new BufferedReader(new InputStreamReader(con.getInputStream(), "UTF-8"));
            connected = true;
            String line, ev = "";
            while (!stop && (line = r.readLine()) != null) {
                if (line.startsWith("event:")) ev = line.substring(6).trim();
                else if (line.startsWith("data:")) {
                    if ("put".equals(ev) || "patch".equals(ev)) arrived();
                    else if ("cancel".equals(ev) || "auth_revoked".equals(ev)) return;
                }
            }
        } finally {
            con.disconnect();
        }
    }

    void arrived() {
        PowerManager.WakeLock w = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "denticheck:msg");
        w.acquire(30000);
        try {
            for (int i = 0; i < 3 && !stop; i++) {
                try {
                    Msgs.check(this);
                    return;
                } catch (Exception e) {
                    Thread.sleep(2000);
                }
            }
        } catch (InterruptedException ignored) {
        } finally {
            if (w.isHeld()) w.release();
        }
    }

    @Override
    public void onDestroy() {
        stop = true;
        ready = false;
        connected = false;
        if (th != null) th.interrupt();
        final HttpURLConnection k = con;
        if (k != null) new Thread(k::disconnect).start();
        super.onDestroy();
    }
}
