<div align="center">

<img src="brand/rebranch-app-icon-v2.png" alt="Rebranch app icon" width="112">

# Rebranch

**Your physio's home exercises, read aloud, counted with you, and kept in your hands.**
Voice-first home exercise for people doing physiotherapy, built on hybrid on-device + cloud AI with Firebase AI Logic.

[![Live app](https://img.shields.io/badge/Live_app-rebranch.web.app-07576A)](https://rebranch.web.app)
[![Firebase AI Logic](https://img.shields.io/badge/Firebase_AI_Logic-hybrid_inference-FFCA28?logo=firebase&logoColor=black)](https://firebase.google.com/docs/ai-logic/hybrid-on-device-inference)
[![Gemini Nano](https://img.shields.io/badge/Gemini_Nano-on--device-4285F4?logo=googlegemini&logoColor=white)](https://developer.chrome.com/docs/ai/built-in)
[![App Check](https://img.shields.io/badge/App_Check-reCAPTCHA_Enterprise-34A853)](https://firebase.google.com/docs/app-check)
[![Tests](https://img.shields.io/badge/checks-387_passing-2ea44f)](#tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

<img src="docs/screens/hero.png" alt="Rebranch on a phone: Today with Morning and Evening plans, Library body map, exercise steps, a counted session, and All done showing what Gemini heard on device" width="100%">

</div>

**Try it now: [rebranch.web.app](https://rebranch.web.app)** (Google Chrome desktop for on-device Gemini Nano)

## Quick start

1. Download the [MercyOne post-op home exercise program PDF](https://github.com/amyfolio/rebranch/raw/refs/heads/main/docs/mercyone-post-op-home-exercise-program.pdf).
2. Open [Rebranch](https://rebranch.web.app/) while online. On your first visit, tap **Next ? Next ? Got it**.
3. Open **My plan → Scan a therapist's sheet → Upload a photo or PDF**. If the app asks to use Google's AI, tap **Yes**, then select the downloaded PDF.
4. In **Review plan**, compare the extracted exercises and doses with PDF pages **6?7**. Open an exercise to review its source page and check any entries marked **Needs details**. Rebranch automatically prioritizes up to four pages from the packet for extraction.
5. Tap **Save plan** and, if asked, **Yes, it's my plan now**. Open **My therapist's sheet** in **My plan** to see the saved exercises and original page previews.

The MercyOne handout is a third-party sample for evaluating the import flow. If online import is unavailable, use **My plan → Choose from the library** to add **Sit to stand**, then open that plan and select **Start routine**.

## Built for #BuildHybridAI 2026

Rebranch uses **Firebase AI Logic hybrid inference** as its core, not as an add-on. Every AI job picks its route on purpose:

| Firebase AI Logic feature | Where it's used |
|---|---|
| `getAI()` with `GoogleAIBackend` and `getGenerativeModel()` | [`ai/rebranch-ai.js`](ai/rebranch-ai.js), the single entry point the app imports |
| `InferenceMode.PREFER_IN_CLOUD`, `PREFER_ON_DEVICE`, `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD` | Chosen per job and per connectivity in [`ai/client.js`](ai/client.js) |
| Structured output: `responseSchema` (cloud) and `responseConstraint` (on-device), the same JSON schema for both | [`ai/schemas.js`](ai/schemas.js) |
| Multimodal on-device input (`expectedInputs: image`) | Offline reading of a photographed exercise sheet |
| Firebase App Check with reCAPTCHA Enterprise | Every cloud call; requests fail closed without a token |
| Firebase Hosting + service worker | Web app that reopens offline after the first visit |

**Why hybrid matters here:** a physio session happens on the floor, often with no free hands and patchy Wi-Fi. The spoken check-in ("I stopped at five, it was hard") must work instantly and offline, so it runs on **Gemini Nano on-device**. Reading a photographed sheet with handwriting and crossed-out doses needs a stronger model, so it **prefers the cloud** and falls back to on-device when offline.

## The problem

After physiotherapy, people go home with a paper sheet or a PDF from HEP2go, PhysiApp or MedBridge. Patients lose the sheet, can't read the small print mid-exercise, lose count, and forget what to tell their therapist next visit. Clinic apps lock the plan inside one provider's system and assume screen confidence.

## The solution

Rebranch turns the sheet the patient already has into a guided, voice-led session they control:

1. **Bring in the plan.** Photograph or upload the therapist's sheet (photo or PDF), or build a plan from the Library. Rebranch reads the exercises, sets, reps, holds and side, then reads them back aloud.
2. **Confirm, never guess.** If the sheet is unclear or two doses conflict, the field stays empty. The patient picks from a crop of their own sheet. An imported sheet only becomes the current plan after "Is this still your plan?", and it never overwrites plans the patient made.
3. **Exercise hands-free.** Each plan (the therapist's sheet, Morning, Evening or a named plan) has its own routine. Rebranch counts each rep aloud, times holds and switches sides. Saying "pause" or "next" works hands-free.
4. **Say how it went.** "I stopped at five, my knee hurt" is understood on-device and saved as 5 done, hard, some pain, with counts kept only if they were actually said. The All done screen shows what was heard and where Gemini ran.
5. **Bring it to the therapist.** My log shows the week and the patient's own notes, ready to show or send at the next visit.

## Key features

- **Voice first, buttons as fallback.** Large type, no settings, typing only as a fallback, so the screen stays out of the way mid-exercise.
- **Library with a body map.** 28 exercises browsed by tapping a body area (shoulder to ankle), each with an illustration, steps and the dose from the National Stroke Association's own videos.
- **Talk to me.** "What can you do?", "Show me heel slide", "Add that to my routine". Rebranch asks before it changes the plan, and every change can be undone.
- **Plans of your own.** The therapist's sheet, Morning, Evening and named plans stay separate; each has its own routine on Today.
- **Voice membrane.** A procedural WebGL orb ([`app/voice-orb.js`](app/voice-orb.js)) shows listening, thinking and speaking, and stretches with every counted rep. No video files, no extra AI calls, reduced-motion aware.
- **Works offline.** The app and the on-device model keep working with no connection after the first visit.
- **Plan provenance.** Every plan shows where it came from (clinic, issue date, sheet format) and whether the patient has confirmed it.
- **Check my form.** For Heel slide and Sit to stand, on-device camera tracking estimates reps and gives cues about visible movement. For Sit to stand, it can flag a short rise or a rushed return.

## Brand concept

<img src="docs/brand/brand-board.png" alt="Rebranch brand board: frosted-glass sprout logo, palette of petrol, mint, ice aqua and lavender, the voice membrane, a frosted-glass card and the body map" width="100%">

- **The name.** Recovery after an injury or illness means rebuilding movement: new connections between nerves and muscles, and joints learning to reach again. Rebranch joins that with a plant putting out new branches.
- **The logo.** A petrol-teal sprout with a spiral stem on a frosted-glass tile. Growth that starts small and keeps going.
- **Calm by design.** Exercising at home is focus time, so Rebranch feels closer to a meditation app than a fitness tracker: soft gradients, petrol, mint, ice aqua and lavender, and one frosted-glass material for every card and control.
- **The voice membrane.** Instead of a waveform, the voice is an elastic membrane ([`app/voice-orb.js`](app/voice-orb.js), procedural WebGL) that stretches with each counted rep and settles back to rest, a picture of movement returning.
- **The body map.** A hand-drawn body sketch with tap targets. The chosen area glows soft red as a place to work on, never a diagnosis.
- **Research behind it.** I mapped competitors' visual identities, from rehab apps such as Hinge Health and Caspar Health to calm apps such as Calm and Headspace, and found a wall of greens and blues. I also looked at physiotherapy's own culture and art, from Leonardo da Vinci's anatomical studies to frame-by-frame motion studies, before choosing this direction.

## Screens

<img src="docs/screens/desktop-library.png" alt="Rebranch on desktop: Library with the body map, area list and shoulder exercises" width="100%">

| Today | My plan | Exercise | All done | My log |
|---|---|---|---|---|
| <img src="docs/screens/1-today.png" width="160"> | <img src="docs/screens/2-my-plan.png" width="160"> | <img src="docs/screens/4-exercise.png" width="160"> | <img src="docs/screens/6-all-done.png" width="160"> | <img src="docs/screens/7-my-log.png" width="160"> |

## Flows

Step-by-step desktop captures of the main flows. Click an image to see it full size. These were captured with the app's test AI, a fictional sheet and example data, so step 4 of the first flow shows a "Simulated" label.

The [flow video collection](https://github.com/amyfolio/rebranch/releases/tag/flow-videos) has five individual MP4s.

### 1. Bring in a therapist's sheet
[Download the sheet import recording](https://github.com/amyfolio/rebranch/releases/download/flow-videos/03-scan-a-sheet.mp4)

<img src="docs/flows/1-bring-in-a-sheet.png" alt="My plan, tap +, choose photo, upload, manual or voice, Gemini drafts the plan with unclear doses left open, confirm it is the current plan, saved beside your own plans" width="100%">

### 2. Library to my plan
[Download the Library recording](https://github.com/amyfolio/rebranch/releases/download/flow-videos/01-library.mp4) · [Download the Choose from Library recording](https://github.com/amyfolio/rebranch/releases/download/flow-videos/02-choose-from-library.mp4)

<img src="docs/flows/2-library-to-plan.png" alt="Tap a body area, see its exercises, open steps and Check my form, add with a starting dose, added to Morning" width="100%">

### 3. Hands-free routine
<img src="docs/flows/3-hands-free-routine.png" alt="Example Sit to stand routine from Today through the Get into position countdown, spoken rep count, check-in, and All done summary" width="100%">

The screens use an example Sit to stand plan and check-in.

### 4. Talk to me
[Download the Talk to me recording](https://github.com/amyfolio/rebranch/releases/download/flow-videos/05-talk-to-me.mp4) (simulated speech input and synthesized audio)

<img src="docs/flows/4-talk-to-me.png" alt="Ask what can you do, show me heel raise, add that to my routine asks first, added with undo" width="100%">

### 5. Check my form
[Download the iPhone form-check recording](https://github.com/amyfolio/rebranch/releases/download/flow-videos/04-check-my-form.mp4)

<img src="docs/flows/5-check-my-form.png" alt="Open Sit to stand in the Library, then see iPhone camera tracking while sitting at 00:27 and standing at 00:43" width="100%">

Steps 2 and 3 show camera tracking, a movement cue, and estimated rep progress in an iPhone test. For the exercise technique, open the **How to do it** video in the Sit to stand Library entry.

### 6. My log for the therapist
<img src="docs/flows/6-my-log.png" alt="Today's log and notes, then choose what to send to the therapist" width="66%">

## How it works

```mermaid
flowchart LR
  A["Sheet photo"] -->|online + consent| B["Gemini (cloud)<br/>PREFER_IN_CLOUD"]
  A -->|offline| C["Gemini Nano<br/>ONLY_ON_DEVICE"]
  D["Spoken check-in"] --> C
  E["Voice command"] -->|PREFER_ON_DEVICE| C
  B --> F["Schema-validated JSON"]
  C --> F
  F --> G["Patient confirms"]
  G --> H["Local plan + log"]
```

| Job | Route | Why |
|---|---|---|
| `extractPlan`: read the exercise sheet | `PREFER_IN_CLOUD` when online and consented, else `ONLY_ON_DEVICE` | Handwriting and mixed print need the cloud model; on-device drafts drop the side to "check side" because the small model guessed it |
| `parseCheckIn`: "I stopped at five, it was hard" | `ONLY_ON_DEVICE` | Short, private, must work mid-session offline |
| `voiceTurn`: free-form voice commands | `PREFER_ON_DEVICE`, `ONLY_ON_DEVICE` offline | Low latency; words stay local when possible |
| `visitSummary`: note for the therapist | `ONLY_IN_CLOUD` | Longer patient-owned summary with no clinical advice (AI module; wired to the share flow next) |

**Safety rules enforced in code** ([`ai/client.js`](ai/client.js), covered by [`ai/tests`](ai/tests)): model output is validated against the schema before use. A dose that isn't on the sheet stays `null`. Conflicting doses are never resolved by the model. A completed count is kept only when the person said it. A cloud failure never turns into an invented local result.

## Privacy

- Plans, logs and notes stay in the browser on the patient's device. There is no account and no server database.
- A sheet photo goes to the cloud model only after the patient agrees on screen. Without consent, exercises are added by voice instead.
- The service worker caches app files only and never caches AI requests.
- The extraction prompt forbids returning access codes, patient names, phone numbers, emails or addresses printed on a sheet.

## Limitations

- On-device inference needs Google Chrome desktop with Gemini Nano available. On other browsers the app uses the cloud route or simple voice commands.
- On low-memory GPUs, on-device sheet reading can fail, so online sheet reading prefers the cloud.
- The speaking animation follows word timing from the browser's speech engine, which doesn't expose its audio.
- Rebranch is not a medical device. It does not diagnose, prescribe or change a plan; it follows the plan the patient's therapist gave them.

## Quick start

**Prerequisites:** Python 3 (static server), Node 18+ (AI tests), Google Chrome 139+ desktop for on-device AI.

```bash
git clone https://github.com/amyfolio/rebranch.git
cd rebranch
python -m http.server 8765 --bind 127.0.0.1
```

Open:

- `http://127.0.0.1:8765/app/?ai=real`: real Firebase AI Logic (cloud + Gemini Nano)
- `http://127.0.0.1:8765/app/?ai=mock`: no network, mocked AI with the same contract

Fictional exercise sheets to try are in [`app/test-sheets/`](app/test-sheets/). To use your own Firebase project, set `firebaseConfig`, `appCheckSiteKey` and `cloudModel` in [`ai/config.js`](ai/config.js). For localhost testing with App Check, register a [debug token](https://firebase.google.com/docs/app-check) in the browser console and never commit it.

## Tests

```bash
cd ai && node --test tests/*.test.js      # 64 tests: routing, schema validation, safety rules
cd .. && python tests/ui_checks.py        # 260 end-to-end checks (Playwright, server above running)
python tests/pose_checks.py               # 59 form-check and camera-control checks
python tests/webkit_checks.py             # 4 Safari/WebKit checks
```

## Deploy

```bash
python tools/stage_hosting.py --rebranch  # stages the app at / into rebranch-site/, refuses debug tokens
npx firebase-tools deploy --only hosting --config firebase.rebranch.json --project <your-project>
```

## Project structure

```text
app/                 the Rebranch web app
  index.html         screens, voice flow, session player, local storage
  sw.js              offline cache (app files only)
  voice-orb.js       procedural WebGL voice membrane
  test-sheets/       fictional exercise sheets
ai/                  Firebase AI Logic runtime
  rebranch-ai.js     getAI / getGenerativeModel / App Check
  client.js          per-job hybrid routing, validation, safety rules
  schemas.js         JSON schemas shared by cloud and on-device
  rebranch-ai.mock.js  offline mock with the same contract
  contract.json      frontend-backend contract
  tests/             node:test suite
tests/               Playwright UI and form-check checks
tools/               hosting stage script
design/              voice membrane state playground
docs/screens/        screenshots
brand/               logo files
```

## License

[MIT](LICENSE) © 2026 amyfolio
