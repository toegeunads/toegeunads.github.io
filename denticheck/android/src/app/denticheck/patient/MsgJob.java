package app.denticheck.patient;

import android.app.job.JobParameters;
import android.app.job.JobService;
import android.content.SharedPreferences;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.Iterator;

/** 앱이 꺼져 있어도 병원 답장이 오면 알림으로 알려 줍니다 */
public class MsgJob extends JobService {
    static final String SERVER = "https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app";

    @Override
    public boolean onStartJob(final JobParameters params) {
        new Thread(() -> {
            try {
                check();
            } catch (Exception ignored) {
            }
            jobFinished(params, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }

    void check() throws Exception {
        SharedPreferences p = Reminders.prefs(this);
        String code = p.getString("code", ""), pid = p.getString("pid", "");
        if (code.isEmpty() || pid.isEmpty()) return;
        URL u = new URL(SERVER + "/denticheck/clinics/" + URLEncoder.encode(code, "UTF-8") + "/messages/" + URLEncoder.encode(pid, "UTF-8") + ".json");
        HttpURLConnection con = (HttpURLConnection) u.openConnection();
        con.setConnectTimeout(10000);
        con.setReadTimeout(10000);
        if (con.getResponseCode() != 200) return;
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        try (InputStream in = con.getInputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        }
        String body = bo.toString("UTF-8").trim();
        if (body.isEmpty() || "null".equals(body)) return;
        JSONObject all = new JSONObject(body);
        String seen = p.getString("seenAt", "");
        boolean first = seen.isEmpty();
        String newest = seen, lastText = null;
        int count = 0;
        Iterator<String> it = all.keys();
        while (it.hasNext()) {
            JSONObject m = all.optJSONObject(it.next());
            if (m == null || !"clinic".equals(m.optString("from"))) continue;
            String at = m.optString("at");
            if (at.compareTo(newest) > 0) newest = at;
            if (!first && at.compareTo(seen) > 0 && !m.has("readAt")) {
                count++;
                lastText = m.optString("text");
            }
        }
        if (newest.isEmpty()) newest = "0";
        p.edit().putString("seenAt", newest).apply();
        if (count > 0) {
            String name = p.getString("clinic", "");
            Reminders.notify(this, 9001, (name.isEmpty() ? "병원" : name) + "에서 답장이 왔어요",
                    count > 1 ? "새 메시지 " + count + "개 · " + lastText : lastText, "msg");
        }
    }
}
