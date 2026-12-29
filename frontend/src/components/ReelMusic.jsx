import { useRef, useState } from 'react';
import { Check, ExternalLink, Loader2, Music2, Upload } from 'lucide-react';

// Decode a file the user chose locally. Send only mono 16 kHz samples, never
// a video, its metadata or a URL for the server to download.
async function readClip(file) {
  if (file.size > 40 * 1024 * 1024) throw new Error('Choose a clip smaller than 40 MB.');
  const context = new OfflineAudioContext(1, 1, 16000);
  const audio = await context.decodeAudioData(await file.arrayBuffer()).catch(() => {
    throw new Error('Can’t read this file. Try an MP3, M4A or WAV clip.');
  });
  if (audio.duration < 2 || audio.duration > 180) throw new Error('Choose a clip between 2 seconds and 3 minutes.');
  const pcm = new DataView(new ArrayBuffer(audio.length * 2));
  const left = audio.getChannelData(0);
  const right = audio.numberOfChannels > 1 ? audio.getChannelData(1) : left;
  for (let i = 0; i < audio.length; i++) {
    const value = (left[i] + right[i]) / 2;
    pcm.setInt16(2 * i, Math.max(-1, Math.min(1, value)) * 32767, true);
  }
  return pcm.buffer;
}

export function ReelMusic({ reel, identify }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [matches, setMatches] = useState([]);
  const picker = useRef(null);
  const tracks = matches.length ? matches : reel.music_tracks || [];
  const canListen = reel.has_music_fingerprints;

  const scan = async (file) => {
    if (busy) return;
    setBusy(true);
    setMessage('');
    try {
      const found = await identify(reel.id, file ? await readClip(file) : undefined);
      if (found.length) setMatches(found);
      if (!found.length) {
        if (file) setMessage('No match. Try a section with clearer music.');
        else if (canListen) setMessage('No match in the sampled sections. Try a clip where the music is clearer.');
        else setMessage('No song credit found on Instagram. Choose a clip to check the audio.');
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-5" aria-live="polite">
      {tracks.length > 0 && (
        <div className="space-y-3">
          <div className="flex gap-2 items-center rd-label text-white/65">
            <Check size={15} className="text-[var(--green)]" /> Music saved
          </div>
          {tracks.map((track) => (
            <a key={track.artist + '/' + track.title}
              href={`https://open.spotify.com/search/${encodeURIComponent(track.title + ' ' + track.artist)}`}
              target="_blank" rel="noopener noreferrer" aria-label={`Search Spotify for ${track.title} by ${track.artist}`}
              className="flex items-center gap-3 p-3 rounded-lg bg-white/[0.06] hover:bg-white/10 no-underline">
              <span className="shrink-0 grid place-items-center h-10 w-10 rounded bg-[var(--blue)]"><Music2 size={20} /></span>
              <span className="flex-1 min-w-0 break-words">
                <strong className="block leading-tight">{track.title}</strong>
                <span className="text-sm text-white/70">{track.artist}</span>
                <span className="block text-xs text-white/55">{track.source === 'instagram' ? 'Instagram credit' : 'Shazam match'} · Search Spotify</span>
              </span>
              <ExternalLink size={16} className="shrink-0" />
            </a>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2 mt-3">
        {!tracks.length && (
          <button type="button" disabled={busy} className={`rd-btn rd-btn-sm ${canListen ? 'rd-btn-blue' : 'rd-btn-line !border-white/25'}`} onClick={() => scan()}>
            <Music2 size={16} /> {canListen ? 'Identify music' : 'Check Instagram credits'}
          </button>
        )}
        <button type="button" disabled={busy} className={`rd-btn rd-btn-sm ${canListen || tracks.length ? 'rd-btn-line !border-white/25' : 'rd-btn-blue'}`} onClick={() => picker.current?.click()}>
          <Upload size={15} /> {tracks.length ? 'Scan another clip' : 'Choose clip'}
        </button>
        <input type="file" hidden accept="audio/*,video/mp4,video/quicktime,video/webm" ref={picker}
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = '';
            if (file) scan(file);
          }} />
      </div>
      {busy && <div className="flex items-center gap-2 mt-3 text-sm" role="status"><Loader2 size={16} className="motion-safe:animate-spin" /> Checking for music…</div>}
      {message && <p className="mt-2 mb-0 text-sm text-white/80">{message}</p>}
      <p className="mt-2 mb-0 text-xs leading-relaxed text-white/55">
        {!tracks.length && (canListen
          ? 'Identify music checks different parts of this reel. '
          : 'No audio fingerprint was saved for this reel. Choose a clip to identify background music. ')}
        Only fingerprints go to Shazam. Use clips you can share. ReelDex discards them after lookup.
      </p>
    </div>
  );
}
