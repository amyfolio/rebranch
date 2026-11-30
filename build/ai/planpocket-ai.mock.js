// Fixed fictional integration fixtures. Never use this module to interpret personal data.
const result = data => ({ ok: true, route: 'local-rule', ms: 0, error: null, simulated: true, ...structuredClone(data) });

export async function extractPlan({ images, hint } = {}) {
  // Fictional "printed 10 vs handwritten 15" demo: the conflicting value stays null; conflicts lists both.
  return result({ exercises: [
    { name: 'Example heel slide', sets: 1, reps: 5, holdSeconds: null, side: 'both', notes: '', unclear: [], page: 1,
      conflicts: {}, box: [120, 60, 300, 940] },
    { name: 'Example seated knee extension', sets: 1, reps: null, holdSeconds: null, side: 'both', notes: '', unclear: ['reps'], page: 1,
      conflicts: { reps: [10, 15] }, box: [340, 60, 520, 940] }
  ], readBack: 'Simulated fictional plan: example heel slide, 1 set, 5 repetitions, both sides. Example seated knee extension, 1 set, both sides: the sheet shows 10 printed and 15 handwritten repetitions, so please ask your therapist and confirm how many times.',
  source: { family: 'hep2go', clinic: 'Riverside Physio (fictional)', issued: '12 Nov 2026', codePresent: false } });
}

export async function parseCheckIn({ said, context } = {}) {
  return result({ done: 5, effort: 'ok', pain: 'none', reply: 'Simulated check-in: five repetitions recorded for this fictional example.' });
}

export async function visitSummary({ sessions, plan } = {}) {
  return result({ summary: 'Simulated fictional visit note: I tried my example routine and would like to discuss the unclear instructions.', flags: ['Fictional example: clarify the knee extension dose.'] });
}

export async function voiceTurn({ said, context } = {}) {
  return result({ action: 'none', exercise: null, done: null, effort: null, pain: null,
    note: '', query: '', reply: 'Simulated voice turn. No action was taken.' });
}
