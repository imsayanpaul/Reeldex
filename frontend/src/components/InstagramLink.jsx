import { ExternalLink, Link2 } from 'lucide-react';
import { isInstagramUrl, openInstagramUrl } from '../lib/format';

export function LinkSavedBadge() {
  return <span className="rd-pill rd-pill-saved"><Link2 size={15} aria-hidden="true" />Link saved</span>;
}

export function InstagramLink({ url, compact = false, toolbar = false, light = false }) {
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" aria-label="Watch on Instagram"
      className={`rd-btn ${light ? 'rd-btn-ink' : 'rd-btn-white'} ${compact || toolbar ? 'rd-btn-sm' : ''}`}
      onClick={e => {
        e.stopPropagation();
        if (isInstagramUrl(url)) openInstagramUrl(url, e);
      }}>
      <ExternalLink size={15} aria-hidden="true" />
      {compact ? 'Instagram' : toolbar ? <><span className="max-sm:hidden">Watch on</span> Instagram</> : 'Watch on Instagram'}
    </a>
  );
}
