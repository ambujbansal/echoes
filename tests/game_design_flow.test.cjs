const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function createGame() {
  const element = { addEventListener() {}, classList: { toggle() {} } };
  const context = vm.createContext({
    document: { getElementById: () => element, querySelectorAll: () => [] },
    navigator: {},
    window: { isSecureContext: false },
    fetch: () => new Promise(() => {}),
    setTimeout,
    clearTimeout,
  });
  vm.runInContext(fs.readFileSync('src/echoes_cli/web/app.js', 'utf8'), context);
  vm.runInContext("state.data = { active_pack: { id: 'pilot-city' } };", context);
  return expression => vm.runInContext(expression, context);
}

test('Old Harbor has distinct scene art and other packs retain their presentation', () => {
  const run = createGame();
  assert.match(run("sceneIllustration({ id: 'echo_001' })"), /<svg/);
  assert.match(run("sceneIllustration({ id: 'echo_002' })"), /<svg/);
  run("state.data.active_pack.id = 'ashford'");
  assert.equal(run("sceneIllustration({ id: 'echo_001' })"), '');
});

test('evidence can be skipped or solved without affecting other scenes', () => {
  const run = createGame();
  assert.match(run("inferenceMarkup({ id: 'echo_002' })"), /Check connection/);
  run('state.evidence.skipped = true');
  assert.equal(run("inferenceMarkup({ id: 'echo_002' })"), '');
  run('state.evidence.solved = true');
  assert.match(run("inferenceMarkup({ id: 'echo_002' })"), /Connection found/);
  assert.equal(run("inferenceMarkup({ id: 'echo_001' })"), '');
  assert.match(run("evidenceCallback({ id: 'echo_003' })"), /Your connection/);
});

test('bridge callbacks reflect the saved clock response', () => {
  const run = createGame();
  run("state.flowData = { flags: [{ id: 'act1_probe' }] }");
  assert.match(run("memoryCallback({ id: 'echo_003' })"), /questions at the clock/);
  run("state.flowData = { flags: [{ id: 'act1_soft' }] }");
  assert.match(run("memoryCallback({ id: 'echo_003' })"), /kindness/);
  run("state.flowData = { flags: [{ id: 'act1_withhold' }] }");
  assert.match(run("memoryCallback({ id: 'echo_003' })"), /silence/);
});
