import { useEffect, useMemo, useState } from 'react';
import { cacheOpenedSummary } from '../lib/session';
import { AlertTriangle, Check, ChevronDown, ChevronUp, Copy, Download, FileText, FolderInput, Info, Languages, Loader2, Pause, Play, RotateCw, Square, Trash2, Volume2, VolumeX, X } from 'lucide-react';
import { useReadAloud } from '../lib/useReadAloud';
import { toast } from 'sonner';
import {
  cleanActions, copyText, downloadFile, fileSafe, formatDate, isPending, linkify,
  STATUS_LABEL, summaryText, toSrt,
} from '../lib/format';
import { ConfirmDialog, useOverlay } from './Dialog';
import { Thumb } from './ReelCard';
import { InstagramLink, LinkSavedBadge } from './InstagramLink';
import { ReelMusic } from './ReelMusic';
import { Similar } from './Discovery';
import { PersonalControls, StepRow } from './PersonalControls';
import { Highlight } from './Passage';

const clock = (sec) => {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};

const CAPTION_PREVIEW = 280;

const isEnglish =(lang) => !lang || /^(en|english)/i.test(lang);

function Section({ title, children, action }) {
  return (
    <section className="py-7 border-t border-white/10">
      <div className="flex items-center justify-between gap-3 mb-4">
        <h3 className="rd-label text-white/55 m-0">{title}</h3>
        {action}
      </div>
      {children}
    </section>
  );
}

function ReadButton({ reader, part }) {
  const phase = reader.state?.part === part ? reader.state.phase : null;
  const [Icon, label] = {
    loading: [Loader2, 'Preparing…'], playing: [Pause, 'Pause'], paused: [Play, 'Resume'], ready: [Play, 'Play'],
  }[phase] || [Volume2, 'Read aloud'];
  return <div className="inline-flex gap-2" role="group" aria-label={part + ' playback'}>
    <button type="button" className="rd-btn rd-btn-blue rd-btn-sm" disabled={phase === 'loading'}
      onClick={() => reader.toggle(part)}>
      <Icon size={16} className={phase === 'loading' ? 'motion-safe:animate-spin' : ''} />
      <span aria-live="polite">{label}</span>
    </button>
    {phase && <button type="button" className="rd-btn rd-btn-line rd-btn-sm" aria-label="Stop reading" title="Stop reading" onClick={reader.stop}>
      <Square size={14} fill="currentColor" />
    </button>}
  </div>;
}

function ReelSkeleton() {
  return (
    <div className="px-5 md:px-8 pt-7 pb-16">
      <div role="status" className="flex items-center gap-2 h-7 mb-5 rd-label text-white/80">
        <Loader2 size={18} aria-hidden="true" className="motion-safe:animate-spin text-[#6785ff]" />
        Loading reel…
      </div>
      <div aria-hidden="true">
        <div className="rd-skeleton h-9 md:h-12 mb-2" />
        <div className="rd-skeleton h-9 md:h-12 w-3/4" />
        <div className="flex items-center gap-3 mt-6 mb-7">
          <div className="rd-skeleton w-10 h-[52px]" />
          <div className="space-y-2">
            <div className="rd-skeleton w-32 h-4" />
            <div className="rd-skeleton w-20 h-3" />
          </div>
        </div>
        <Section title="Summary">
          <div className="space-y-3">
            {[96, 90, 98, 64].map((w) => <div key={w} className="rd-skeleton h-4" style={{ width: `${w}%` }} />)}
          </div>
        </Section>
      </div>
    </div>
  );
}

