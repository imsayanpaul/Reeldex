function locationLabel(match) {
  if (match.slide) return 'Slide ' + match.slide;
  if (match.start != null) return Math.floor(match.start / 60) + ':' + String(Math.floor(match.start % 60)).padStart(2, '0');
  return match.field === 'collection_name' ? 'Collection' : match.field;
}

export function Highlight({ text, terms = [] }) {
  if (!terms.length) return text;
  const pattern = terms.filter(Boolean).map(w => w.replace(/[.*+?^$\x7b\x7d()|[\]\\]/g, '\\$&')).join('|');
  if (!pattern) return text;
  return String(text).split(new RegExp('(' + pattern + ')', 'ig')).map((part, i) =>
    i % 2 ? <mark key={i} className="bg-[#f9e881] text-black rounded-sm">{part}</mark> : part);
}

export function Passage({ match }) {
  return (
    <span className="block mt-2 text-[14px] leading-snug [overflow-wrap:anywhere]">
      <span className="rd-label mr-2 opacity-75">{locationLabel(match)}</span>
      <Highlight text={match.text} terms={match.terms} />
    </span>
  );
}
