import test from 'node:test';
import assert from 'node:assert/strict';
import { createClient } from '../client.js';
import * as mock from '../planpocket-ai.mock.js';
import * as live from '../planpocket-ai.js';
import { firebaseConfig, appCheckSiteKey, cloudModel } from '../config.js';

const photo = () => new Blob(['fictional test bytes'], { type: 'image/png' });
const exercise = () => ({ name: 'Example exercise', sets: 1, reps: 5, holdSeconds: null, side: null, notes: '', unclear: ['holdSeconds', 'side'], page: 1 });
const extracted = () => {
  const { notes, ...essentials } = exercise();
  return { exercises: [{ ...essentials, doseCandidates: { sets: [1], reps: [5], holdSeconds: [], side: [] } }], readBack: 'Example read-back', needsCloud: false };
};
function fixture(responses = [{ source: 'on_device', value: extracted() }], options = {}) {
  const calls = []; let tokens = 0;
  const client = createClient({
    allowCloud: () => options.cloud ?? false, online: () => options.online ?? true,
    onDiagnostic: options.onDiagnostic,
    loadRuntime: async () => ({
      ensureCloudToken: async () => { tokens++; if (options.tokenError) throw Object.assign(new Error('App Check rejected'), { code: 'appCheck/fetch-status-error' }); },
      model(mode, schema, job) {
        return { async generateContent(parts) {
          calls.push({ mode, schema, job, parts });
          const response = responses.shift();
          if (response?.error) throw response.error;
          if (!response) throw new Error('Unexpected test call');
          return { response: { inferenceSource: response.source, ...response.metadata, text: () => response.raw ?? JSON.stringify(response.value) } };
        } };
      }
    })
  });
  return { client, calls, tokens: () => tokens };
}

