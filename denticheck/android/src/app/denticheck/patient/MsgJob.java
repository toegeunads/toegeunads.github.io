package app.denticheck.patient;

import android.app.job.JobParameters;
import android.app.job.JobService;

/** 실시간 연결이 끊겨 있을 때를 대비해 약 15분마다 병원 메시지를 확인합니다 */
public class MsgJob extends JobService {
    @Override
    public boolean onStartJob(final JobParameters params) {
        new Thread(() -> {
            try {
                Msgs.check(this);
            } catch (Exception ignored) {
            }
            if (!LiveService.connected) LiveService.sync(this);
            jobFinished(params, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }
}
