# Preview build and handoff

## Try the web application

Install Docker with Compose v2 and start Docker. Use Bash, including WSL with Docker integration on Windows. Choose one starting point.

- In a repository checkout, run `bash start-preview.sh`. The launcher builds the local image from source.
- To run without rebuilding, sign in to GitHub and open the [verification workflow](https://github.com/VishwanathArchakMR/Twinstagram/actions/workflows/phase2.yml). Choose a successful main push and download Twinstagram-web-api-worker. Extract the whole archive into a fresh folder and run `bash start-preview.sh` there. Use the Linux x86-64 Docker engine for this image. The script checks the image checksum and uses the revision tag. Keep the archive separate from a source checkout.

Visit [Twinstagram](http://127.0.0.1:8765), create two synthetic accounts in separate browser profiles and share a circle invitation privately between them. Publish an offer with one account and save a matching goal with the other. Start a daily brief in Memory. The worker checks for matches. No model, payment or email credentials are required for that exercise.

Stop the stack with `docker compose -f compose.preview.yaml down`. The preview volume persists across runs. Do not add -v unless you intend to erase the local preview data. The default preview is limited to 20 accounts and bound to the loopback interface. Never expose it as a hosted service. It uses SQLite, local trust defaults and HTTP. Hosted deployments use a separate configuration with paused registration.

## Mobile previews

| Target | What to download | How to use it |
|---|---|---|
| Android ARM64 | [Android preview](https://github.com/VishwanathArchakMR/Twinstagram/actions/workflows/android-preview.yml) → Twinstagram-preview-arm64 | Extract the archive. Verify SHA256SUMS. The APK contains the JS bundle and uses Expo's debug signing configuration for testing. Use only the trusted project artifact on a test device. |
| iOS Simulator | [iOS simulator preview](https://github.com/VishwanathArchakMR/Twinstagram/actions/workflows/ios-preview.yml) → Twinstagram-iOS-Simulator | Extract both ZIP layers. On a Mac with Xcode and a matching simulator architecture, boot Simulator and drag TwinstagramPreview.app into it. This unsigned build cannot be installed on an iPhone. |
| Embedded JS | Twinstagram-mobile-bundles from the verification workflow | Verify the checksums. These Hermes bundles require a compatible native runtime. They are not installers. |

Artifacts expire after seven days. Save the originals and their digests privately. To regenerate a native preview, open its workflow, select Run workflow and choose main. The verification workflow packages the web image and mobile bundles on main pushes. Manual staging deployment is separate and remains off by default.

The previews use a separate application identifier ending in .preview. An offline notebook works without a server. For online testing, provide an operator-approved HTTPS origin, review it on the device, then sign in with an existing synthetic account. The loopback web preview is not reachable from a phone. Do not use a public tunnel to expose its open signup mode. Test credentials go to the server you choose.

## Store and hosted releases

The production EAS profile requires EXPO_PUBLIC_TWIN_ORIGIN and rejects preview mode. Confirm identifiers and ownership before registering apps. Configure EAS, release signing, push credentials and the intended HTTPS environment. Generate and test store packages on physical devices. Check recovery, network interruption, wrong server selection, push consent, permission revocation and sign-out. A mobile build succeeding does not verify delivery or store acceptance.

Use the [private cohort procedure](PHASE23.md) before hosting. The worker progress probe reports local maintenance completed within 120 seconds. For Compose, ops/verify_stack.sh confirms that both API containers and the worker are healthy and use the expected image. API checks include the client entry point and registration policy. This check runs after startup and does not roll back an unsuccessful deployment. Keep the backup and compatible prior image until smoke tests pass.