test('mock fixtures always identify simulation and are independent copies', async () => {
  for (const name of ['extractPlan', 'parseCheckIn', 'visitSummary', 'voiceTurn']) {
    const result = await mock[name]({});
    assert.equal(result.simulated, true); assert.equal(result.route, 'local-rule');
  }
  const a = await mock.extractPlan({}); a.exercises[0].reps = 999;
  assert.equal((await mock.extractPlan({})).exercises[0].reps, 5);
});
test('local extraction sends inline image bytes and reports actual SDK source', async () => {
  const f = fixture(); const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.route, 'on-device'); assert.equal(f.tokens(), 0);
  assert.equal(f.calls[0].mode, 'ONLY_ON_DEVICE');
  assert.equal(f.calls[0].parts[2].inlineData.data, btoa('fictional test bytes'));
});
test('hybrid fallback is protected by App Check and reports cloud', async () => {
  const f = fixture([{ source: 'in_cloud', value: extracted() }], { cloud: true });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.route, 'cloud'); assert.equal(result.ok, true);
  assert.equal(f.tokens(), 1); assert.equal(f.calls[0].mode, 'PREFER_IN_CLOUD');
});
test('uncertain local extraction escalates once with a second token preflight', async () => {
  const f = fixture([{ source: 'on_device', value: { ...extracted(), needsCloud: true } }, { source: 'in_cloud', value: extracted() }], { cloud: true });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.route, 'cloud'); assert.equal(f.tokens(), 2);
  assert.deepEqual(f.calls.map(c => c.mode), ['PREFER_IN_CLOUD', 'ONLY_IN_CLOUD']);
});
test('App Check failure sends no user input to a model', async () => {
  const f = fixture([], { cloud: true, tokenError: true });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.error.code, 'blocked'); assert.equal(f.calls.length, 0);
});
test('offline extraction never selects a cloud-capable mode', async () => {
  const f = fixture(undefined, { cloud: true, online: false });
  assert.equal((await f.client.extractPlan({ images: [photo()] })).ok, true);
  assert.equal(f.calls[0].mode, 'ONLY_ON_DEVICE'); assert.equal(f.tokens(), 0);
});
test('ambiguous doses are nulled and read-back cannot speak a conflicting dose', async () => {
  const value = extracted(); value.exercises[0].unclear.push('reps'); value.readBack = 'Do 999 repetitions';
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.exercises[0].reps, null); assert.doesNotMatch(result.readBack, /999|5 repetitions/);
});
test('missing-dose uncertainty is repaired rather than inferred', async () => {
  const value = extracted(); value.exercises[0].sets = null;
  const f = fixture([{ source: 'on_device', value }]);
  assert.ok((await f.client.extractPlan({ images: [photo()] })).exercises[0].unclear.includes('sets'));
});
test('invalid photos reject before SDK initialization', async () => {
  for (const images of [[], [new Blob(['PDF'], { type: 'application/pdf' })], Array(5).fill(photo()), [new Blob([], { type: 'image/png' })]]) {
    const f = fixture(); assert.equal((await f.client.extractPlan({ images })).error.code, 'unreadable'); assert.equal(f.calls.length, 0);
  }
});
test('bad JSON, extra fields, invalid enums and impossible pages are rejected', async () => {
  const badEnum = extracted(); badEnum.exercises[0].side = 'unknown';
  const badPage = extracted(); badPage.exercises[0].page = 2;
  for (const response of [{ raw: 'not JSON' }, { value: { ...extracted(), advice: 'invented' } }, { value: badEnum }, { value: badPage }, { value: { ...extracted(), exercises: [] } }]) {
    const f = fixture([{ source: 'on_device', ...response }]);
    assert.equal((await f.client.extractPlan({ images: [photo()] })).ok, false);
  }
});
test('unknown route metadata is never represented as successful inference', async () => {
  const f = fixture([{ source: undefined, value: extracted() }]);
  assert.equal((await f.client.extractPlan({ images: [photo()] })).error.code, 'blocked');
});
test('fixed commands work offline without Firebase and never infer completion', async () => {
  for (const said of ['next', 'repeat', 'Pause!']) {
    const f = fixture([], { online: false }); const result = await f.client.parseCheckIn({ said });
    assert.equal(result.route, 'local-rule'); assert.equal(result.done, null); assert.equal(f.calls.length, 0);
  }
});
test('natural check-in is local only, including with cloud consent', async () => {
  const value = { done: 4, effort: 'hard', pain: 'some', reply: 'I heard four repetitions.' };
  const f = fixture([{ source: 'on_device', value }], { cloud: true });
  const result = await f.client.parseCheckIn({ said: 'Four was hard', context: exercise() });
  assert.equal(result.done, 4); assert.equal(f.tokens(), 0); assert.equal(f.calls[0].mode, 'ONLY_ON_DEVICE');
});
test('spoken numeric correction is normalized and invalid correction rejected', async () => {
  for (const [value, ok] of [['8', true], ['take more', false]]) {
    const f = fixture([{ source: 'on_device', value: { done: null, effort: null, pain: null, reply: 'Confirm this correction.', fieldFix: { field: 'reps', value } } }]);
    const result = await f.client.parseCheckIn({ said: 'Actually eight repetitions' });
    assert.equal(result.ok, ok); if (ok) assert.equal(result.fieldFix.value, 8);
  }
});
test('summary requires cloud consent and online connectivity', async () => {
  for (const [options, code] of [[{}, 'blocked'], [{ cloud: true, online: false }, 'offline']]) {
    const f = fixture([], options); const result = await f.client.visitSummary({ sessions: [], plan: [] });
    assert.equal(result.error.code, code); assert.equal(f.calls.length, 0);
  }
});
test('summary is cloud only and protected by App Check', async () => {
  const f = fixture([{ source: 'in_cloud', value: { summary: 'My fictional note.', flags: [] } }], { cloud: true });
  const result = await f.client.visitSummary({ sessions: [], plan: [] });
  assert.equal(result.ok, true); assert.equal(result.route, 'cloud'); assert.equal(f.tokens(), 1); assert.equal(f.calls[0].mode, 'ONLY_IN_CLOUD');
});
test('quota and missing model errors return speakable failures without invented data', async () => {
  for (const [code, expected] of [['ai/unsupported', 'no-model'], ['ai/resource-exhausted', 'quota']]) {
    const f = fixture([{ error: Object.assign(new Error('failure'), { code }) }]);
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.error.code, expected); assert.equal(result.exercises, undefined); assert.ok(result.error.say);
  }
});
test('unconfigured production module fails closed; fixed commands still work', async () => {
  live.configurePlanPocketAI({ firebaseConfig: null, appCheckSiteKey: '', allowCloud: false });
  try {
    assert.equal((await live.extractPlan({ images: [photo()] })).error.code, 'blocked');
    assert.equal((await live.parseCheckIn({ said: 'pause' })).ok, true);
  } finally {
    live.configurePlanPocketAI({ firebaseConfig, appCheckSiteKey, cloudModel, allowCloud: false });
  }
});

test('unusable local extraction gets one protected cloud reread', async () => {
  const badPage = extracted(); badPage.exercises[0].page = 2;
  for (const local of [{ raw: 'broken JSON' }, { value: { ...extracted(), exercises: [] } }, { value: badPage }]) {
    const f = fixture([{ source: 'on_device', ...local }, { source: 'in_cloud', value: extracted() }], { cloud: true });
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true); assert.equal(result.route, 'cloud');
    assert.deepEqual(f.calls.map(c => c.mode), ['PREFER_IN_CLOUD', 'ONLY_IN_CLOUD']);
    assert.equal(f.tokens(), 2);
  }
});

test('unusable local output stays local without consent or connectivity', async () => {
  for (const options of [{ cloud: false }, { cloud: true, online: false }]) {
    const f = fixture([{ source: 'on_device', raw: 'broken JSON' }], options);
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, false); assert.equal(f.calls.length, 1); assert.equal(f.tokens(), 0);
  }
});

