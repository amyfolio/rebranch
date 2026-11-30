# PlanPocket AI adapter

```mermaid
flowchart LR
  P[Sheet photos] --> H[Prefer on-device]
  H --> L[Local model]
  H --> C[App Check + cloud]
  L --> R[Validate + read back]
  C --> R
```

Status: **real cloud summary and photo extraction succeeded**, as verified by the coordinator and recorded in `build/CHANGELOG.md`: fictional `visitSummary` returned `ok:true`, `route:cloud`, 3743 ms with App Check passing; fictional-sheet extraction returned three exercises in 4567 ms, and integrated app real read-back ran in 4130 ms with cloud consent. The coordinator reran the latest prompt/read-back fixes on the fictional sheet: cloud success in 3689 ms, heel slides with no phantom hold uncertainty, plain spoken clarification, and "as tolerated" still unresolved. This backend agent has not independently rerun those browser calls. These checks cover one fictional sheet, not general transcription accuracy. On-device inference remains untested; nothing deployed. `config.js` contains public Firebase configuration and the public reCAPTCHA Enterprise site key. The frontend core app also supports the labelled mock.

## Frontend use

### Voice mode — contract v0.4

`voiceTurn({ said, context: { screen, plan, doneToday, lastAction } })` accepts a transcript, never audio, and returns a proposed action. Speech recognition, the voice-mode screen, persistence, navigation and undo execution belong to the frontend. Context plan records are whitelisted to name/dose/side; sheet text is excluded. Calls are single-turn, with no model chat history, storage or audio upload added. This matches Firebase's documented [single-turn structured hybrid path](https://firebase.google.com/docs/ai-logic/hybrid/web/get-started).

With voice cloud consent and connectivity, routing is PREFER_ON_DEVICE with App Check preflight. Otherwise it is ONLY_ON_DEVICE. Consent is checked again after asynchronous attestation, before sending input. Scope permission to the voice turn and revoke it afterward, even after errors:

```js
import { configurePlanPocketAI, voiceTurn } from './planpocket-ai.js';
configurePlanPocketAI({ allowCloud: voiceCloudConsent });
try {
  const result = await voiceTurn({ said: transcript, context: { screen, plan, doneToday, lastAction } });
  // Only after ok:true: apply the proposed action. Never replace a real error with mock actions.
} finally {
  configurePlanPocketAI({ allowCloud: false });
}
```

Output actions are log/note/start/list/add/find/undo/end/none. `add` is present only for add; note/query are empty for other actions. Completion and add dose/side values require exact quoted speech evidence; numeric evidence supports English numbers and explicit minute-to-second holds. Unsupported numbers are cleared, never replaced with plan targets. Note preserves the entire patient transcript, and find returns a spoken query only—no search grounding, library integration or invented links. Internal evidence is omitted from public output. Pain stop takes precedence over every proposed mutation, with a short stop/tell-therapist reply. Replies have at most 20 whitespace-separated words. Mock voiceTurn always returns Simulated/none and no completion; it does not interpret speech.

These guards limit unsupported outputs but cannot establish intent, evidence accuracy or clinical safety for all speech. Voice counts remain interpretations of the supplied transcript; real speech recognition is outside this module. The numeric evidence checker deliberately leaves unsupported number formats unresolved. Invalid intent/schema returns a speakable failure. No Gemini Live or medical advice is included. Coordinator verified real cloud voiceTurn through the app with voice consent: log five against target ten (done five, effort hard), no-count log (done null), note, find, list and frontend-owned undo. Frontend checks 72/72 reported. Coordinator then verified clinician-given bridges ten times/two sets as add (confirmed and added), with completed bridges ten/easy remaining log. A later unspoken pain=none inference exposed a separate issue: the latest staged schema requires quoted pain evidence, leaves unmentioned pain null and replaces unsupported pain claims in spoken reply. Coordinator verified the 53-test build live: ten times/felt easy -> done 10, effort easy, pain null; ten times/no pain at all -> pain none; sharp pain/had to stop -> model action none and frontend local stop rule records pain stop and speaks stop/tell therapist. The coordinator restaged/redeployed the approved preview; frontend checks 72/72 reported. On-device execution and actual iPhone speech recognition remain separate unverified checks.

