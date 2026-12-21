// What people do on the site, as the steps of a visit (server/src/usage.rs, `POST /api/beacon`):
// the pages viewed, the searches submitted, the originals opened, and when the tab is left. A visit
// is an id drawn at random when the site loads and kept in this module's memory only: no cookie, no
// storage, a new one with every load. Steps carry fixed values only: the page's route template and
// commune, a search's kind, number of results and the names of its filters, never its words or a
// document. Nothing is sent from a browser that asks not to be tracked.
import { FILTERS, PAGE_SIZE, type Filters } from './documents';
import { canonicalPath } from './i18n';

type Fields = Record<string, string | number | string[] | undefined>;
type PageState = {
  route: { id: string | null };
  params: Record<string, string>;
  data: Record<string, unknown>;
};

// the server stores no more steps of one visit
const MAX_STEPS = 300;

let session = '';
let seq = 0;
let started = 0;
let lastPath = '';
let lastSearch = '';
// the page and commune of the last navigation, for the originals opened there
let lastPage: string | undefined;
let lastCommune: number | undefined;

function optedOut() {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  return nav.doNotTrack === '1' || nav.globalPrivacyControl === true;
}

function randomId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

function send(kind: string, fields: Fields = {}) {
  if (!session || seq >= MAX_STEPS) return;
  const ms = Math.round(performance.now() - started);
  const body = JSON.stringify({ session, seq: seq++, ms, kind, ...fields });
  try {
    navigator.sendBeacon('/api/beacon', body);
  } catch {
    // a step that cannot be sent is left out
  }
}

// The route template of a page, without the language: `/gemeinden/{id}/finanzen`.
export function template(routeId: string | null) {
  if (!routeId) return undefined;
  const path = routeId.replace(/^\/\[\[lang=language\]\]/, '').replace(/\[(\w+)\]/g, '{$1}');
  return canonicalPath(path || '/');
}

// Where the visitor is: the page, and its commune or canton.
function place(state: PageState): Fields {
  const id = Number(state.params.id);
  return {
    page: template(state.route.id),
    commune: Number.isInteger(id) && id > 0 ? id : undefined,
    canton: state.params.code
  };
}

// Start the visit, once the site has loaded in the browser.
export function startVisit() {
  if (session || optedOut()) return;
  session = randomId();
  started = performance.now();
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') send('hide');
  });
  // an original opened, by any button that opens a link
  const opened = (event: MouseEvent) => {
    if (event.type === 'auxclick' && event.button !== 1) return;
    const link = (event.target as Element | null)?.closest?.('a');
    if (!link?.getAttribute('href')?.includes('/original/')) return;
    const position = Number(link.dataset.position);
    send('open', {
      page: lastPage,
      commune: lastCommune,
      from: link.dataset.from ?? 'list',
      position: Number.isInteger(position) && position > 0 ? position : undefined
    });
  };
  document.addEventListener('click', opened, true);
  document.addEventListener('auxclick', opened, true);
}

// After each navigation: a page viewed, and a search when the list's words or filters changed.
export function viewed(state: PageState, url: URL) {
  if (!session) return;
  // the page the visit began on: a list already filtered there came with the link, not from a search
  const landing = seq === 0;
  const here = place(state);
  lastPage = here.page as string | undefined;
  lastCommune = here.commune as number | undefined;
  if (url.pathname !== lastPath) {
    let referrer: string | undefined;
    if (landing && document.referrer) {
      try {
        const host = new URL(document.referrer).hostname;
        if (host && host !== location.hostname) referrer = host;
      } catch {
        // no linking site
      }
    }
    send('view', {
      ...here,
      ...(landing
        ? {
            referrer,
            lang: state.params.lang || 'de',
            device: matchMedia('(max-width: 767px)').matches ? 'mobile' : 'desktop'
          }
        : {})
    });
    lastPath = url.pathname;
  }
  // the document lists (search page, a commune's documents) load their filters into the page data
  const filters = state.data.filters as Filters | undefined;
  const results = state.data.results as { total?: number } | undefined;
  if (!filters || typeof results?.total !== 'number') return;
  const set = FILTERS.filter((key) => key !== 'q' && filters[key]);
  const signature = `${url.pathname}?${state.data.query ?? ''}`;
  if (landing || (!filters.q && !set.length)) {
    lastSearch = signature;
    return;
  }
  if (signature === lastSearch) return;
  lastSearch = signature;
  send('search', {
    ...here,
    mode: state.data.endpoint === '/api/pages' ? 'text' : 'titles',
    hits: results.total,
    filters: set,
    results_page: Math.floor(filters.offset / PAGE_SIZE) + 1
  });
}