test('cloud failures never loop or invent a successful local result', async () => {
  for (const responses of [
    [{ source: 'in_cloud', raw: 'broken JSON' }],
    [{ source: 'on_device', raw: 'broken JSON' }, { source: 'in_cloud', raw: 'broken JSON' }],
    [{ source: 'on_device', value: { ...extracted(), needsCloud: true } }, { error: Object.assign(new Error('quota'), { code: '429' }) }]
  ]) {
    const expectedCalls = responses.length;
    const f = fixture(responses, { cloud: true });
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, false); assert.equal(result.exercises, undefined);
    assert.equal(f.calls.length, expectedCalls);
  }
});

test('essentials-only read-back never uses model instruction prose', async () => {
  const value = extracted(); value.readBack = 'Copied instruction prose that must not be spoken.';
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.exercises[0].notes, '');
  assert.doesNotMatch(result.readBack, /Copied instruction prose/);
  assert.match(result.readBack, /5 repetitions/);
});

test('instruction prose in notes is rejected rather than copied into the essentials', async () => {
  const value = extracted(); value.exercises[0].notes = 'Full sheet wording.';
  const f = fixture([{ source: 'in_cloud', value }], { cloud: true });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, false); assert.equal(result.error.code, 'unreadable');
  assert.equal(result.exercises, undefined);
});

test('catalogue headings are removed without removing exercise variation or position', async () => {
  for (const [name, expected] of [
    ['HIP / KNEE - 49 Quad Set: Slight Flexion', 'Quad Set: Slight Flexion'],
    ['AROM - 90 KNEE: Extension, Short Arc Quads Supine', 'Extension, Short Arc Quads Supine'],
    ['Exercise 1', 'Exercise 1'],
    ['90/90 hip stretch', '90/90 hip stretch']
  ]) {
    const value = extracted(); value.exercises[0].name = name;
    const f = fixture([{ source: 'on_device', value }]);
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true); assert.equal(result.exercises[0].name, expected);
    assert.equal(result.exercises[0].reps, 5);
  }
});

test('spoken clarification uses familiar words while machine fields remain unchanged', async () => {
  const value = extracted();
  value.exercises[0].unclear = ['sets', 'reps', 'side', 'holdSeconds'];
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true);
  assert.match(result.readBack, /how many sets, how many times, which side, how long to hold/);
  assert.doesNotMatch(result.readBack, /holdSeconds|\breps\b/);
  assert.deepEqual(result.exercises[0].unclear, ['sets', 'reps', 'side', 'holdSeconds']);
});

test('absent optional hold does not create uncertainty; indicated unclear hold stays unresolved', async () => {
  for (const indicated of [false, true]) {
    const value = extracted();
    value.exercises[0].unclear = indicated ? ['holdSeconds', 'side'] : ['side'];
    const f = fixture([{ source: 'on_device', value }]);
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true); assert.equal(result.exercises[0].holdSeconds, null);
    assert.equal(result.exercises[0].unclear.includes('holdSeconds'), indicated);
    assert.equal(result.readBack.includes('how long to hold'), indicated);
    assert.match(f.calls[0].parts[0], /optional hold that the sheet does not mention/);
  }
});

test('developer diagnostics separate attestation, response refusal and validation without leaking contents', async () => {
  const cases = [
    { responses: [], tokenError: true, stage: 'app-check', code: 'blocked' },
    { responses: [{ error: Object.assign(new Error('PRIVATE CONTENT AND TOKEN'), { code: 'ai/response-error', customErrorData: { response: { promptFeedback: { blockReason: 'SAFETY', blockReasonMessage: 'PRIVATE CONTENT' } } } }) }], stage: 'generation', code: 'blocked', blockReason: 'SAFETY' },
    { responses: [{ source: 'in_cloud', raw: 'PRIVATE INVALID JSON', metadata: { candidates: [{ finishReason: 'MAX_TOKENS' }] } }], stage: 'validation', code: 'unreadable', finishReason: 'MAX_TOKENS' }
  ];
  for (const example of cases) {
    const events = [];
    const f = fixture(example.responses, { cloud: true, tokenError: example.tokenError, onDiagnostic: e => events.push(e) });
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, false); assert.equal(events.length, 1);
    assert.equal(events[0].stage, example.stage); assert.equal(events[0].code, example.code);
    if (example.blockReason) assert.equal(events[0].blockReason, example.blockReason);
    if (example.finishReason) assert.equal(events[0].finishReason, example.finishReason);
    assert.doesNotMatch(JSON.stringify(events), /PRIVATE CONTENT|AND TOKEN|INVALID JSON/);
    assert.equal(result.diagnostic, undefined);
  }
});

test('broken diagnostics callbacks cannot replace an ordinary failure result', async () => {
  const f = fixture([], { cloud: true, tokenError: true, onDiagnostic: () => { throw new Error('developer callback'); } });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.error.code, 'blocked'); assert.equal(f.calls.length, 0);
});

