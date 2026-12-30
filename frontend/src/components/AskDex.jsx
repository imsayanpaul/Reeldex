import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { ArrowUp, ArrowUpRight, Bookmark, BookmarkCheck, Check, ChevronLeft, ChevronRight, Copy, Download, History, Loader2, MessageCircle, Plus, RotateCcw, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { copyText, downloadFile, fileSafe, formatDate, isInstagramUrl, openInstagramUrl, sanitizeMarkdown, toMarkdown, toWhatsApp } from '../lib/format';
import { Dialog } from './Dialog';
import { prefetchReel } from '../lib/reelCache';
import { Passage } from './Passage';
import { planItems } from '../lib/discovery';
import { countOutcome } from '../lib/useVaultSearch';

const SUGGESTIONS = [
  'What AI & design tools were mentioned?',
  'List all key websites and tools mentioned',
  'What are the top health & wellness tips?',
];

function PlainAnswer({ children }) {
  return <div className="whitespace-pre-wrap break-words">{children}</div>;
}

// Only formatting needs the extra download. The composer, citations and
// answer text stay usable even on a slow connection or a failed import.
const loadMarkdown = () => import('react-markdown').catch(() => ({ default: PlainAnswer }));
const Markdown = lazy(loadMarkdown);

const mdComponents = {
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      onClick={(e) => isInstagramUrl(href) && openInstagramUrl(href, e)}
    >
      {children}
    </a>
  ),
};

function CopyButton({ label, icon: Icon, onCopy }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="rd-btn rd-btn-line rd-btn-sm !border-white/20"
      onClick={async () => { await onCopy(); setDone(true); setTimeout(() => setDone(false), 1500); }}
    >
      {done ? <Check size={14} /> : <Icon size={14} />}{done ? 'Copied' : label}
    </button>
  );
}

function CitationRow({ cites, onOpen }) {
  const rowRef = useRef(null);
  const [canBack, setCanBack] = useState(false);
  const [canForward, setCanForward] = useState(false);

  useEffect(() => {
    const row = rowRef.current;
    const update = () => {
      setCanBack(row.scrollLeft > 1);
      setCanForward(row.scrollWidth - row.clientWidth - row.scrollLeft > 1);
    };
    const observer = new ResizeObserver(update);
    observer.observe(row);
    row.addEventListener('scroll', update, { passive: true });
    return () => {
      observer.disconnect();
      row.removeEventListener('scroll', update);
    };
  }, [cites.length]);

  const step = (direction) => {
    const row = rowRef.current;
    const [first, second] = row.children;
    const stride = second ? second.offsetLeft - first.offsetLeft : row.clientWidth;
    row.scrollBy({ left: direction * stride });
  };

  const navigate = (event) => {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
    const next = event.key === 'ArrowLeft' ? event.target.previousElementSibling : event.target.nextElementSibling;
    if (next) {
      event.preventDefault();
      next.focus({ preventScroll: true });
      next.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    }
  };

  return (
    <div className="min-w-0" role="group" aria-label="From your reels">
      <div className="flex items-center justify-between gap-2 mb-2">
        <div className="rd-label text-white/60">From your reels</div>
        {(canBack || canForward) && (
          <div className="flex gap-2">
            <button type="button" aria-label="Previous reels" className="rd-icon-btn disabled:opacity-35 disabled:cursor-default" disabled={!canBack} onClick={() => step(-1)}><ChevronLeft size={18} /></button>
            <button type="button" aria-label="Next reels" className="rd-icon-btn disabled:opacity-35 disabled:cursor-default" disabled={!canForward} onClick={() => step(1)}><ChevronRight size={18} /></button>
          </div>
        )}
      </div>
      <div ref={rowRef} onKeyDown={navigate} className="flex gap-2 overflow-x-auto snap-x snap-mandatory motion-safe:scroll-smooth no-scrollbar pb-1">
        {cites.map((c, i) => (
          <button
            key={`${c.reel_id || c.id}-${i}`}
            type="button"
            // Cited reels are finished ones, so their details can load before the click
            onPointerEnter={() => prefetchReel({ id: c.reel_id || c.id, status: 'completed' })}
            onPointerDown={() => prefetchReel({ id: c.reel_id || c.id, status: 'completed' })}
            onClick={() => onOpen(c.reel_id || c.id, c.slide, c.match)}
            className={`rd-card snap-start shrink-0 w-[220px] !min-h-0 !p-3 ${['is-white', 'is-blue', 'is-gray'][i % 3]}`}
          >
            <div className="flex items-start justify-between gap-2">
              <span className="text-[14px] font-semibold leading-snug line-clamp-2">{c.match && `${i + 1}. `}{c.title}{!c.match && c.slide ? ` · Slide ${c.slide}` : ''}</span>
              <ArrowUpRight size={15} className="shrink-0" />
            </div>
            {c.match && <Passage match={c.match} />}
            {c.author && <span className="rd-mono opacity-75 mt-2 truncate">@{c.author}</span>}
          </button>
        ))}
      </div>
    </div>
  );
}

