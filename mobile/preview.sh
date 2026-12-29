#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -e android ]]; then
  echo "Use a clean checkout without a native android directory." >&2
  exit 1
fi
export EXPO_PUBLIC_TWIN_PREVIEW=1 EXPO_NO_DOTENV=1 CI=1
unset EXPO_PUBLIC_TWIN_ORIGIN TWIN_STORE_BUILD
node verify.cjs
./node_modules/.bin/expo prebuild --platform android --no-install
grep -Fq "applicationId 'com.twinstagram.pocket.preview'" android/app/build.gradle
# Expo's generated test keystore is only for the isolated preview ID.
(cd android && bash gradlew :app:assembleRelease -PreactNativeArchitectures=arm64-v8a --no-daemon --max-workers=2)
apk=android/app/build/outputs/apk/release/app-release.apk
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK required}}
tool=$(find "$sdk/build-tools" -name apksigner | sort -V | tail -1)
"$tool" verify "$apk"
unzip -tq "$apk"
unzip -Z1 "$apk" > android/preview-files.txt
grep -Fxq assets/index.android.bundle android/preview-files.txt
mkdir -p dist
cp "$apk" dist/Twinstagram-preview-arm64.apk
(cd dist && sha256sum Twinstagram-preview-arm64.apk > SHA256SUMS)