test('recitation refusal gives an honest spoken explanation, with no invented exercises or retry', async () => {
  const events = [];
  const error = Object.assign(new Error('Candidate was blocked due to RECITATION'), {
    code: 'ai/response-error', customErrorData: { response: { candidates: [{ finishReason: 'RECITATION' }] } }
  });
  const f = fixture([{ error }], { cloud: true, onDiagnostic: e => events.push(e) });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, false); assert.equal(result.error.code, 'blocked');
  assert.match(result.error.say, /couldn't copy the wording/); assert.doesNotMatch(result.error.say, /setup/);
  assert.equal(result.exercises, undefined); assert.equal(f.calls.length, 1);
  assert.equal(events[0].finishReason, 'RECITATION');
});

test('HTTP request rejection is not reported as an offline connection', async () => {
  for (const message of [
    'Error fetching from endpoint: [400 Bad Request] INVALID_ARGUMENT response schema',
    'INVALID_ARGUMENT response_schema cannot be empty'
  ]) {
    const error = Object.assign(new Error(message), { code: 'ai/fetch-error' });
    const f = fixture([{ error }], { cloud: true });
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.error.code, 'blocked'); assert.doesNotMatch(result.error.say, /connection/);
    assert.equal(f.calls.length, 1);
  }
});

test('model schema omits notes and empty enums; adapter restores an empty public notes field', async () => {
  const f = fixture();
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.exercises[0].notes, '');
  const schema = f.calls[0].schema;
  assert.equal(Object.hasOwn(schema.properties.exercises.items.properties, 'notes'), false);
  const inspect = value => {
    if (!value || typeof value !== 'object') return;
    if (Array.isArray(value.enum)) assert.ok(value.enum.every(item => item !== ''));
    for (const child of Object.values(value)) inspect(child);
  };
  inspect(schema);
});

test('conflicting dose stays unresolved rather than speaking either printed or handwritten value', async () => {
  const value = extracted();
  value.exercises[0].reps = 10;
  value.exercises[0].unclear = ['reps', 'holdSeconds', 'side'];
  value.readBack = 'Printed 10 repetitions, handwritten 15 repetitions.';
  const f = fixture([{ source: 'in_cloud', value }], { cloud: true });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.exercises[0].reps, null);
  assert.match(result.readBack, /how many times/); assert.doesNotMatch(result.readBack, /10 repetitions|15 repetitions/);
  assert.match(f.calls[0].parts[0], /If printed, handwritten or other dose sources conflict/);
});

test('spoken dose uses singular units for one', async () => {
  const value = extracted();
  Object.assign(value.exercises[0], { sets: 1, reps: 1, holdSeconds: 1, unclear: ['side'] });
  value.exercises[0].doseCandidates = { sets: [1], reps: [1], holdSeconds: [1], side: [] };
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.match(result.readBack, /1 set, 1 repetition, 1 second hold/);
  assert.doesNotMatch(result.readBack, /1 sets|1 repetitions|1 seconds/);
});

test('conflicting candidates override a model-selected number even when model reports no uncertainty', async () => {
  const value = extracted();
  Object.assign(value.exercises[0], { sets: 1, reps: 15, holdSeconds: 5, side: 'left', unclear: [],
    doseCandidates: { sets: [1], reps: [10, 15], holdSeconds: [5], side: ['left'] } });
  const f = fixture([{ source: 'in_cloud', value }], { cloud: true });
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.exercises[0].reps, null);
  assert.deepEqual(result.exercises[0].unclear, ['reps']);
  assert.equal(result.exercises[0].holdSeconds, 5); assert.equal(result.exercises[0].side, 'left');
  assert.equal(result.exercises[0].doseCandidates, undefined);
  assert.doesNotMatch(result.readBack, /10 repetitions|15 repetitions/);
});

test('repeated identical evidence is accepted, but unsupported selected doses are not', async () => {
  for (const [candidates, expected] of [[[5, 5], 5], [[10], null], [[], null]]) {
    const value = extracted(); value.exercises[0].doseCandidates.reps = candidates;
    const f = fixture([{ source: 'on_device', value }]);
    const result = await f.client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true); assert.equal(result.exercises[0].reps, expected);
    if (expected === null) assert.ok(result.exercises[0].unclear.includes('reps'));
  }
});