function Answer({ msg, question, onOpen, onMore, busy, setChecked, makePlan }) {
  const tasks = planItems(msg);
  const conflicts = tasks.filter(t => /^conflict\b/i.test(t.text));
  const hasConflict = new Set(conflicts.map(t => t.source.reel_id || t.source.id)).size >= 2;
  const [rating, setRating] = useState(null);
  const rate = async (event) => {
    setRating('sending');
    try { await countOutcome(event); setRating(event); }
    catch { setRating(null); toast.error('Couldn’t save feedback. Please try again.'); }
  };
  const text = sanitizeMarkdown(hasConflict
    ? msg.content.split('\n').filter(line => !/^- (?:\*\*)?conflict\b/i.test(line)).join('\n').trim()
    : msg.content);
  const cites = (msg.citations || []).filter((c) => c && (c.reel_id || c.id)).slice(0, 30);
  return (
    <div className="flex flex-col gap-4">
      {hasConflict && <div className="border-l-2 border-amber-400 bg-amber-400/10 p-3 text-sm">
        <strong className="text-amber-300">Conflicting advice</strong>
        {conflicts.map(({ text, source }, i) => <button key={i} className="block mt-2 text-left hover:underline [overflow-wrap:anywhere]"
          onClick={() => onOpen(source.reel_id || source.id, source.slide, source.match)}>
          <span className="block text-amber-200 text-xs">{source.title} ↗</span>{text.replace(/^conflict\s*[:–—-]?\s*/i, '')}</button>)}
      </div>}
      {text && <div className="rd-prose text-white/90">
        <Suspense fallback={<PlainAnswer>{text}</PlainAnswer>}>
          <Markdown components={mdComponents}>{text}</Markdown>
        </Suspense>
      </div>}

      {tasks.length > 0 && <div>
        {msg.checked ? <div className="rounded-lg p-4 border border-white/20 bg-white/5">
          <div className="flex gap-3 justify-between items-center">
            <h3 className="rd-label">Checklist · {msg.checked.length}/{tasks.length}</h3>
            <button className="text-sm underline" onClick={() => setChecked(null)}>Remove checklist</button>
          </div>
          {tasks.map(({ text, source }, i) => (
            <div key={i} className="mt-3 text-sm">
              <label className="flex items-start gap-3 cursor-pointer">
                <input type="checkbox" className="size-5 shrink-0 accent-[var(--blue)]" checked={msg.checked.includes(i)}
                  onChange={e => setChecked(e.target.checked ? [...msg.checked, i] : msg.checked.filter(n => n !== i))} />
                <span className={msg.checked.includes(i) ? 'line-through opacity-60' : ''}>{text}</span>
              </label>
              <button className="text-left ml-8 mt-1 text-[#a2b5ff] hover:underline [overflow-wrap:anywhere]"
                onClick={() => onOpen(source.reel_id || source.id, source.slide, source.match)}>↗ {source.title || 'Source reel'}</button>
            </div>
          ))}
        </div> : <div className="flex flex-wrap gap-2">
          <button className="rd-btn rd-btn-sm rd-btn-white" onClick={() => setChecked([])}>Make checklist</button>
          {makePlan && <button className="rd-btn rd-btn-sm rd-btn-blue" disabled={busy} onClick={makePlan}>Learning plan</button>}
        </div>}
      </div>}
      {cites.length > 0 && <CitationRow cites={cites} onOpen={onOpen} />}
      <div className="flex items-center gap-3 text-sm text-white/70" aria-live="polite">
        {rating ? (rating === 'sending' ? 'Saving…' : 'Thanks for the feedback.') : <>
          Was this useful?
          <button className="underline py-1" onClick={() => rate('helpful')}>Yes</button>
          <button className="underline py-1" onClick={() => rate('unhelpful')}>No</button>
        </>}
      </div>

      <div className="flex flex-wrap gap-2">
        <CopyButton label="WhatsApp" icon={MessageCircle} onCopy={() => copyText(toWhatsApp(msg.content))} />
        <CopyButton label="Markdown" icon={Copy} onCopy={() => copyText(toMarkdown(msg.content))} />
        <button
          type="button"
          className="rd-btn rd-btn-line rd-btn-sm !border-white/20"
          onClick={() => downloadFile(`# ${question}\n\n${toMarkdown(msg.content)}\n`, `${fileSafe(question).slice(0, 60)}.md`, 'text/markdown;charset=utf-8')}
        >
          <Download size={14} /> .md
        </button>
        {onMore && (
          <button type="button" className="rd-btn rd-btn-ghost rd-btn-sm text-[#8ea6ff]" onClick={onMore} disabled={busy}>
            <Plus size={14} /> Show more results
          </button>
        )}
      </div>
    </div>
  );
}

