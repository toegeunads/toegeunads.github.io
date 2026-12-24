#!/bin/bash
# 덴티체크 환자 앱 APK 빌드 (Android SDK build-tools 35, platform 34 필요)
# 사용: ANDROID_HOME=/경로/sdk KS=/경로/keystore.jks KS_PASS=비밀번호 ./build.sh
set -e
cd "$(dirname "$0")"
BT=$ANDROID_HOME/build-tools/35.0.0; JAR=$ANDROID_HOME/platforms/android-34/android.jar
VER_CODE=${VER_CODE:-5}; VER_NAME=${VER_NAME:-1.4}
rm -rf out && mkdir -p out/res out/gen out/classes
$BT/aapt2 compile --dir res -o out/res/
$BT/aapt2 link -I $JAR --manifest AndroidManifest.xml -A assets out/res/*.flat --java out/gen \
  --min-sdk-version 24 --target-sdk-version 34 --version-code $VER_CODE --version-name $VER_NAME -o out/base.apk
javac -source 8 -target 8 -Xlint:-options -classpath $JAR -d out/classes $(find src out/gen -name '*.java')
$BT/d8 --lib $JAR --min-api 24 --release --output out $(find out/classes -name '*.class')
(cd out && zip -q base.apk classes.dex)
$BT/zipalign -f -p 4 out/base.apk out/aligned.apk
$BT/apksigner sign --ks "$KS" --ks-pass env:KS_PASS --out out/denticheck.apk out/aligned.apk
$BT/apksigner verify --print-certs out/denticheck.apk | head -3