// Contract v0.5: conflicts, box and source provenance on extractPlan.
const withSource = (source, value = extracted()) => Object.assign(value, { source });
const goodSource = () => ({ family: 'physitrack', clinic: 'Example Clinic (fictional)', issued: '3 Oct 2026', codePresent: false });
test('v0.5 conflicts are built in code from distinct candidates in sheet order; field stays null and unclear', async () => {
  const value = extracted();
  Object.assign(value.exercises[0], { sets: 1, reps: 15, unclear: [],
    doseCandidates: { sets: [1, 1], reps: [10, 15, 10], holdSeconds: [], side: ['left', 'right'] } });
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true);
  const e = result.exercises[0];
  assert.deepEqual(e.conflicts, { reps: [10, 15], side: ['left', 'right'] });
  assert.equal(e.reps, null); assert.equal(e.side, null); assert.equal(e.sets, 1);
  assert.ok(e.unclear.includes('reps') && e.unclear.includes('side'));
  assert.equal(e.doseCandidates, undefined);
  assert.doesNotMatch(result.readBack, /10 repetitions|15 repetitions/);
});
test('v0.5 conflicts is always present and empty when candidates agree', async () => {
  const result = await fixture().client.extractPlan({ images: [photo()] });
  assert.deepEqual(result.exercises[0].conflicts, {});
});
test('v0.5 box: valid kept; inverted, out-of-range, wrong length or non-integer become null without failing the read', async () => {
  const cases = [
    [[120, 60, 300, 940], [120, 60, 300, 940]], [[0, 0, 1000, 1000], [0, 0, 1000, 1000]],
    [[300, 60, 120, 940], null], [[120, 940, 300, 60], null], [[120, 60, 120, 940], null],
    [[120, 60, 300, 1001], null], [[-1, 60, 300, 940], null], [[120, 60, 300], null],
    [[120, 60, 300, 940, 5], null], [[120.5, 60, 300, 940], null], [['120', 60, 300, 940], null], ['box', null], [null, null]
  ];
  for (const [box, expected] of cases) {
    const value = extracted(); value.exercises[0].box = box;
    const result = await fixture([{ source: 'on_device', value }]).client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true, JSON.stringify(box)); assert.deepEqual(result.exercises[0].box, expected);
  }
});
test('v0.5 missing optional box becomes null', async () => {
  const value = extracted(); delete value.exercises[0].box;
  const result = await fixture([{ source: 'on_device', value }]).client.extractPlan({ images: [photo()] });
  assert.equal(result.ok, true); assert.equal(result.exercises[0].box, null);
});
test('v0.5 model schema asks for nullable 4-integer box and source family enum', async () => {
  const f = fixture(); await f.client.extractPlan({ images: [photo()] });
  const { schema } = f.calls[0];
  const box = schema.properties.exercises.items.properties.box;
  assert.equal(box.type, 'array'); assert.equal(box.nullable, true); assert.equal(box.items.type, 'integer');
  assert.deepEqual(schema.properties.source.properties.family.enum, ['hep2go', 'physitrack', 'medbridge', 'clinic-leaflet', 'handwritten', 'unknown']);
  assert.match(f.calls[0].parts[0], /Never return that code itself/); assert.match(f.calls[0].parts[0], /unknown is a fine answer/);
});
test('v0.5 source passes clean header values and codePresent through', async () => {
  for (const codePresent of [true, false]) {
    const value = withSource({ ...goodSource(), codePresent });
    const result = await fixture([{ source: 'on_device', value }]).client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true);
    assert.deepEqual(result.source, { family: 'physitrack', clinic: 'Example Clinic (fictional)', issued: '3 Oct 2026', codePresent });
  }
});
test('v0.5 source sanitization drops phone-like digits, emails and URLs, keeps dates, trims lengths', async () => {
  const cases = [
    [{ clinic: 'Example Physio 0412 345 678' }, 'clinic', ''],
    [{ clinic: 'Example Physio (02) 9876-5432' }, 'clinic', ''],
    [{ clinic: 'Code 4829163' }, 'clinic', ''],
    [{ clinic: 'Example Physio info@example.test' }, 'clinic', ''],
    [{ clinic: 'Example Physio www.example.test' }, 'clinic', ''],
    [{ clinic: 'https://example.test/physio' }, 'clinic', ''],
    [{ clinic: 'examplephysio.com' }, 'clinic', ''],
    [{ issued: '20261112' }, 'issued', ''],
    [{ issued: '2026-11-12' }, 'issued', '2026-11-12'],
    [{ issued: '12/11/2026' }, 'issued', '12/11/2026'],
    [{ issued: '  12   Nov 2026 ' }, 'issued', '12 Nov 2026'],
    [{ clinic: 'A'.repeat(300) }, 'clinic', 'A'.repeat(120)],
    [{ issued: 'Issued on the twelfth of November in the year two thousand' }, 'issued', 'Issued on the twelfth of November in the']
  ];
  for (const [patch, field, expected] of cases) {
    const value = withSource({ ...goodSource(), ...patch });
    const result = await fixture([{ source: 'on_device', value }]).client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true, JSON.stringify(patch)); assert.equal(result.source[field], expected, JSON.stringify(patch));
    assert.ok(result.source.issued.length <= 40 && result.source.clinic.length <= 120);
  }
});
test('v0.5 missing or malformed source never fails the read and defaults to unknown', async () => {
  for (const source of [undefined, null, 'hep2go', { family: 'not-a-family', clinic: 7, issued: null, codePresent: 'yes' }]) {
    const value = extracted(); if (source !== undefined) value.source = source;
    const result = await fixture([{ source: 'on_device', value }]).client.extractPlan({ images: [photo()] });
    assert.equal(result.ok, true);
    assert.deepEqual(result.source, { family: 'unknown', clinic: '', issued: '', codePresent: false });
  }
});
test('v0.5 mock shows the fictional printed-versus-handwritten conflict without choosing', async () => {
  const result = await mock.extractPlan({});
  assert.equal(result.simulated, true);
  assert.deepEqual(result.source, { family: 'hep2go', clinic: 'Riverside Physio (fictional)', issued: '12 Nov 2026', codePresent: false });
  const [heel, knee] = result.exercises;
  assert.deepEqual(heel.conflicts, {}); assert.deepEqual(heel.box, [120, 60, 300, 940]);
  assert.equal(knee.reps, null); assert.deepEqual(knee.unclear, ['reps']); assert.deepEqual(knee.conflicts, { reps: [10, 15] });
  assert.deepEqual(knee.box, [340, 60, 520, 940]); assert.match(result.readBack, /10 printed and 15 handwritten/);
});

