# EDX-HEALTH for Android

One small app in two editions. The interface is the phone app's own page (`../server/pwa`), packed into the APK.

| Edition | Id | What it is |
| --- | --- | --- |
| **Lite** | `xyz.etworks.edxhealth.lite` | A companion to the hub on your computer |
| **Full** | `xyz.etworks.edxhealth` | Keeps its own journal on the phone; needs no hub |

Build (JDK 17, the Android SDK and Gradle 8.7 or newer):

```sh
gradle -p android assembleLiteRelease assembleFullRelease -PappVersion=0.1.0 -PappBuild=1
# android/app/build/outputs/apk/lite/release/app-lite-release.apk
# android/app/build/outputs/apk/full/release/app-full-release.apk
```

Guide: https://github.com/Edx-X11/EDX-HEALTH/wiki/Android-App
