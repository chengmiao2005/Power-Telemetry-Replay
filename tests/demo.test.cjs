'use strict';

const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');

const readDoc = file => readFileSync(join(__dirname, '..', 'docs', file), 'utf8');
// Load the demo's calculation code up to the first DOM helper.
const match = readDoc('index.html').match(/<script>([\s\S]*?)\nconst \$\s*=/);
assert.ok(match, 'Cannot find model in docs/index.html');
const { replay, truthJ } = runInNewContext(match[1] + '\n({ replay, truthJ })');

function checkJoules(actual, expected, label) {
  if (expected === 'NaN') {
    assert.equal(actual, null, label);
  } else {
    assert.ok(Number.isFinite(actual) && Math.abs(actual - Number(expected)) < 1e-9,
      label + ': expected ' + expected + ' J, got ' + actual);
  }
}

test('energy estimates and bounds match all 3,976 MATLAB sweep rows', () => {
  const [header, ...rows] = readDoc('sweep.csv').trim().split(/\r?\n/);
  assert.equal(header, 'gap_ms,start_ms,truth_J,all_J,short_J,observed_J,lower_J,upper_J');
  const seen = new Set();
  for (const row of rows) {
    const [gap, start, truth, all, short, observed, lower, upper] = row.split(',');
    const key = gap + ' ms at ' + start + ' ms';
    seen.add(key);
    const result = replay(+start, +gap);
    checkJoules(truthJ, truth, key + ' truth');
    checkJoules(result.all, all, key + ' unrestricted');
    checkJoules(result.short, short, key + ' limited');
    checkJoules(result.observed, observed, key + ' observed');
    checkJoules(result.observed, lower, key + ' lower bound');
    checkJoules(result.upper, upper, key + ' upper bound');
  }
  assert.equal(rows.length, 3976);
  assert.equal(seen.size, rows.length);
});

test('moving the same 20 ms gap changes the sign of the error', () => {
  checkJoules(replay(100, 20).error, 0, 'steady');
  checkJoules(replay(430, 20).error, 0.348, 'before the rising edge');
  checkJoules(replay(450, 20).error, -0.696, 'hidden pulse');
});

test('the 3 ms limit still requires both endpoints', () => {
  assert.equal(replay(0, 3).short, null);
  assert.equal(replay(997, 3).short, null);
  assert.equal(replay(100, 3).short, truthJ);
  assert.equal(replay(100, 4).short, null);
});
