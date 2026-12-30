import { lazy, Suspense, useCallback, useDeferredValue, useEffect, useRef, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { Toaster } from '@/components/ui/sonner';
import { useVault } from './lib/useVault';
import { useVisits } from './lib/useVisits';
import { Nav, TabBar, VIEWS } from './components/Nav';
import { VaultView } from './components/VaultView';
import { CollectionsView } from './components/CollectionsView';
import { SharedCollection } from './components/ShareCollection';
import AskDex from './components/AskDex';
import { ReelDetail } from './components/ReelDetail';
import { CollectionPicker, PairDialog, PromptDialog } from './components/Dialog';
import { FeedbackDialog } from './components/FeedbackDialog';

const Discover = lazy(() => import('./components/Discover'));
const MonthRecap = lazy(() => import('./components/MonthRecap'));
const AdminView = lazy(() => import('./components/AdminView'));

// --- Hash routes: #/vault, #/collections, #/collections/12, #/ask, plus ?reel=34 for the open reel ---
function parseHash() {
  const raw = window.location.hash.replace(/^#\/?/, '');
  const [path, query = ''] = raw.split('?');
  const parts = path.split('/').filter(Boolean);
  const shareKey = parts[0] === 'shared' && /^rs_[a-zA-Z0-9_-]{43}$/.test(parts[1]) ? parts[1] : null;
  const view = shareKey ? 'shared' : VIEWS.some((v) => v.id === parts[0]) || parts[0] === 'admin' ? parts[0] : 'vault';
  const collectionId = view === 'collections' && parts[1] ? Number(parts[1]) || null : null;
  const reel = Number(new URLSearchParams(query).get('reel')) || null;
  const slide = Number(new URLSearchParams(query).get("slide")) || null;
  const recap = view === 'vault' && parts[1] === 'recap';
  return { view, collectionId, reel, slide, recap, shareKey };
}

const toHash = ({ view, collectionId, reel, slide, recap }) => `#/${view}${recap ? '/recap' : ''}${collectionId ? `/${collectionId}` : ''}${reel ? `?reel=${reel}${slide ? `&slide=${slide}` : ''}` : ''}`;

function useRoute() {
  const [route, setRoute] = useState(parseHash);
  useEffect(() => {
    const onPop = () => setRoute(parseHash());
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);
  const go = useCallback((next, { replace = false, state = null } = {}) => {
    const url = `${window.location.pathname}${window.location.search}${toHash(next)}`;
    if (replace) window.history.replaceState(state, '', url);
    else window.history.pushState(state, '', url);
    setRoute(next);
  }, []);
  return [route, go];
}

const SCOPE_KEY = 'reeldex_chat_scope';
const CHAT_KEY = 'reeldex_chat';
const CHAT_ID_KEY = 'reeldex_chat_id';
const loadChat = () => {
  try { return JSON.parse(sessionStorage.getItem(CHAT_KEY)) || []; } catch { return []; }
};
const loadChatId = () => {
  try { return Number(sessionStorage.getItem(CHAT_ID_KEY)) || null; } catch { return null; }
};

export default function App() {
  const vault = useVault();
  const [route, go] = useRoute();
  const visits = useVisits(vault, route);
  // On a direct link, paint the sheet before mounting hundreds of cached cards.
  const showVault = useDeferredValue(true, !route.reel);
  const [scope, setScope] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem(SCOPE_KEY)) || null; } catch { return null; }
  });
  const [messages, setMessages] = useState(loadChat);
  const [chatId, setChatId] = useState(loadChatId); // set once the open chat is saved
  const [pairOpen, setPairOpen] = useState(false);
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [move, setMove] = useState(null); // { ids, current, single, after }
  const [createFor, setCreateFor] = useState(null);

  useEffect(() => {
    try { sessionStorage.setItem(CHAT_KEY, JSON.stringify(messages.slice(-30))); } catch { /* private mode */ }
  }, [messages]);
  useEffect(() => {
    try {
      if (chatId) sessionStorage.setItem(CHAT_ID_KEY, String(chatId));
      else sessionStorage.removeItem(CHAT_ID_KEY);
    } catch { /* private mode */ }
  }, [chatId]);

  useEffect(() => {
    try { sessionStorage.setItem(SCOPE_KEY, JSON.stringify(scope)); } catch { /* private mode */ }
  }, [scope]);

  const startScoped = next => {
    setMessages([]);
    setChatId(null);
    setScope(next);
    go({ view: 'ask' });
    window.scrollTo(0, 0);
  };

  // Celebrate the moment Instagram gets linked
  const linked = vault.session?.is_instagram_linked;
  const wasLinked = useRef(null);
  const { refreshReels } = vault;
  useEffect(() => {
    if (!vault.ready) return;
    if (linked && wasLinked.current === false) {
      toast.success('Instagram connected. Share a reel to @reeldex.io to try it.');
      refreshReels();
    }
    wasLinked.current = linked;
  }, [vault.ready, linked, refreshReels]);

  const setView = (view) => {
    if (view === route.view && !route.collectionId && !route.reel && !route.recap) { window.scrollTo({ top: 0, behavior: 'smooth' }); return; }
    go({ view, collectionId: null, reel: null });
    window.scrollTo(0, 0);
  };

  const openReel = useCallback((id, slide = null, match = null) => go({ ...parseHash(), reel: id, slide, match }, { state: { reel: true } }), [go]);
  const closeReel = useCallback(() => {
    if (window.history.state?.reel) window.history.back();
    else go({ ...parseHash(), reel: null }, { replace: true });
  }, [go]);

  const openCollection = (id) => {
    go({ view: 'collections', collectionId: id, reel: null });
    window.scrollTo(0, 0);
  };

  const onMove = useCallback((reel) => setMove({ ids: [reel.id], current: reel.collection_id, single: true }), []);
  const onAddToCollection = useCallback((ids, after) => setMove({ ids, current: null, single: false, after }), []);

  const applyMove = async (target, collection) => {
    if (target.single) await vault.moveReel(target.ids[0], collection ? collection.id : null);
    else if (collection) { await vault.addToCollection(target.ids, collection); target.after?.(); }
  };

  return (
    <div className="min-h-screen pb-[calc(var(--tabbar-h)+env(safe-area-inset-bottom))] min-[900px]:pb-0">
      <Nav view={route.view} onView={setView} session={vault.session} onLink={() => setPairOpen(true)} onFeedback={() => setFeedbackOpen(true)} />

      <main>
        {route.shareKey && <SharedCollection key={route.shareKey} shareKey={route.shareKey} vault={vault} onOpen={id => go({ view: 'vault', reel: id }, { state: { reel: true } })} />}
        {route.recap && (
          <Suspense fallback={<div role="status" className="rd-wrap py-12 text-white/70">Loading your month…</div>}>
            <MonthRecap vault={vault} onOpen={openReel} reelOpen={!!route.reel} onBack={() => setView('vault')} />
          </Suspense>
        )}
        {route.view === 'vault' && !route.recap && showVault && (
          <VaultView onRecap={() => { go({ view: 'vault', recap: true }); window.scrollTo(0, 0); }} onAsk={startScoped} vault={vault} visits={visits} reelOpen={!!route.reel} onOpen={openReel} onMove={onMove} onAddToCollection={onAddToCollection} onLink={() => setPairOpen(true)} />
        )}
        {route.view === 'collections' && (
          <CollectionsView onAsk={startScoped} vault={vault} collectionId={route.collectionId} onOpenCollection={openCollection} onOpen={openReel} onMove={onMove} />
        )}
        {route.view === 'discover' && (
          <Suspense fallback={<div role="status" className="rd-wrap py-12">Loading Discover…</div>}>
            <Discover key={vault.session?.user_id} vault={vault} onOpen={openReel}
              onLink={() => setPairOpen(true)} onFeedback={() => setFeedbackOpen(true)}
              onRecap={() => { go({ view: 'vault', recap: true }); window.scrollTo(0, 0); }} />
          </Suspense>
        )}
        {route.view === 'ask' && (
          <AskDex key={JSON.stringify(scope)} scope={scope} setScope={setScope} messages={messages} setMessages={setMessages} chatId={chatId} setChatId={setChatId} onOpen={openReel} reelCount={vault.stats.reels} />
        )}
        {route.view === 'admin' && (
          <Suspense fallback={<div className="rd-wrap py-20"><Loader2 className="animate-spin text-white/60" /></div>}>
            <AdminView />
          </Suspense>
        )}
      </main>

      <TabBar view={route.view} onView={setView} />

      {route.reel && <ReelDetail onOpen={openReel} onAsk={startScoped} key={route.reel} reelId={route.reel} match={route.match} initialSlide={route.slide} vault={vault} onClose={closeReel} onMove={onMove} />}

      <CollectionPicker
        open={!!move}
        onClose={() => setMove(null)}
        collections={vault.collections}
        current={move?.current}
        allowNone={!!move?.single}
        title={move?.single ? 'Move to' : `Add ${move?.ids.length || ''} to`}
        onPick={(c) => applyMove(move, c)}
        onCreate={() => { setCreateFor(move); setMove(null); }}
      />
      <PromptDialog
        open={!!createFor}
        onClose={() => setCreateFor(null)}
        title="New collection"
        label="Name"
        confirmLabel="Create & add"
        onSubmit={async (name) => {
          const c = await vault.createCollection(name);
          await applyMove(createFor, c);
        }}
      />
      <PairDialog
        open={pairOpen}
        onClose={() => setPairOpen(false)}
        generate={vault.generatePairingCode}
        onLinked={vault.refreshSession}
        linked={linked}
      />

      <FeedbackDialog open={feedbackOpen} onClose={() => setFeedbackOpen(false)} page={route.view} />

      <Toaster position="top-center" />
    </div>
  );
}
