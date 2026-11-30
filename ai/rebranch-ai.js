import { firebaseConfig, appCheckSiteKey, cloudModel } from './config.js';
import { createClient } from './client.js';

// Pinned browser ESM imports; no bundler or secret Gemini key required.
const SDK = 'https://www.gstatic.com/firebasejs/13.4.0';
let settings = { firebaseConfig, appCheckSiteKey, cloudModel, allowCloud: false };
let runtimePromise;

// Call before using the contract functions. Cloud consent is session-only.
export function configurePlanPocketAI(options = {}) {
  if (runtimePromise && ['firebaseConfig', 'appCheckSiteKey', 'cloudModel'].some(k => Object.hasOwn(options, k))) {
    throw new Error('Reload before changing Firebase initialization settings.');
  }
  settings = { ...settings, ...options, allowCloud: options.allowCloud ?? settings.allowCloud };
}

async function loadRuntime() {
  const config = settings.firebaseConfig;
  if (!config?.apiKey || !config?.projectId || !config?.appId || !settings.appCheckSiteKey) {
    throw Object.assign(new Error('Firebase setup missing'), { publicCode: 'blocked' });
  }
  if (!runtimePromise) runtimePromise = (async () => {
    const [appSDK, checkSDK, aiSDK] = await Promise.all([
      import(`${SDK}/firebase-app.js`), import(`${SDK}/firebase-app-check.js`), import(`${SDK}/firebase-ai.js`)
    ]);
    const app = appSDK.initializeApp(config, 'planpocket-backend');
    // Debug provider, when needed, must be set by the developer on localhost before this module runs.
    // Never enable debug tokens here or disable App Check for a failed request.
    const appCheck = checkSDK.initializeAppCheck(app, {
      provider: new checkSDK.ReCaptchaEnterpriseProvider(settings.appCheckSiteKey), isTokenAutoRefreshEnabled: true
    });
    const ai = aiSDK.getAI(app, { backend: new aiSDK.GoogleAIBackend() });
    return {
      async ensureCloudToken() {
        const result = await checkSDK.getToken(appCheck);
        if (!result.token) throw Object.assign(new Error('App Check required'), { publicCode: 'blocked' });
      },
      model(mode, schema, job) {
        return aiSDK.getGenerativeModel(ai, {
          mode: aiSDK.InferenceMode[mode],
          inCloudParams: { model: settings.cloudModel, generationConfig: { responseMimeType: 'application/json', responseSchema: schema, temperature: 0, maxOutputTokens: 4096 } },
          onDeviceParams: {
            createOptions: { expectedInputs: [{ type: 'text', languages: ['en'] }, ...(job === 'extractPlan' ? [{ type: 'image' }] : [])], expectedOutputs: [{ type: 'text', languages: ['en'] }] },
            promptOptions: { responseConstraint: schema }
          }
        });
      }
    };
  })().catch(error => { runtimePromise = undefined; throw error; });
  return runtimePromise;
}

const client = createClient({ loadRuntime, allowCloud: () => settings.allowCloud === true,
  onDiagnostic: detail => { if (typeof settings.onDiagnostic === 'function') settings.onDiagnostic(detail); } });
export const extractPlan = input => client.extractPlan(input);
export const parseCheckIn = input => client.parseCheckIn(input);
export const visitSummary = input => client.visitSummary(input);
export const voiceTurn = input => client.voiceTurn(input);