Current extraction contract is **v0.3, Eliv option B**: only plain exercise names, dose and side. No instruction prose is copied or paraphrased. Model output omits `notes`; the adapter adds `notes: ''` to preserve the public field. The original photo must remain in My plan, available full size for all instructions and precautions. Catalogue codes are removed, meaningful variations/position retained, and names are never replaced from a library. The prior verbatim-notes policy below is superseded by this decision. Coordinator verified v0.3 live on both previously refused sheets plus MedBridge and handwritten DPT controls: 4/4 cloud success in 2.3–4.0 seconds, notes empty, plain names and vague doses not guessed. The candidate-evidence follow-up below also passed real reruns and is in the approved iPhone preview.

```js
// During prototyping:
import { extractPlan, parseCheckIn, visitSummary } from '../../build/ai/planpocket-ai.mock.js';
// For real requests, import the same functions from planpocket-ai.js instead.
```

All functions take the single object argument in `build/ai-contract.json`. Results are plain objects. Check `ok` before reading payload fields or showing an inference route; the route on an error identifies the attempted path only. For mocks, show **Simulated** whenever `simulated === true`; never describe a mock as On device or Cloud inference. Render all generated text as text, never HTML.

Configure the real module before use:

```js
import { configurePlanPocketAI, extractPlan } from './planpocket-ai.js';
// Config and App Check site key come from config.js, or can be supplied here.
// After the user agrees to send the selected input to cloud inference:
configurePlanPocketAI({ allowCloud: true });
const result = await extractPlan({ images: selectedPageBlobs, hint: spokenClarification });
// Revoke cloud permission for subsequent calls:
configurePlanPocketAI({ allowCloud: false });
```

Cloud is off by default, and consent is not persisted by this module. No storage, telemetry or sharing is added. Offline or without consent, extraction is ONLY_ON_DEVICE. Online with consent it is PREFER_ON_DEVICE. A local result flagged as handwriting/uncertain gets one explicit cloud-only reread. All potentially cloud-reaching calls require successful App Check token retrieval first; the Firebase SDK attaches attestation to the request. If attestation fails, the call fails closed. Configure App Check enforcement in the project console too; code alone cannot prove server enforcement. An offline session first needs the browser to have cached the SDK modules and downloaded its local model; no service worker or cold-start offline guarantee is included.

`parseCheckIn` runs only on-device. Exact next/repeat/pause commands use local rules without Firebase initialization. These commands return a spoken acknowledgement with `done: null`; the frontend owns navigation and must never count a command as completed exercise. Natural speech on unsupported phones returns no-model; the contract does not allow silently sending it to the cloud. Numeric `fieldFix.value` is a number, side/name/notes are strings; every correction remains a proposed change for user confirmation. No clinician dose is inferred from a library.

`visitSummary` is cloud only, with the same consent/App Check requirements. Pass only the selected saved records. AI summaries and check-ins remain model interpretations; validation cannot establish factual or clinical accuracy.

Images: 1–4 JPEG/PNG Blobs, 1 byte–5 MiB each. Use smaller camera captures to keep the local token budget reasonable; oversized or complex multi-page input can still exceed the local model's context. Validate output fields and uncertainty before saving a plan. The adapter supplies empty notes, adds missing uncertainty flags, clears ambiguous dose values and rebuilds spoken dose text from validated fields. Broad transcription fidelity, handwriting detection and correction accuracy remain unverified.

### extractPlan provenance — contract v0.5 (2026-11-29, additive)

Each exercise now also has `conflicts` and `box`; the result has a top-level `source`. All v0.4 fields and behavior are unchanged.

- `conflicts`: always present. Only fields with more than one distinct candidate value, e.g. `{ reps: [10, 15] }` (sheet order, numbers or side labels). Built in code from the model's internal `doseCandidates` before they are deleted. The field itself stays `null` and in `unclear`; nothing is chosen. Candidates carry no printed/handwritten label, so the real read-back still asks "how many times" without speaking either value.
- `box`: `[ymin, xmin, ymax, xmax]` integers 0–1000 relative to page `page` (Gemini bounding-box convention), covering the dose text and handwritten marks, or `null`. Missing, wrong-length, non-integer, out-of-range or inverted boxes become `null` before validation; a bad box never fails the read.
- `source`: `{ family, clinic, issued, codePresent }`. `family` is one of hep2go, physitrack, medbridge, clinic-leaflet, handwritten, unknown (best guess; invalid → unknown). `clinic` (≤120) and `issued` (≤40) become `''` if they contain an email, a URL or 6+ digits (including spaced phone groups; date-shaped values like 2026-11-12 are kept). `codePresent` is `true` only for a literal boolean true; the code itself is never requested or returned. A missing or malformed `source` defaults to `{ family: 'unknown', clinic: '', issued: '', codePresent: false }`.
- The mock returns a fictional "printed 10 vs handwritten 15" knee extension (`reps: null`, `unclear: ['reps']`, `conflicts: { reps: [10, 15] }`) and a fictional hep2go `source`.
- Not yet verified against the live API: the new schema keywords (nullable array, `minItems`/`maxItems`/`maximum`, the `source` object). Remember the earlier `notes.enum: ['']` 400 — run one real fictional extraction before relying on it. Box accuracy and family detection are unmeasured.

