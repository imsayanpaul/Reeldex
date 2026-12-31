// Whisper can return a language name or a locale. The caption may differ from the audio.
const names = {
  english: 'en', hindi: 'hi', bengali: 'bn', urdu: 'ur', punjabi: 'pa', marathi: 'mr',
  gujarati: 'gu', tamil: 'ta', telugu: 'te', kannada: 'kn', malayalam: 'ml', nepali: 'ne',
  sanskrit: 'sa', assamese: 'as', spanish: 'es', french: 'fr', german: 'de', russian: 'ru',
  italian: 'it', arabic: 'ar', portuguese: 'pt', chinese: 'zh', japanese: 'ja', korean: 'ko',
  dutch: 'nl', indonesian: 'id', turkish: 'tr', vietnamese: 'vi', polish: 'pl', thai: 'th',
};

export function speechLanguage(language, text) {
  const name = (language || '').trim().toLowerCase().split(/[-_]/)[0];
  const code = names[name] || (/^[a-z]{2,3}$/.test(name) && name !== 'und' ? name : '');
  if (/[\u0900-\u097f]/.test(text) && !['mr', 'ne', 'sa'].includes(code)) return 'hi';
  if (/[\u0980-\u09ff]/.test(text) && code !== 'as') return 'bn';
  return code || 'en';
}

// Short utterances prevent long transcripts stalling in some device engines.
export function speechChunks(text) {
  const chunks = [];
  let rest = text.trim();
  while (rest.length > 160) {
    const prefix = rest.slice(0, 160);
    const sentence = Math.max(...['. ', '? ', '! ', '।', '॥', '。', '\n'].map(s => prefix.lastIndexOf(s)));
    let end = sentence >= 40 ? sentence + 1 : prefix.lastIndexOf(' ');
    if (end <= 0) end = /[\uD800-\uDBFF]$/.test(prefix) ? 159 : 160;
    chunks.push(rest.slice(0, end).trim());
    rest = rest.slice(end).trimStart();
  }
  if (rest) chunks.push(rest);
  return chunks;
}

export function localVoice(synth, language) {
  const matches = synth?.getVoices().filter(v =>
    v.localService && v.lang.toLowerCase().split(/[-_]/)[0] === language
  ) || [];
  return matches.find(v => /natural|premium|enhanced|neural/i.test(v.name)) || matches[0];
}