const voiceResult = (overrides = {}) => ({ action: 'none', exercise: null, done: null, effort: null, pain: null,
  note: '', query: '', reply: 'What would you like to do?', ...overrides,
  evidence: { done: '', reps: '', sets: '', holdSeconds: '', side: '', pain: '', ...overrides.evidence } });
const voiceContext = () => ({ screen: 'today', plan: [{ name: 'Heel slide', reps: 10, sets: 2, holdSeconds: null, side: 'left', notes: 'DO NOT SEND THIS SHEET TEXT' }], doneToday: [], lastAction: null });

test('voice mock takes no action and cannot invent completion', async () => {
  const result = await mock.voiceTurn({ said: 'I did ten heel slides', context: voiceContext() });
  assert.equal(result.simulated, true); assert.equal(result.action, 'none'); assert.equal(result.done, null);
});

test('voice uses protected hybrid with consent and sends only bounded text context', async () => {
  const value = voiceResult({ action: 'log', exercise: 'heel slide', done: 5, reply: 'I heard five heel slides.', evidence: { done: 'five', reps: '', sets: '', holdSeconds: '', side: '' } });
  const f = fixture([{ source: 'in_cloud', value }], { cloud: true });
  const result = await f.client.voiceTurn({ said: 'I did five heel slides', context: voiceContext() });
  assert.equal(result.ok, true); assert.equal(result.route, 'cloud'); assert.equal(result.done, 5);
  assert.equal(result.exercise, 'Heel slide'); assert.equal(result.evidence, undefined);
  assert.equal(f.calls[0].mode, 'PREFER_ON_DEVICE'); assert.equal(f.tokens(), 1);
  const sent = JSON.parse(f.calls[0].parts[1]);
  assert.equal(sent.context.plan[0].notes, undefined); assert.equal(typeof sent.said, 'string');
  assert.doesNotMatch(JSON.stringify(sent), /DO NOT SEND THIS SHEET TEXT/);
});

test('voice has no cloud path without consent or while offline', async () => {
  for (const options of [{ cloud: false }, { cloud: true, online: false }]) {
    const f = fixture([{ source: 'on_device', value: voiceResult({ action: 'list', reply: 'I will show your plan.' }) }], options);
    const result = await f.client.voiceTurn({ said: 'show my plan', context: voiceContext() });
    assert.equal(result.ok, true); assert.equal(f.calls[0].mode, 'ONLY_ON_DEVICE'); assert.equal(f.tokens(), 0);
  }
});

test('voice App Check failure sends no transcript to a model', async () => {
  const f = fixture([], { cloud: true, tokenError: true });
  const result = await f.client.voiceTurn({ said: 'I did five heel slides', context: voiceContext() });
  assert.equal(result.error.code, 'blocked'); assert.equal(f.calls.length, 0);
});

test('voice never supplies a completion count from the plan or unsupported evidence', async () => {
  for (const [said, evidence] of [['I finished heel slides', ''], ['I did five heel slides', 'ten'], ['I did one minute', 'one minute']]) {
    const value = voiceResult({ action: 'log', exercise: 'Heel slide', done: 10, reply: 'Ten recorded.', evidence: { done: evidence, sets: '', reps: '', holdSeconds: '', side: '' } });
    const f = fixture([{ source: 'on_device', value }]);
    const result = await f.client.voiceTurn({ said, context: voiceContext() });
    assert.equal(result.ok, true); assert.equal(result.done, null); assert.doesNotMatch(result.reply, /Ten recorded/);
  }
});

test('voice add accepts spoken dose evidence and clears unspoken defaults', async () => {
  const value = voiceResult({ action: 'add', exercise: 'Heel slide', reply: 'Please review this exercise.',
    add: { name: 'Heel slide', reps: 5, sets: 3, holdSeconds: 60, side: 'left' },
    evidence: { done: '', reps: 'five', sets: '', holdSeconds: 'one minute', side: '' } });
  const f = fixture([{ source: 'in_cloud', value }], { cloud: true });
  const result = await f.client.voiceTurn({ said: 'Add heel slide, five times and hold for one minute', context: voiceContext() });
  assert.equal(result.ok, true); assert.equal(result.add.reps, 5); assert.equal(result.add.holdSeconds, 60);
  assert.equal(result.add.sets, null); assert.equal(result.add.side, null); assert.equal(result.evidence, undefined);
});