// Only what the server needs to keep
const toSaved = (messages) => messages.map(({ role, content, citations, checked }) => (
  citations?.length ? { role, content, checked: checked ?? undefined, citations: citations.slice(0, 30) } : { role, content }
));

function SavedChats({ open, onClose, activeId, onLoad, onDeleted }) {
  const [chats, setChats] = useState(null);
  const [loadingId, setLoadingId] = useState(null);
  const [confirmId, setConfirmId] = useState(null);

  useEffect(() => {
    if (!open) return;
    setConfirmId(null);
    api('/chats').then(setChats).catch((err) => { toast.error(err.message); setChats([]); });
  }, [open]);

  const load = async (c) => {
    setLoadingId(c.id);
    try {
      const full = await api(`/chats/${c.id}`);
      onLoad(full);
      onClose();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setLoadingId(null);
    }
  };

  const remove = async (c) => {
    if (confirmId !== c.id) { setConfirmId(c.id); return; }
    try {
      await api(`/chats/${c.id}`, { method: 'DELETE' });
      setChats((prev) => prev.filter((x) => x.id !== c.id));
      onDeleted(c.id);
      toast.success('Chat deleted');
    } catch (err) {
      toast.error(err.message);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} kicker="ask dex" title="Saved chats" wide>
      {chats === null ? (
        <Loader2 className="animate-spin text-white/60" />
      ) : chats.length === 0 ? (
        <p className="m-0 text-white/60">No saved chats yet. Ask something, then hit <b className="text-white">Save chat</b>.</p>
      ) : (
        <ul className="m-0 p-0 list-none flex flex-col gap-1.5">
          {chats.map((c) => (
            <li key={c.id} className={`flex items-center gap-2 rounded-md border ${c.id === activeId ? 'border-[var(--blue)] bg-[var(--blue)]/15' : 'border-white/10 hover:bg-white/5'}`}>
              <button type="button" onClick={() => load(c)} className="flex-1 min-w-0 text-left bg-transparent border-0 cursor-pointer px-4 py-3">
                <span className="block font-semibold truncate">{c.title}</span>
                {c.scope && <span className="block truncate text-sm text-[#a2b5ff]">{c.scope.kind} · {c.scope.label}</span>}
                <span className="block rd-mono text-white/45 mt-0.5">
                  {formatDate(c.updated_at).toLowerCase()} · {c.message_count} message{c.message_count === 1 ? '' : 's'}{c.id === activeId ? ' · open' : ''}
                </span>
              </button>
              {loadingId === c.id ? (
                <Loader2 size={16} className="animate-spin text-white/60 mr-4" />
              ) : (
                <button
                  type="button"
                  onClick={() => remove(c)}
                  className={`rd-btn rd-btn-sm mr-2 ${confirmId === c.id ? 'rd-btn-danger' : 'rd-btn-ghost text-white/55'}`}
                  aria-label={`Delete ${c.title}`}
                >
                  <Trash2 size={15} />{confirmId === c.id && 'Delete?'}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </Dialog>
  );
}

export default function AskDex({ scope, setScope, messages, setMessages, chatId, setChatId, onOpen, reelCount }) {
  const [savedOpen, setSavedOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const dirty = useRef(false);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);
  const answerRef = useRef(null);
  const inputRef = useRef(null);
  const abortRef = useRef(null);

  useEffect(() => { void loadMarkdown(); }, []);
  useEffect(() => {
    if (!messages.length) return;
    if (busy) endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
    else answerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [messages.length, busy]);
  useEffect(() => () => abortRef.current?.abort(), []);

  const send = async (text, plan = false) => {
    const question = text.trim();
    if (!question || busy || saving) return;
    const evidence_ids = plan && messages.at(-1)?.citations?.length ?
      [...new Set(messages.at(-1).citations.map(c => c.reel_id || c.id))] : undefined;
    const history = messages.map(({ role, content }) => ({ role, content }));
    setMessages((prev) => [...prev, { role: 'user', content: question }]);
    setInput('');
    if (inputRef.current) inputRef.current.style.height = 'auto';
    setBusy(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      const data = await api(scope || evidence_ids ? '/chat/scoped' : '/chat', { method: 'POST', body: { question, history, scope, evidence_ids }, signal: ctrl.signal });
      if (ctrl.signal.aborted) return;
      dirty.current = true;
      setMessages((prev) => [...prev, { role: 'assistant', content: data.answer || '', citations: data.citations || [], checked: plan && data.citations?.length ? [] : undefined }]);
    } catch (err) {
      if (err.name === 'AbortError') return;
      toast.error(err.message);
      setMessages((prev) => prev.slice(0, -1));
      setInput(question);
    } finally {
      setBusy(false);
    }
  };

  const submit = (e) => { e.preventDefault(); send(input); };

  const updates = useRef(Promise.resolve());
  const check = (index, checked) => {
    dirty.current = true;
    setMessages(old => old.map((m, i) => i === index ? { ...m, checked } : m));
  };

  // Once a chat is saved, each new answer is added to it automatically
  useEffect(() => {
    if (!chatId || !dirty.current || !messages.length || busy) return;
    dirty.current = false;
    const body = { messages: toSaved(messages), scope };
    updates.current = updates.current.then(() => api('/chats/' + chatId, { method: 'PUT', body }))
      .catch(err => {
        if (err.status === 404) setChatId(old => old === chatId ? null : old);
        toast.error('Chat update failed. ' + err.message);
      });
  }, [messages, chatId, setChatId, scope, busy]);

  const saveChat = async () => {
    setSaving(true);
    try {
      const c = await api('/chats', { method: 'POST', body: { messages: toSaved(messages), scope } });
      setChatId(c.id);
      toast.success('Chat saved. New answers are added to it automatically.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  const newChat = () => { abortRef.current?.abort(); setInput(''); setMessages([]); setChatId(null); };
  const suggestions = scope?.kind === 'selection' ? [
    'Compare these reels and highlight conflicting advice.', 'What do these reels agree on?', 'Build a step-by-step learning plan.',
  ] : scope ? ['Summarise the key takeaways.', 'Which tools are mentioned?', 'What steps should I follow?'] : SUGGESTIONS;

  // The question an answer was replying to (for file names and "show more")
  const questionFor = (i) => {
    for (let j = i - 1; j >= 0; j -= 1) if (messages[j].role === 'user') return messages[j].content;
    return 'answer';
  };

  const lastAssistant = messages.map((m) => m.role).lastIndexOf('assistant');

  return (
    <section className="rd-ink-grid min-h-[calc(100vh-var(--nav-h))] flex flex-col">
      <div className="rd-wrap flex-1 flex flex-col max-w-[880px] pt-10 md:pt-14 pb-[calc(var(--tabbar-h)+174px)] min-[900px]:pb-48">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
          <div>
            <div className="rd-mono text-white/55 mb-3 [overflow-wrap:anywhere]">{scope ? scope.kind + ' · ' + scope.label : 'ai across ' + reelCount + ' saved reel' + (reelCount === 1 ? '' : 's')}</div>
            <h1 className="rd-display text-[clamp(56px,11vw,120px)]">Ask <span className="text-[var(--blue)]">Dex</span></h1>
          </div>
          <div className="flex flex-wrap sm:justify-end gap-2 shrink-0">
            {messages.length > 0 && (chatId ? (
              <span className="rd-btn rd-btn-sm !cursor-default text-[var(--green)] !px-2" title="Saved. New answers are added automatically">
                <BookmarkCheck size={15} /> Chat saved
              </span>
            ) : (
              <button type="button" className="rd-btn rd-btn-blue rd-btn-sm" onClick={saveChat} disabled={busy || saving}>
                {saving ? <Loader2 size={14} className="animate-spin" /> : <Bookmark size={14} />} Save chat
              </button>
            ))}
            <button type="button" className="rd-btn rd-btn-line rd-btn-sm !border-white/25" disabled={busy || saving} onClick={() => setSavedOpen(true)}>
              <History size={14} /> Saved chats
            </button>
            {messages.length > 0 && (
              <button type="button" className="rd-btn rd-btn-line rd-btn-sm !border-white/25" onClick={newChat} disabled={busy || saving}>
                <RotateCcw size={14} /> New
              </button>
            )}
          </div>
        </div>

        {messages.length === 0 && (
          <div className="grid gap-3 sm:grid-cols-3">
            {suggestions.map((s, i) => (
              <button
                key={s}
                type="button"
                onClick={() => send(s, s.includes('learning plan'))}
                className={`rd-card !min-h-[150px] ${['is-white', 'is-blue', 'is-gray'][i]}`}
              >
                <span className="rd-arrow self-end"><ArrowUpRight size={16} /></span>
                <span className="mt-auto text-[19px] font-semibold leading-tight" style={{ fontStretch: '92%' }}>{s}</span>
              </button>
            ))}
          </div>
        )}

        <div className="flex flex-col gap-8">
          {messages.map((m, i) => (m.role === 'user' ? (
            <div key={i} className="self-end max-w-[85%] bg-[var(--blue)] text-white rounded-lg rounded-br-sm px-4 py-3 text-[15px] whitespace-pre-wrap break-words">
              {m.content}
            </div>
          ) : (
            <div key={i} ref={i === lastAssistant ? answerRef : null} className="scroll-mt-[calc(var(--nav-h)+22px)] border-l-2 border-[var(--blue)] pl-4 md:pl-5">
              <Answer
                key={m.content}
                msg={m}
                question={questionFor(i)}
                onOpen={onOpen}
                busy={busy || saving}
                setChecked={checked => check(i, checked)}
                makePlan={i === lastAssistant ? () => send(('Build a learning plan with short, ordered steps for “' + questionFor(i) + '”. Cite each step.').slice(0, 1000), true) : null}
                onMore={i === lastAssistant ? () => send(`Show more results for ${questionFor(i)}: list any remaining items, tips, advice, or resources from my saved reels that were NOT mentioned in your previous answer above.`) : null}
              />
            </div>
          )))}
          {busy && (
            <div className="flex items-center gap-3 text-white/60 pl-4">
              <Loader2 size={16} className="animate-spin" /><span className="rd-mono">reading your reels…</span>
            </div>
          )}
          <div ref={endRef} className="scroll-mb-[calc(var(--tabbar-h)+160px)]" />
        </div>
      </div>

      {/* Composer */}
      <div className="fixed z-40 left-0 right-0 bottom-[calc(var(--tabbar-h)+env(safe-area-inset-bottom))] min-[900px]:bottom-0 bg-gradient-to-t from-[var(--ink)] via-[var(--ink)] to-transparent pt-6 pb-3 md:pb-6">
        {scope && <div className="rd-wrap max-w-[880px] mb-2">
          <div className="flex gap-2 items-center bg-[#141b34] rounded-lg border border-[#475a9b] px-3 py-2 text-sm">
            <span className="truncate flex-1" title={scope.label}><strong className="text-[#a2b5ff] capitalize">{scope.kind} · </strong>{scope.label}</span>
            <button disabled={busy || saving} className="shrink-0 underline font-semibold" onClick={() => { newChat(); setScope(null); }}>Use whole vault</button>
          </div>
        </div>}
        <form onSubmit={submit} className="rd-wrap max-w-[880px] flex gap-2">
          <textarea
            ref={inputRef}
            rows={1}
            className="rd-input rd-input-dark flex-1 resize-none py-[14px] leading-snug max-h-40"
            placeholder={scope ? 'Ask about this selection' : 'Ask anything about your saved reels'}
            aria-label="Ask Dex"
            disabled={saving}
            value={input}
            maxLength={1000}
            onChange={(e) => {
              setInput(e.target.value);
              e.target.style.height = 'auto';
              e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(input); }
            }}
          />
          <button type="submit" className="rd-btn rd-btn-blue !px-0 w-[52px] shrink-0" style={{ minHeight: 52 }} disabled={busy || saving || !input.trim()} aria-label="Send">
            {busy ? <Loader2 size={18} className="animate-spin" /> : <ArrowUp size={20} />}
          </button>
        </form>
      </div>
      <SavedChats
        open={savedOpen}
        onClose={() => setSavedOpen(false)}
        activeId={chatId}
        onLoad={(c) => { dirty.current = false; setScope(c.scope || null); setMessages(c.messages || []); setChatId(c.id); }}
        onDeleted={(id) => { if (id === chatId) setChatId(null); }}
      />
    </section>
  );
}
