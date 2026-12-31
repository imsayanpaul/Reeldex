import test from 'node:test';
import assert from 'node:assert/strict';
import { speechLanguage, speechChunks, localVoice } from '../src/lib/readAloud.js';

test('detects Whisper language names, regional codes and Hindi captions', () => {
  assert.equal(speechLanguage('Hindi', 'नमस्ते'), 'hi');
  assert.equal(speechLanguage('hi-IN', 'test'), 'hi');
  assert.equal(speechLanguage('english', 'नमस्ते'), 'hi');
  assert.equal(speechLanguage('Marathi', 'नमस्कार'), 'mr');
  assert.equal(speechLanguage('bn_IN', 'বাংলা'), 'bn');
  assert.equal(speechLanguage('en-US', 'Hello'), 'en');
  assert.equal(speechLanguage(null, 'Hello'), 'en');
});

test('selects a local voice in the requested language only', () => {
  const online = { lang: 'hi-IN', localService: false };
  const hindi = { lang: 'hi_IN', localService: true };
  const synth = { getVoices: () => [online, {lang: 'en-IN', localService: true}, hindi] };
  assert.equal(localVoice(synth, 'hi'), hindi);
  assert.equal(localVoice(synth, 'bn'), undefined);
  assert.equal(localVoice(undefined, 'hi'), undefined);
  const premium = { lang: 'hi-IN', name: 'Hindi (Enhanced)', localService: true };
  assert.equal(localVoice({ getVoices: () => [hindi, premium] }, 'hi'), premium);
});

test('long readings keep every word, in order, and respect sentence endings', () => {
  const sentence = 'यह पाठ आवाज़ में पढ़ने के लिए लिखा गया है।';
  const original = Array(18).fill(sentence).join(' ');
  const chunks = speechChunks(original);
  assert.ok(chunks.length > 1 && chunks.every(c => c.length <= 160 && c.endsWith('।')));
  assert.equal(chunks.join(' '), original);
  assert.deepEqual(speechChunks('  '), []);
  const symbols = 'X' + '😀'.repeat(170);
  assert.equal(speechChunks(symbols).join(''), symbols);
  assert.ok(speechChunks(symbols).every(c => c.isWellFormed()));
});