## Verify locally

Conflict follow-up: the prompt-only rule failed two live DPT runs (printed 10 versus handwritten 15 still returned 15 without uncertainty). The model now returns internal per-field `doseCandidates` arrays; code marks multiple distinct values or unsupported selected values null/unclear and removes evidence from the public result. Coordinator verified the DPT sheet twice: repetitions stayed null/unclear both times; one run also left more fields unresolved. MedBridge (five exercises, 3×10) and HEP2go A-p1 controls passed. The coordinator redeployed the approved iPhone preview with this 35-test build, then confirmed preview cloud inference in 4.7 seconds. This is evidence for those cases, not proof that the model detects every candidate or conflict.

Dose conflicts: option B still reads dose evidence inside printed instruction prose as well as handwritten boxes; it omits the prose from output. If those sources disagree, the prompt requires null plus `unclear`, never a preference based on handwriting, prominence or assumed recency. Normalization clears any number marked unclear and enforces candidate disagreement as described above. Read-back grammar uses singular units for one.

Morning hardening: malformed JSON, empty extraction or invalid exercise fields from a completed local read get at most one cloud-only reread, only while consent and connectivity remain available. Every retry repeats App Check token retrieval. Cloud failures never loop and failed rereads return no exercise payload. Spoken read-back uses validated essentials only, with no instruction prose. These paths pass injected-response tests; real model fidelity remains unverified. Firebase's documented [hybrid modes](https://firebase.google.com/docs/ai-logic/hybrid/web/configuration-options) cover model availability; this additional retry handles unusable local output.

The verification command below passes **62/62 tests** (v0.5, 2026-11-29; was 53/53), with no Firebase project calls. Clarification speech uses familiar words (such as "how long to hold") while `unclear` retains machine-readable field names. An absent optional hold stays null without adding uncertainty; a model-flagged unclear hold remains unresolved. This behavior was verified by the coordinator on one fictional sheet. The mock still returns fixed fictional data for every input; it does not interpret speech or a photographed sheet. Frontend navigation must handle pause/next/repeat directly and must not treat the mock's fixed check-in as evidence of completion.

Live schema regression: Gemini rejected `notes.enum: ['']` with HTTP 400 INVALID_ARGUMENT; offline validation had not established API compatibility. The corrected model schema omits notes, and normalization supplies the empty public field. Request errors with HTTP 4xx/INVALID_ARGUMENT are now blocked instead of misclassified as offline; 429 remains quota. The corrected schema passed the four coordinator-run real calls; the approved preview was restaged and redeployed by the coordinator.

Developer failure diagnostics: optionally pass `onDiagnostic: detail => ...` to `configurePlanPocketAI`. The diagnostics page enables this and displays job, stage, route, public error code, SDK code, block reason and finish reason. It omits raw error messages, prompts, images, generated content, tokens and citation URLs; no logging/upload is built in. A throwing callback cannot alter the public result. Public contract fields are unchanged.

Real-sheet limitation: the coordinator reproduced a `RECITATION` refusal on Versus Arthritis knee page 2 (HTTP 200, zero candidate tokens, response-error, citation to republished wording). This was a model refusal, not dose validation or App Check rejection. The adapter preserves `blocked`, returns no exercises, does not retry the refusal, and now says "I couldn't copy the wording on this sheet. Please use your original sheet." No safety settings or transcription requirements were weakened. The coordinator verified this wording in the real app: the refused sheet reaches its unreadable screen without fictional replacement, while UHS page 1 still reaches real cloud read-back. Frontend checks: 59/59 (coordinator-reported); backend checks: 27/27. Coordinator restaged runtime files and redeployed the approved `iphone` preview. Summary-only mock fallback remains labelled Simulated; summary cloud consent is still a frontend open item.

```powershell
node --test build/ai/tests/client.test.js
python firebase/stage-backend.py
npx --yes firebase-tools@15.37.0 emulators:start --only hosting --project demo-planpocket
```

