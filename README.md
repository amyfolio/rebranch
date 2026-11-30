# Rebranch — guided home rehab

Rebranch helps people over 50 keep doing the home exercises their physiotherapist gave them. It reads the paper or PDF exercise sheet they already have (HEP2go, PhysiApp, MedBridge or a clinic printout), reads it back aloud, counts each rep by voice, and keeps a log the person can show their therapist. Voice first, buttons as a fallback, nothing to type.

**Value:** the plan stays with the patient, not inside one clinic's app. Doses are never guessed. A field the sheet doesn't state clearly stays empty, and the patient confirms it against a crop of their own sheet. An imported sheet is never treated as current until the patient confirms it is still their plan.

Live demo: https://buildhybridai-7c036.web.app (Google Chrome desktop for on-device AI).

## How Firebase AI Logic is used (hybrid on-device + cloud)

```mermaid
flowchart LR
  A["Sheet photo"] -->|online + consent| B["Cloud Gemini<br/>PREFER_IN_CLOUD"]
  A -->|offline| C["Gemini Nano<br/>ONLY_ON_DEVICE"]
  D["Spoken check-in"] --> C
  E["Voice command"] -->|PREFER_ON_DEVICE| C
  B --> F["Validated JSON plan"]
  C --> F
  F --> G["Patient confirms"]
```

The runtime is in [`build/ai/planpocket-ai.js`](build/ai/planpocket-ai.js). It imports the Firebase JS SDK (`firebase-app`, `firebase-app-check`, `firebase-ai`), calls `getAI(app, { backend: new GoogleAIBackend() })` and `getGenerativeModel(ai, { mode: InferenceMode[...], inCloudParams, onDeviceParams })` with a JSON response schema for both routes. App Check (reCAPTCHA Enterprise) protects cloud calls. Routing per job is in [`build/ai/client.js`](build/ai/client.js):

| Job | Mode | Why |
|---|---|---|
| `extractPlan`: read the exercise sheet | `PREFER_IN_CLOUD` when online and consented, else `ONLY_ON_DEVICE` (side dropped to "check side") | Handwriting and mixed print need the cloud model; offline still works |
| `parseCheckIn`: "I stopped at five, it was hard" | `ONLY_ON_DEVICE` | Short, private, must work offline mid-session |
| `voiceTurn`: free voice commands | `PREFER_ON_DEVICE`, `ONLY_ON_DEVICE` offline | Low latency, words stay local when possible |
| `visitSummary`: note for the therapist | `ONLY_IN_CLOUD` | Longer patient-owned summary, no clinical advice |

All model output is validated against schemas in [`build/ai/schemas.js`](build/ai/schemas.js); counts are kept only when the person actually said them.

## Run it

```bash
# from the repository root
python -m http.server 8765 --bind 127.0.0.1
# open http://127.0.0.1:8765/prototype/app-v1/?ai=real   (real Firebase AI Logic)
#      http://127.0.0.1:8765/prototype/app-v1/?ai=mock   (no network, mocked AI)
```

On-device inference needs Google Chrome desktop 139+ with Gemini Nano available. Fictional test sheets are in `prototype/app-v1/test-sheets/`.

Tests:

```bash
cd build/ai && node --test tests/*.test.js          # AI client: routing, validation, safety
python prototype/app-v1/checks.py                   # end-to-end UI checks (Playwright, needs the server above)
```

Deploy (Firebase Hosting): `python prototype/app-v1/stage-preview.py` then `firebase deploy --only hosting --config firebase.preview.json`.

## Layout

- `prototype/app-v1/`: the production Rebranch app served at the live URL (`index.html`), offline service worker (`sw.js`), voice membrane (`voice-orb.js`, procedural WebGL, no video or extra AI calls), UI checks. The folder name is historical; deploy and cache paths depend on it.
- `prototype/voice-orb/`: design playground for the voice membrane states
- `build/ai/`: Firebase AI Logic runtime, routing client, schemas, mock, tests
- `brand/`: Rebranch logo files

Rebranch is not a medical device. It does not diagnose, prescribe or change a plan; it follows the plan the patient's therapist gave them.

## License

[MIT](LICENSE)
