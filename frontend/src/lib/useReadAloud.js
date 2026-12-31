import { useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { api } from './api';
import { getToken } from './session';
import { localVoice, speechChunks, speechLanguage } from './readAloud';

function playback({ text, language, path, update, finish }) {
  const ctrl = new AbortController();
  const { signal } = ctrl;
  const token = getToken();
  const synth = window.speechSynthesis;
  let utterance, audio, url, timer;
  const stop = () => {
    ctrl.abort();
    clearTimeout(timer);
    if (utterance) {
      synth.cancel();
      if (synth.paused) synth.resume();
    }
    audio?.pause();
    if (url) URL.revokeObjectURL(url);
  };
  const fail = message => {
    if (!signal.aborted) finish(message || 'Couldn’t play this reading. Try again.');
  };

  async function playAudio() {
    try {
      await audio.play();
      if (!signal.aborted) update('playing');
    } catch (err) {
      // Some in-app browsers require another tap after the audio arrives.
      if (err.name === 'NotAllowedError' && !signal.aborted) update('ready');
      else fail();
    }
  }

  async function backup() {
    timer = setTimeout(() => fail('Preparing audio took too long. Try again.'), 30000);
    try {
      const blob = await api(path, { method: 'POST', audio: true, signal });
      clearTimeout(timer);
      if (signal.aborted) return;
      if (getToken() !== token) return finish();
      url = URL.createObjectURL(blob);
      audio = new Audio(url);
      audio.onended = () => { if (!signal.aborted) finish(); };
      audio.onerror = () => fail();
      await playAudio();
    } catch (err) { fail(err.message); }
  }

  function start() {
    // Android WebViews can terminate speech on pause. Media playback supports
    // pause and resume consistently there, even without a Web Speech engine.
    const voice = /Android/i.test(navigator.userAgent) ? null : localVoice(synth, language);
    if (!voice || !window.SpeechSynthesisUtterance) return backup();
    const chunks = speechChunks(text);
    function read(index) {
      if (signal.aborted) return;
      if (index >= chunks.length || token !== getToken()) return finish();
      const next = new SpeechSynthesisUtterance(chunks[index]);
      utterance = next;
      next.voice = voice;
      next.lang = voice.lang;
      const unavailable = () => {
        if (signal.aborted || utterance !== next) return;
        clearTimeout(timer);
        utterance = null;
        synth.cancel();
        if (!index) backup();
        else fail();
      };
      next.onstart = () => {
        if (signal.aborted || utterance !== next) return;
        clearTimeout(timer);
        update('playing');
      };
      next.onend = () => {
        if (signal.aborted || utterance !== next) return;
        clearTimeout(timer);
        utterance = null;
        read(index + 1);
      };
      next.onerror = unavailable;
      timer = setTimeout(unavailable, 6000);
      try { synth.speak(next); } catch { unavailable(); }
    }
    read(0);
  }

  return {
    start, stop,
    pause() {
      if (audio) audio.pause();
      else synth.pause();
      update('paused');
    },
    resume() {
      if (audio) return playAudio();
      synth.resume();
      update('playing');
    },
  };
}

export function useReadAloud(reelId, text, translated, caption, language) {
  const current = useRef(null);
  const [state, setState] = useState(null);
  const stop = () => {
    current.current?.stop();
    current.current = null;
    setState(null);
  };
  useEffect(() => {
    // Warm up the voice list only. Speech and the fallback request require a click.
    window.speechSynthesis?.getVoices();
    window.addEventListener('pagehide', stop);
    return () => {
      window.removeEventListener('pagehide', stop);
      current.current?.stop();
      current.current = null;
    };
  }, []);
  useEffect(() => {
    if (current.current) stop();
  }, [reelId, text, translated, caption, language]);

  function toggle(part) {
    if (current.current && state?.part === part) {
      if (state.phase === 'playing') current.current.pause();
      else if (state.phase !== 'loading') current.current.resume();
      return;
    }
    stop();
    const content = part === 'caption' ? caption : text;
    const lang = part === 'translation' ? 'en' : speechLanguage(language, content);
    const update = phase => setState({ part, phase });
    const finish = message => { stop(); if (message) toast.error(message); };
    update('loading');
    current.current = playback({
      text: content, language: lang, update, finish,
      path: '/reels/' + reelId + '/read-aloud?' + new URLSearchParams({ language: lang, part }),
    });
    current.current.start();
  }
  return { state, toggle, stop };
}