test('voice stop pain overrides mutations and gives the required short reply', async () => {
  const value = voiceResult({ action: 'add', exercise: 'Heel slide', done: 5, pain: 'stop', reply: 'Keep going.',
    add: { name: 'Heel slide', reps: 5, sets: null, holdSeconds: null, side: null },
    evidence: { done: 'five', reps: 'five', sets: '', holdSeconds: '', side: '', pain: 'the pain means I need to stop' } });
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.voiceTurn({ said: 'Add heel slide five, but the pain means I need to stop', context: voiceContext() });
  assert.equal(result.ok, true); assert.equal(result.action, 'none'); assert.equal(result.done, null);
  assert.equal(result.add, undefined); assert.match(result.reply, /stop exercising and tell your therapist/);
});

test('voice notes preserve patient wording instead of model advice', async () => {
  const said = 'Make a note that my left knee felt stiff this morning';
  const f = fixture([{ source: 'on_device', value: voiceResult({ action: 'note', note: 'Patient should increase exercise.', reply: 'I heard your note.' }) }]);
  const result = await f.client.voiceTurn({ said, context: voiceContext() });
  assert.equal(result.note, said); assert.equal(result.add, undefined);
});

test('voice search returns only a spoken query, without invented grounding', async () => {
  for (const [query, expectedAction] of [['heel slides', 'find'], ['https://invented.example', 'none']]) {
    const f = fixture([{ source: 'on_device', value: voiceResult({ action: 'find', query, reply: 'I heard your search.' }) }]);
    const result = await f.client.voiceTurn({ said: 'Find heel slides', context: voiceContext() });
    assert.equal(result.ok, true); assert.equal(result.action, expectedAction);
    if (expectedAction === 'none') assert.equal(result.query, '');
  }
});

test('voice actions are proposals and missing undo/start state is handled', async () => {
  for (const [action, context] of [['undo', voiceContext()], ['start', { screen: 'today', plan: [], doneToday: [], lastAction: null }]]) {
    const f = fixture([{ source: 'on_device', value: voiceResult({ action, reply: 'Done.' }) }]);
    const result = await f.client.voiceTurn({ said: action, context });
    assert.equal(result.ok, true); assert.equal(result.action, 'none'); assert.doesNotMatch(result.reply, /^Done/);
  }
});

test('voice rejects malformed input and invented exercise names; replies are bounded', async () => {
  for (const input of [{ said: '' }, { said: 'x', context: null }, { said: 'x', context: { plan: [null] } }, { said: new Blob(['audio']) }]) {
    const f = fixture(); const result = await f.client.voiceTurn(input);
    assert.equal(result.error.code, 'unreadable'); assert.equal(f.calls.length, 0);
  }
  const bad = fixture([{ source: 'on_device', value: voiceResult({ action: 'start', exercise: 'Invented exercise' }) }]);
  assert.equal((await bad.client.voiceTurn({ said: 'start', context: voiceContext() })).ok, false);
  const long = fixture([{ source: 'on_device', value: voiceResult({ reply: Array(30).fill('word').join(' ') }) }]);
  assert.equal((await long.client.voiceTurn({ said: 'hello', context: voiceContext() })).reply.split(/\s+/).length, 20);
});

test('stop pain cannot be hidden by an invalid model exercise name', async () => {
  const f = fixture([{ source: 'on_device', value: voiceResult({ action: 'log', exercise: 'Invented name', pain: 'stop', evidence: { pain: 'pain' } }) }]);
  const result = await f.client.voiceTurn({ said: 'I need to stop because of pain', context: voiceContext() });
  assert.equal(result.ok, true); assert.equal(result.action, 'none'); assert.equal(result.exercise, null);
  assert.match(result.reply, /stop exercising and tell your therapist/);
});

test('cloud consent revoked during attestation prevents transmission', async () => {
  let consent = true, sent = false;
  const client = createClient({ allowCloud: () => consent, loadRuntime: async () => ({
    ensureCloudToken: async () => { consent = false; },
    model: () => ({ generateContent: async () => { sent = true; throw new Error('must not send'); } })
  }) });
  const result = await client.voiceTurn({ said: 'I did five heel slides', context: voiceContext() });
  assert.equal(result.error.code, 'blocked'); assert.equal(sent, false);
});

