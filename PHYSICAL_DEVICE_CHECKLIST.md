# JANSETU AI — Smartphone Physical-Device Testing Checklist

> Use this checklist when testing on real Android and iOS handsets after deploying both frontend and backend over verified HTTPS. Automated unit, PWA build, and Playwright tests do **not** substitute for real physical-device verification.

---

## 1. Viewport, Typography & Touch Usability (`320px–430px`)
- [ ] Verify clean rendering with zero horizontal overflow at `320px` (SE), `360px` (budget Android), `390px` (iPhone), and `430px` (Pro Max / Plus).
- [ ] Confirm regional scripts (`मराठी`, `हिन्दी`, `বাংলা`, `తెలుగు`, `தமிழ்`, `ગુજરાતી`) render with crisp Noto Sans glyphs and zero line-height clipping.
- [ ] Confirm all buttons, navigation capsules, language modal tiles, and checkboxes feel comfortable with one-handed thumb taps (`>= 44px` height).
- [ ] Verify horizontal 7-step navigation strip swipes smoothly on narrow phones without pushing the conversational workspace below the fold.
- [ ] Verify bottom conversation composer stays reachable above the mobile soft keyboard (`16px` input font prevents iOS Safari auto-zoom).

## 2. PWA Installation & Standalone Mode
- [ ] **Android (Chrome / Edge):** Verify native `Install App` banner / button triggers home-screen installation, launches cleanly in `standalone` display mode with `#075A92` theme color, and displays the crisp `JS` icon.
- [ ] **iOS (Safari):** Verify Share → `Add to Home Screen` adds `JANSETU AI` with `apple-touch-icon-180.png`, and launches standalone without Safari address chrome.
- [ ] Verify QR code scanned on a second smartphone opens the verified HTTPS URL directly.

## 3. Mobile Microphone, Audio Formats & Voice Interaction
- [ ] Allow microphone permission prompt over HTTPS and verify `Voice Dictation` captures regional speech accurately across noisy rooms.
- [ ] Test **denied** microphone permission on Android/iOS and confirm non-blocking fallback lets citizens continue seamlessly via text.
- [ ] Verify audio encoding: Android Chrome (`audio/webm;codecs=opus` / `.webm`) and iOS Safari (`audio/mp4` / `.m4a`) transcribe reliably via `POST /api/v1/speech/transcribe`.
- [ ] Verify `Voice Conversation` mode stops active TTS playback immediately when the microphone starts (zero echo feedback loop).
- [ ] Test iOS Safari async `.play()` autoplay policy: confirm `AudioPlayer` falls back gracefully to a one-tap `Play` prompt without showing a false network error.

## 4. Core Citizen Workflows & External Links
- [ ] Confirm `DocumentChecklist` file upload opens smartphone camera / photo gallery / PDF picker cleanly (and respects `OCR_ENABLED=false` when disabled).
- [ ] Confirm official portal links (`sjsa.maharashtra.gov.in`, `scholarships.gov.in`, `aaplesarkar.mahaonline.gov.in`) open in new browser tabs without losing standalone PWA session state when returning.
- [ ] Switch across all 7 languages mid-journey and verify saved facts, selected scheme, and checklist state remain preserved.

## 5. Offline Handling, Service Worker Caching & Safe App Updates
- [ ] Toggle Airplane Mode mid-session: confirm offline banner renders immediately while local session credentials and screen content remain intact; restore network and tap `Retry Connection`.
- [ ] Verify via Browser DevTools → Application → Cache Storage that **no** `/api/v1/*` responses, conversation turns, uploaded documents, or session tokens are cached by the service worker (`NetworkOnly` + `Cache-Control: no-store`).
- [ ] Deploy an updated frontend build while a session is open (`powershell -ExecutionPolicy Bypass -File scripts\rebuild_https_preview.ps1` for temporary HTTPS preview, keeping the same tunnel URL): reopen/refresh the installed PWA, verify the `Update App Safely` banner appears, tap `Update App Safely`, and confirm the active guest session resumes cleanly from Firestore after reload.