export function ReelDetail({ reelId, onAsk, onOpen, initialSlide, match, vault, onClose, onMove }) {
  // The sheet is already open on arrival. Animate only in-app opens.
  const [enterAnimation] = useState(vault.ready ? '' : ' animate-none');
  const listReel = vault.reels.find((r) => r.id === reelId);
  // Show what's already on this device at once; the request below refreshes it
  const [reel, setReel] = useState(() => vault.peekReel(reelId));
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [translated, setTranslated] = useState(null);
  const [showTranslated, setShowTranslated] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showTimes, setShowTimes] = useState(true);
  const [captionOpen, setCaptionOpen] = useState(match?.field === 'caption');

  useOverlay(true, onClose);

  // Load the full reel; reload when processing finishes
  const status = listReel?.status;
  // DM and returning users already have a credential. Only a new guest
  // needs to wait for /auth/session before requesting the reel.
  const { getReel } = vault;
  const token = vault.session?.auth_token;
  const canFetch = !!token || vault.ready;
  useEffect(() => {
    if (!canFetch) return;
    const ctrl = { cancelled: false };
    setError(null);
    getReel(reelId)
      .then((d) => {
        if (!ctrl.cancelled) {
          setReel(d);
          cacheOpenedSummary(token, d, summaryText(d.transcript?.summary || d.summary));
        }
      })
      .catch((err) => { if (!ctrl.cancelled) setError(err); });
    return () => { ctrl.cancelled = true; };
  }, [reelId, status, getReel, canFetch, token, attempt]);

  const data = reel?.id === reelId ? { ...reel, ...(listReel || {}), transcript: reel.transcript } : listReel;
  // The list has the summary but not key points or the transcript: show placeholders until they arrive
  const detailLoading = reel?.id !== reelId && !error;
  const t = data?.transcript;
  const pending = isPending(data);
  const failed = data?.status === 'failed';
  const linkOnly = failed && data.link_only;
  const actions = useMemo(() => cleanActions(data?.action_items), [data?.action_items]);
  const tools = actions.filter((a) => a.type !== 'step');
  const steps = actions.filter((a) => a.type === 'step');
  const checklist = vault.library.reels?.[reelId]?.steps;
  const noteLoaded = match?.field === 'note' && !!checklist;
  const keyPoints = (t?.key_points || []).map((k) => (typeof k === 'string' ? k : k?.text || k?.point || '')).filter(Boolean);
  const slides = data?.slides || [];
  const highlights = match?.terms || (match?.text ? [match.text] : []);
  useEffect(() => {
    if (!reel) return;
    const node = initialSlide ? document.getElementById(`slide-${initialSlide}`) : document.getElementById('matched-passage');
    if (node) (node.querySelector('mark') || node).scrollIntoView({ block: 'center' });
  }, [initialSlide, reel, match, noteLoaded]);
  const canTranslate = t && !slides.length && !isEnglish(t.language);
  // Saved from a DM preview: Instagram only showed the first slide of the post
  const coverOnly = slides.some(s => s.cover_only);

  const tr = translated || (t?.translated_text ? { translated_text: t.translated_text, translated_summary: t.translated_summary } : null);
  const summary = showTranslated && tr?.translated_summary ? tr.translated_summary : summaryText(t?.summary || data?.summary);
  const fullText = showTranslated && tr?.translated_text ? tr.translated_text : t?.full_text || '';
  const segments = showTranslated ? [] : (t?.segments || []).filter((s) => s && s.text);
  const readingEnglish = !!(showTranslated && tr?.translated_text);
  const reader = useReadAloud(reelId, fullText, readingEnglish, data?.caption, t?.language);

  const toggleTranslate = async () => {
    if (showTranslated) { setShowTranslated(false); return; }
    if (tr?.translated_text) { setShowTranslated(true); return; }
    setTranslating(true);
    try {
      const d = await vault.translate(reelId);
      setTranslated(d);
      setShowTranslated(true);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setTranslating(false);
    }
  };

  const copyTranscript = async () => {
    await copyText(fullText);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const name = fileSafe(data?.title);
  const music = data?.status === 'completed' && !data.slide_count && !slides.length
    ? <ReelMusic reel={data} identify={vault.identifyMusic} />
    : null;

  return (
    <>
      <div className={`rd-overlay${enterAnimation}`} onClick={onClose} />
      <aside className={`rd-sheet${enterAnimation}`} role="dialog" aria-modal="true" aria-label={data?.title || 'Reel'}>
        {/* Toolbar */}
        <div className="flex items-center gap-2 px-4 md:px-6 h-[60px] shrink-0 border-b border-white/10" style={{ paddingTop: 'env(safe-area-inset-top)' }}>
          <button type="button" className="rd-icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button>
          <div className="flex-1" />
          {data?.reel_url && !linkOnly && <InstagramLink url={data.reel_url} toolbar />}
          {data && !pending && (
            <button type="button" className="rd-icon-btn" onClick={() => onMove(data)} aria-label="Move to collection" title="Move to collection"><FolderInput size={17} /></button>
          )}
          {data && (
            <button type="button" className="rd-icon-btn hover:!border-[var(--red)] hover:!text-[var(--red)]" onClick={() => setConfirmDelete(true)} aria-label="Delete reel" title="Delete"><Trash2 size={17} /></button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto overscroll-contain">
          {error && !reel && (
            <div className="px-5 md:px-8 pt-7">
              <p role="alert" className="text-white/70 mb-4">{error.message}</p>
              <button type="button" className="rd-btn rd-btn-white rd-btn-sm" onClick={() => setAttempt((n) => n + 1)}>
                <RotateCw size={15} /> Try again
              </button>
            </div>
          )}
          {!data && detailLoading && <ReelSkeleton />}
          {data && (
            <div className="px-5 md:px-8 pt-7 pb-16">
              <div className="flex flex-wrap items-center gap-2 mb-5">
                {linkOnly ? <LinkSavedBadge /> : <span className="rd-pill">{data.category}</span>}
                {data.collection_name && <span className="rd-pill rd-pill-ink">{data.collection_name}</span>}
                {canTranslate && <span className="rd-pill rd-pill-ink uppercase">{t.language}</span>}
              </div>

              <h2 className="rd-display text-[clamp(36px,7vw,56px)] break-words" style={{ lineHeight: 0.92 }}>
                {pending ? 'Transcribing…' : data.title}
              </h2>

              <div className="flex items-center gap-3 mt-6">
                <Thumb reel={data} style={{ width: 40, height: 52 }} />
                <div className="min-w-0">
                  {data.author && <div className="font-semibold truncate">@{data.author}</div>}
                  <div className="rd-mono text-white/50">
                    saved {formatDate(data.created_at).toLowerCase()}{data.duration ? ` · ${clock(data.duration)}` : ''}
                  </div>
                </div>
              </div>

              {linkOnly && (
                <section className="mt-6 rounded-lg border border-amber-400/30 bg-amber-400/[.07] p-4 sm:p-5">
                  <h3 className="rd-label flex items-center gap-2 text-amber-300">
                    <Info size={16} aria-hidden="true" /> Summary unavailable
                  </h3>
                  <p className="text-white/80 text-[15px] leading-relaxed mt-2 mb-4">{data.error_message}</p>
                  <div className="flex flex-wrap gap-2 items-center">
                    <InstagramLink url={data.reel_url} />
                    <button type="button" className="rd-btn rd-btn-ghost text-white/80" onClick={() => vault.retryReel(reelId)}>
                      <RotateCw size={15} /> Try again
                    </button>
                  </div>
                </section>
              )}
              {data.status === 'completed' && <button className="rd-btn rd-btn-sm rd-btn-blue mt-5"
                onClick={() => onAsk({ kind: 'reel', id: reelId, label: data.title || 'Saved reel' })}>Ask this reel</button>}
              <PersonalControls id={reelId} library={vault.library} match={match} />

              {pending && (
                <div className="rd-ticket mt-8 flex items-center gap-4">
                  <Loader2 className="animate-spin shrink-0" size={22} />
                  <div>
                    <div className="rd-label">{STATUS_LABEL[data.status] || 'Processing'}</div>
                    <div className="text-white/80 text-[14px] mt-0.5">This usually takes under a minute. The page updates on its own.</div>
                  </div>
                </div>
              )}

              {failed && !linkOnly && (
                <div className="mt-8 rounded-lg border border-[var(--red)]/40 bg-[var(--red)]/10 p-5">
                  <div className="flex items-center gap-2 rd-label text-[var(--red)]"><AlertTriangle size={15} /> Couldn’t process this reel</div>
                  <p className="text-white/75 text-[14px] mt-2 mb-4">{data.error_message || 'Something went wrong while fetching or transcribing it.'}</p>
                  <button type="button" className="rd-btn rd-btn-white rd-btn-sm" onClick={() => vault.retryReel(reelId)}><RotateCw size={15} /> Try again</button>
                </div>
              )}

              {!pending && (!failed || slides.length > 0) && (
                <>
                  {data.audio_missing && (
                    <div className="mt-8 rounded-lg border border-white/15 bg-white/[0.04] p-5">
                      <div className="flex items-center gap-2 rd-label text-white"><VolumeX size={15} /> Audio didn’t come through</div>
                      <p className="text-white/75 text-[14px] mt-2 mb-0">
                        Instagram wouldn’t give us this reel’s sound, which can happen with licensed music{data.from_caption ? ', so the summary below comes from the creator’s caption' : ''}.
                      </p>
                    </div>
                  )}

                  {data.no_speech && (
                    <div className="mt-8 rounded-lg border border-white/15 bg-white/[0.04] p-5">
                      <div className="flex items-center gap-2 rd-label text-white"><VolumeX size={15} /> No talking in this reel</div>
                      {data.from_caption ? (
                        <p className="text-white/75 text-[14px] mt-2 mb-0">
                          Nobody really speaks in it, so the summary below comes from the creator’s caption.
                        </p>
                      ) : (
                        <p className="text-white/75 text-[14px] mt-2 mb-0">
                          It’s just music or visuals, so there was nothing to summarise.
                        </p>
                      )}
                      {music}
                    </div>
                  )}

                  {!data.no_speech && music && <div className="mb-6">{music}</div>}

                  {canTranslate && (
                    <button type="button" className="rd-btn rd-btn-line rd-btn-sm mt-7" onClick={toggleTranslate} disabled={translating}>
                      {translating ? <Loader2 size={15} className="animate-spin" /> : <Languages size={15} />}
                      {showTranslated ? 'Show original' : 'Translate to English'}
                    </button>
                  )}

                  {summary && !(data.no_speech && !data.from_caption) && (
                    <Section title={coverOnly ? 'Summary · cover slide and caption only' : slides.length ? `Summary · based on ${slides.filter(s => s.text).length} of ${slides.length} slides` : "Summary"}>
                      <p className="m-0 text-[17px] leading-relaxed text-white/90">{linkify(summary)}</p>
                    </Section>
                  )}

                  {detailLoading && (
                    <Section title="Key points">
                      <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading key points and transcript">
                        {[92, 78, 85].map((w) => <div key={w} className="rd-skeleton" style={{ height: 18, width: `${w}%` }} />)}
                      </div>
                    </Section>
                  )}

                  {keyPoints.length > 0 && (
                    <Section title="Key points">
                      <ul className="m-0 p-0 list-none flex flex-col gap-3">
                        {keyPoints.map((k, i) => (
                          <li key={i} className="flex gap-3">
                            <span className="rd-mono text-[var(--blue)] pt-1 shrink-0">{String(i + 1).padStart(2, '0')}</span>
                            <span className="text-white/85">{linkify(k)}</span>
                          </li>
                        ))}
                      </ul>
                    </Section>
                  )}

                  {tools.length > 0 && (
                    <Section title="Tools & links">
                      <div className="flex flex-wrap gap-2">
                        {tools.map((a, i) => (
                          <span key={i} className={`rd-pill ${a.type === 'code' ? '' : 'rd-pill-ink'} !h-auto min-h-[32px] py-1 whitespace-normal`}>
                            {a.type === 'code' && <span className="rd-mono opacity-60">code</span>}
                            {linkify(a.text)}
                          </span>
                        ))}
                      </div>
                    </Section>
                  )}

                  {(checklist || steps).length > 0 && (
                    <Section title="Steps & takeaways" action={checklist && <span className="rd-mono shrink-0" aria-live="polite">
                      {checklist.filter(s => s.done).length} / {checklist.length} done
                    </span>}>
                      <ol className="m-0 p-0 list-none flex flex-col gap-2">
                        {(checklist || steps).map((step, i) => (
                          <li key={step.key || i} className="bg-white/[0.04] border border-white/10 rounded-md p-3">
                            {checklist ? <StepRow step={step} id={reelId} library={vault.library} /> : linkify(step.text)}
                          </li>
                        ))}
                      </ol>
                    </Section>
                  )}

                  <Similar id={reelId} visit={vault.library.visit} onOpen={onOpen} />

                  {slides.length > 0 && (
                    <Section title="Slide text">
                      {coverOnly
                        ? <p className="rd-mono">Only the cover slide was available. Send the post link to @reeldex.io to read every slide.</p>
                        : <p className="rd-mono">Read {slides.filter(s => s.text).length} of {slides.length} slides</p>}
                      {slides.map(slide => (
                        <section key={slide.number} id={`slide-${slide.number}`} className="mt-5">
                          <h4>Slide {slide.number}</h4>
                          <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{slide.text ? <Highlight text={slide.text} terms={slide.number === initialSlide ? highlights : []} /> : ({video: 'Video slide', no_text: 'No text detected', unreadable: 'Could not read this slide'}[slide.status])}</p>
                        </section>
                      ))}
                      {!failed && slides.some(s => s.status === 'unreadable' || s.status === 'no_text') && (
                        <button className="rd-btn rd-btn-line rd-btn-sm" onClick={() => vault.retryReel(reelId)}>Retry slide text</button>
                      )}
                    </Section>
                  )}

                  {fullText.trim() && !slides.length && (
                    <Section
                      title="Transcript"
                      action={segments.length > 0 && (
                        <button type="button" className="rd-mono bg-transparent border-0 cursor-pointer text-white/55 hover:text-white" onClick={() => setShowTimes((v) => !v)}>
                          {showTimes ? 'hide times' : 'show times'}
                        </button>
                      )}
                    >
                      <div className="flex flex-wrap gap-2 mb-4">
                        <ReadButton reader={reader} part={readingEnglish ? 'translation' : 'transcript'} />
                        <button type="button" className="rd-btn rd-btn-line rd-btn-sm" onClick={copyTranscript}>
                          {copied ? <Check size={15} /> : <Copy size={15} />}{copied ? 'Copied' : 'Copy'}
                        </button>
                        <button type="button" className="rd-btn rd-btn-line rd-btn-sm" onClick={() => downloadFile(fullText, `${name}.txt`)}>
                          <FileText size={15} /> .txt
                        </button>
                        {!showTranslated && (
                          <button type="button" className="rd-btn rd-btn-line rd-btn-sm" onClick={() => downloadFile(toSrt(t, data.duration), `${name}.srt`, 'application/x-subrip;charset=utf-8')}>
                            <Download size={15} /> Subtitles .srt
                          </button>
                        )}
                      </div>
                      {segments.length > 0 && showTimes ? (
                        <div className="flex flex-col gap-2.5">
                          {segments.map((s, i) => (
                            <p key={i} id={match?.start != null && match.start === s.start ? 'matched-passage' : undefined} className="m-0 flex gap-3 text-[15px] leading-relaxed text-white/80">
                              <span className="rd-mono text-white/40 pt-[3px] w-[38px] shrink-0">{clock(s.start)}</span>
                              <span className="[overflow-wrap:anywhere]"><Highlight text={String(s.text).trim()} terms={match?.field === 'transcript' ? highlights : []} /></span>
                            </p>
                          ))}
                        </div>
                      ) : (
                        <p id={match?.field === 'transcript' ? 'matched-passage' : undefined} className="m-0 text-[15px] leading-relaxed text-white/80 whitespace-pre-wrap"><Highlight text={fullText} terms={match?.field === 'transcript' ? highlights : []} /></p>
                      )}
                    </Section>
                  )}

                  {data.caption?.trim() && (
                    <Section
                      title="Caption"
                      action={data.status === 'completed' && <ReadButton reader={reader} part="caption" />}
                    >
                      <p id={match?.field === 'caption' ? 'matched-passage' : undefined} className="m-0 text-[15px] leading-relaxed text-white/80 whitespace-pre-wrap [overflow-wrap:anywhere]">
                        {linkify(captionOpen || data.caption.length <= CAPTION_PREVIEW ? data.caption : `${data.caption.slice(0, CAPTION_PREVIEW).trimEnd()}…`,
                          match?.field === 'caption' ? (text, index) => <Highlight key={'text-' + index} text={text} terms={highlights} /> : undefined)}
                      </p>
                      {data.caption.length > CAPTION_PREVIEW && (
                        <button
                          type="button"
                          className="rd-btn rd-btn-line rd-btn-sm mt-4"
                          aria-expanded={captionOpen}
                          onClick={() => setCaptionOpen((v) => !v)}
                        >
                          {captionOpen ? <>Show less <ChevronUp size={15} /></> : <>Show full caption <ChevronDown size={15} /></>}
                        </button>
                      )}
                    </Section>
                  )}

                </>
              )}
            </div>
          )}
        </div>
      </aside>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Delete this reel?"
        body="Its notes, saved steps, transcript and summary will be removed. This can’t be undone."
        onConfirm={async () => { onClose(); await vault.deleteReels([reelId]); }}
      />
    </>
  );
}