Open `http://127.0.0.1:5000/ai/diagnostics.html`. It is a developer harness, separate from product screens. The Hosting emulator does not emulate AI Logic or App Check. Tests use injected SDK responses, not real inference. Staging copies an explicit six-file allowlist; tests, notes and credentials stay out. The root staged app remains the existing old prototype; publishing it requires separate review/approval.

## Availability evidence — 2026-11-28

- Local secure-origin browser: Orca Electron 43.8.10 / Chromium 150.0.7871.250. `LanguageModel.availability` with matching English text and text+image options returned **downloadable** for both. No `create`, download or prompt was executed. This is evidence of a reported download option, not working local inference or a standalone Chrome test. The API was absent on the initial insecure about:blank origin, so only the secure-origin result is relevant.
- C: free bytes observed: 10,713,497,600 (about 10 GiB); RAM about 32 GiB. Chrome's published fresh-model requirement is at least 22 GB free on the profile volume. This differs from Orca's downloadable result; do not infer either a guaranteed download failure or success. No disk cleanup, browser flags or profile move was performed.
- Standalone Chrome was not found at the three standard install locations or checked App Paths registry entries; no Chrome process was running. Other custom installation paths were not searched. Eliv's phone was not accessed. Firebase web on-device is documented for desktop Chrome 139+, so an iPhone web demo uses the cloud path. Native Apple/Android SDK support is a separate implementation.
- `npx --yes firebase-tools@15.37.0 login:list` returned **No authorized accounts**. No project, App Check attestation, quota or deployment was verified.
- Browser import smoke check loaded the pinned 13.4.0 SDK, mock and real module; mock simulation flag, local pause and missing-config rejection behaved as expected. The actual SDK exports `InferenceSource.ON_DEVICE = 'on_device'` and `IN_CLOUD = 'in_cloud'`; adapter route mapping uses these actual values. No inference was involved.
- Local Hosting returned HTTP 200 for the adapter. Configured custom security/cache headers were not present in the emulator response; hosted preview headers still need checking.

Official sources read:

- [Hybrid web setup and platform limits](https://firebase.google.com/docs/ai-logic/hybrid/web/get-started)
- [Modes and inference-source reporting](https://firebase.google.com/docs/ai-logic/hybrid/web/configuration-options)
- [Structured output for both routes](https://firebase.google.com/docs/ai-logic/hybrid/web/generate-structured-output)
- [Chrome Prompt API requirements](https://developer.chrome.com/docs/ai/prompt-api)
- [App Check enforcement and setup](https://firebase.google.com/docs/ai-logic/app-check)
- [Spark/no-billing requirement](https://firebase.google.com/docs/ai-logic/pricing)
- [Gemini 3.5 Flash-Lite pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite): text/image input and text output currently have a free tier; project-specific access/quota remain untested. Free-tier data can be used to improve Google's products: use fictional sheets/notes for the demo.

## Waiting on Eliv / next real proof

1. In an interactive terminal: `npx --yes firebase-tools@15.37.0 login`. Complete Google's sign-in yourself; never paste credentials or authorization codes into chat.
2. In the Firebase console select/create the intended PlanPocket project on **Spark**, with no Cloud Billing account and no optional Analytics. Run `npx --yes firebase-tools@15.37.0 projects:list` and retain the selected project ID; do not guess one.
3. Register a web app; select AI Logic → Gemini Developer API → Get started. Put only its public Firebase web config in `build/ai/config.js`. No Gemini secret key belongs in browser code.
4. Register App Check with a reCAPTCHA Enterprise web site key/domain and verify AI Logic enforcement. For localhost testing, set `self.FIREBASE_APPCHECK_DEBUG_TOKEN = true` in the developer console before initialization, reload, and register the generated token privately in App Check. Never check a debug token into a file, log it in shared notes or publish a build with debug mode enabled. Public previews require production attestation.
5. Run diagnostics with one fictional sheet after cloud consent. Retain the actual result, route, elapsed time and any error; first successful cloud fallback is still pending. Then separately test ONLY_ON_DEVICE on a model-ready supported browser, offline after warm-up. Never present local-rule commands as on-device AI.
6. With approval to deploy and the intended public content reviewed: stage via the script, then `npx --yes firebase-tools@15.37.0 hosting:channel:deploy backend-review --project SELECTED_PROJECT_ID`. This command has **not** run. Overnight rules prohibit deploying/creating projects. Preview attestation domains and headers must be verified before recording a public demo.
