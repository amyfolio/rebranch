const str = { type: 'string' };
const num = { type: 'integer', nullable: true, minimum: 0 };
const list = items => ({ type: 'array', items });
const obj = properties => ({ type: 'object', properties, required: Object.keys(properties) });
export const fields = ['name', 'sets', 'reps', 'holdSeconds', 'side', 'notes'];
export const voiceActions = ['log', 'note', 'start', 'list', 'add', 'find', 'undo', 'end', 'none'];
const side = { type: 'string', enum: ['left', 'right', 'both'], nullable: true };
export const sourceFamilies = ['hep2go', 'physitrack', 'medbridge', 'clinic-leaflet', 'handwritten', 'unknown'];
// Gemini native bounding box: [ymin, xmin, ymax, xmax], 0-1000 relative to the exercise's page.
const box = { type: 'array', nullable: true, minItems: 4, maxItems: 4, items: { type: 'integer', minimum: 0, maximum: 1000 } };
export const voiceExerciseSchema = obj({ name: str, reps: num, sets: num, holdSeconds: num, side });
export const exerciseSchema = obj({
  name: str, sets: num, reps: num, holdSeconds: num,
  side: { type: 'string', enum: ['left', 'right', 'both'], nullable: true },
  doseCandidates: obj({
    sets: list({ type: 'integer', minimum: 0 }),
    reps: list({ type: 'integer', minimum: 0 }),
    holdSeconds: list({ type: 'integer', minimum: 0 }),
    side: list({ type: 'string', enum: ['left', 'right', 'both'] })
  }),
  unclear: list({ type: 'string', enum: fields.filter(field => field !== 'notes') }), page: { type: 'integer', minimum: 1 },
  box
});
export const sourceSchema = obj({ family: { type: 'string', enum: sourceFamilies }, clinic: str, issued: str, codePresent: { type: 'boolean' } });
export const schemas = {
  // box and source are required so the model emits them; client.js repairs a missing or bad value before validation.
  extractPlan: obj({ exercises: list(exerciseSchema), readBack: str, needsCloud: { type: 'boolean' }, source: sourceSchema }),
  parseCheckIn: {
    ...obj({ done: num, effort: { type: 'string', enum: ['easy', 'ok', 'hard'], nullable: true },
      pain: { type: 'string', enum: ['none', 'some', 'stop'], nullable: true }, reply: str,
      fieldFix: obj({ field: { type: 'string', enum: fields }, value: str }) }),
    required: ['done', 'effort', 'pain', 'reply']
  },
  visitSummary: obj({ summary: str, flags: list(str) }),
  voiceTurn: {
    ...obj({ action: { type: 'string', enum: voiceActions }, exercise: { type: 'string', nullable: true },
      done: num, effort: { type: 'string', enum: ['easy', 'ok', 'hard'], nullable: true },
      pain: { type: 'string', enum: ['none', 'some', 'stop'], nullable: true }, note: str, query: str, reply: str,
      add: voiceExerciseSchema,
      evidence: obj({ done: str, reps: str, sets: str, holdSeconds: str, side: str, pain: str }) }),
    required: ['action', 'exercise', 'done', 'effort', 'pain', 'note', 'query', 'reply', 'evidence']
  }
};

// Model schemas constrain generation; validate again before trusting output in the app.
export function validate(schema, value) {
  if (value === null && schema.nullable) return true;
  if (schema.type === 'object') return value !== null && typeof value === 'object' && !Array.isArray(value)
    && schema.required.every(k => Object.hasOwn(value, k))
    && Object.entries(value).every(([k, v]) => Object.hasOwn(schema.properties, k) && validate(schema.properties[k], v));
  if (schema.type === 'array') return Array.isArray(value) && value.length <= 100 && value.every(v => validate(schema.items, v));
  if (schema.type === 'integer') return Number.isSafeInteger(value) && value >= (schema.minimum ?? 0) && value <= 100000;
  if (schema.type === 'boolean') return typeof value === 'boolean';
  return typeof value === 'string' && value.length <= 12000 && (!schema.enum || schema.enum.includes(value));
}