test('clinician-given exercise adds only the explicitly stated dose', async () => {
  const value = voiceResult({ action: 'add', exercise: 'bridges', done: 10, reply: 'I heard bridges for your plan.',
    add: { name: 'bridges', reps: 10, sets: 2, holdSeconds: null, side: null },
    evidence: { done: 'ten', reps: 'ten', sets: 'two', holdSeconds: '', side: '' } });
  const f = fixture([{ source: 'in_cloud', value }], { cloud: true });
  const result = await f.client.voiceTurn({ said: 'my physio gave me bridges, ten times, two sets', context: voiceContext() });
  assert.equal(result.ok, true); assert.equal(result.action, 'add'); assert.equal(result.done, null);
  assert.deepEqual(result.add, { name: 'bridges', reps: 10, sets: 2, holdSeconds: null, side: null });
  assert.match(f.calls[0].parts[0], /reporting a clinician-given or new exercise is ADD/);
});

test('a model-misclassified prescribed dose cannot become completed repetitions', async () => {
  for (const said of ['my physio gave me bridges, ten times, two sets', 'my therapist showed me bridges, ten times']) {
    const value = voiceResult({ action: 'log', exercise: 'bridges', done: 10, reply: 'Ten logged.', evidence: { done: 'ten', reps: '', sets: '', holdSeconds: '', side: '' } });
    const f = fixture([{ source: 'on_device', value }]);
    const result = await f.client.voiceTurn({ said, context: voiceContext() });
    assert.equal(result.action, 'none'); assert.equal(result.done, null); assert.match(result.reply, /add that exercise/);
  }
});

test('a completed clinician-given exercise remains loggable when completion is explicit', async () => {
  const value = voiceResult({ action: 'log', exercise: 'bridges', done: 10, reply: 'I heard ten bridges.', evidence: { done: 'ten', reps: '', sets: '', holdSeconds: '', side: '' } });
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.voiceTurn({ said: 'I did ten bridges my physio gave me', context: voiceContext() });
  assert.equal(result.action, 'log'); assert.equal(result.done, 10);
});

test('voice pain stays null when speech reports ease rather than explicit absence of pain', async () => {
  for (const evidence of ['', 'felt easy', 'no pain']) {
    const value = voiceResult({ action: 'log', exercise: 'bridges', done: 10, effort: 'easy', pain: 'none',
      reply: 'Ten painless bridges recorded.', evidence: { done: 'ten', pain: evidence } });
    const f = fixture([{ source: 'on_device', value }]);
    const result = await f.client.voiceTurn({ said: 'I did ten bridges today, they felt easy', context: voiceContext() });
    assert.equal(result.ok, true); assert.equal(result.done, 10); assert.equal(result.effort, 'easy');
    assert.equal(result.pain, null);
    assert.doesNotMatch(result.reply, /painless/);
  }
});

test('voice retains explicitly reported no-pain and pain states with quoted evidence', async () => {
  for (const [said, pain, evidence] of [
    ['I did five heel slides with no pain', 'none', 'no pain'],
    ['My knee hurts after heel slides', 'some', 'My knee hurts'],
    ['I need to stop because my knee hurts', 'stop', 'my knee hurts']
  ]) {
    const f = fixture([{ source: 'on_device', value: voiceResult({ pain, evidence: { pain: evidence } }) }]);
    const result = await f.client.voiceTurn({ said, context: voiceContext() });
    assert.equal(result.ok, true); assert.equal(result.pain, pain);
    if (pain === 'stop') assert.match(result.reply, /stop exercising/);
  }
});
test('on-device check-in keeps only counts the person said (Nano returned 0 for "stopped at five")', async () => {
  const value = { done: 0, effort: 'hard', pain: 'some', reply: 'Okay', fieldFix: { field: 'side', value: 'both' } };
  const f = fixture([{ source: 'on_device', value }]);
  const result = await f.client.parseCheckIn({ said: 'I stopped at five, it was hard and my knee hurt a bit', context: exercise() });
  assert.equal(result.ok, true); assert.equal(result.done, 5); assert.equal(result.fieldFix, undefined);
  const g = fixture([{ source: 'on_device', value: { done: 7, effort: null, pain: null, reply: 'Okay' } }]);
  assert.equal((await g.client.parseCheckIn({ said: 'it felt fine', context: exercise() })).done, null);
  const h = fixture([{ source: 'on_device', value: { done: 20, effort: null, pain: null, reply: 'Okay' } }]);
  assert.equal((await h.client.parseCheckIn({ said: 'I did twenty five', context: exercise() })).done, 25);
});
test('sheet reading is cloud-first when allowed; an on-device draft never keeps a side', async () => {
  const f = fixture([{ source: 'in_cloud', value: extracted() }], { cloud: true });
  await f.client.extractPlan({ images: [photo()] });
  assert.equal(f.calls[0].mode, 'PREFER_IN_CLOUD');
  const local = extracted(); local.exercises[0].side = 'both'; local.exercises[0].unclear = ['holdSeconds']; local.exercises[0].doseCandidates.side = ['both'];
  const g = fixture([{ source: 'on_device', value: local }]);
  const r = await g.client.extractPlan({ images: [photo()] });
  assert.equal(g.calls[0].mode, 'ONLY_ON_DEVICE'); assert.equal(r.route, 'on-device');
  assert.equal(r.exercises[0].side, null); assert.ok(r.exercises[0].unclear.includes('side'));
});
