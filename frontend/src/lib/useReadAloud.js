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
  const neural = language === 'hi' || language === 'en';
  const voice = /Android/i.test(navigator.userAgent) ? null : localVoice(synth, language);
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

  async function getPart(index) {
    const request = new AbortController();
    const cancel = () => request.abort();
    signal.addEventListener('abort', cancel);
    const timeout = setTimeout(cancel, neural ? 56000 : 30000);
    try {
      const endpoint = neural ? path + '&chunk=' + index : path;
      return await api(endpoint, { method: 'POST', audio: true, signal: request.signal });
    } catch (err) {
      // A prefetched error belongs to the next passage, not the current one.
      return { error: request.signal.aborted ? 'Preparing audio took too long. Try again.' : err.message };
    } finally {
      clearTimeout(timeout);
      signal.removeEventListener('abort', cancel);
    }
  }

  async function stream(index, pending) {
    update('loading');
    const { blob, parts, error } = await pending;
    if (signal.aborted) return;
    if (getToken() !== token) return finish();
    if (error) {
      if (!index && neural && voice && window.SpeechSynthesisUtterance) {
        toast('Natural voice unavailable. Using your device voice.', { position: 'bottom-center', duration: 2500 });
        return readOnDevice();
      }
      return fail(error);
    }
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(blob);
    // Reuse the same player on mobile. Only keep one upcoming passage in memory.
    audio ??= new Audio();
    audio.src = url;
    audio.onerror = () => fail();
    let next;
    audio.onplaying = () => {
      if (!signal.aborted && !next && index + 1 < parts) next = getPart(index + 1);
    };
    audio.onended = () => {
      if (signal.aborted) return;
      if (index + 1 < parts) stream(index + 1, next || getPart(index + 1));
      else finish();
    };
    await playAudio();
  }

  function readOnDevice() {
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
        if (!index && !neural) stream(0, getPart(0));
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
    start() {
      if (neural || !voice || !window.SpeechSynthesisUtterance) stream(0, getPart(0));
      else readOnDevice();
    },
    stop,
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
