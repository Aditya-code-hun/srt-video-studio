# Privacy Policy — SRT Video Studio (Android)

**Effective date:** 3 December 2026  
**App version covered:** 2.1.2  
**Developer:** Aditya-code-hun

This policy applies to the Android APK of SRT Video Studio distributed from this GitHub repository. It does not cover separately hosted web deployments or third-party websites.

## 1. Information the app handles

SRT Video Studio does not require an account. When you use the app, you select subtitle (.srt), image, and optional audio files through Android's file picker. The app processes those selected files on your device to create an MP4 video.

The app may temporarily create working files and the exported video in its app-specific storage while processing. These files are not intentionally uploaded to a developer-controlled server or cloud service by the Android app. The app does not include advertising or analytics SDKs in version 2.1.2.

## 2. Permissions and network access

The app requests Android's Internet permission because its embedded local processing interface communicates with a local server running on the same device. In the Android version covered by this policy, that local connection is used for app functionality; it is not intended to send your selected media to a remote server.

## 3. Storage and deletion

Selected media is handled for video generation. Temporary working files are removed by the processing workflow when a job finishes or fails. The generated video remains in the app's app-specific storage until you save/export it or the app's data is cleared. Uninstalling the app removes its app-specific data, subject to Android system behavior.

## 4. Sharing and third parties

The Android app does not sell your personal information. It does not intentionally share selected media with the developer or third-party analytics/advertising services. If you choose to share an exported video using another app, that app's privacy policy applies.

## 5. Children's privacy

The app is a general-purpose video utility and does not knowingly collect personal information from children. It does not provide account registration or social features.

## 6. Security

Processing is performed locally on your device in the Android app's private application environment. Keep your device secured and install the app only from a source you trust.

## 7. Changes to this policy

This policy may be updated when app functionality or data practices change. The latest version will be published in this repository. Material changes will be reflected by updating the effective date above.

## 8. Contact and support

For privacy questions or support requests, open an issue in the project's GitHub repository:

https://github.com/Aditya-code-hun/srt-video-studio/issues

---

**Important scope note:** A separately hosted web version of SRT Video Studio may process uploaded files on its hosting server. This Android policy does not apply to that web deployment.
