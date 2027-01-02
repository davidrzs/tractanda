import { apiOptional } from '$lib/api';
import type { CantonFinances, DocumentPage, Finances } from '$lib/types';
import { redirect } from '@sveltejs/kit';
// The overview. The commune page used to be the document list, its filters in the query: an old
// link with document-list filters goes to the list, while tracking params (?utm_source=...) stay
// on the overview.
const DOC_FILTERS = ['q', 'section', 'family', 'first_family', 'body', 'year', 'offset'];

export async function load({ params, url, parent, fetch }) {
  if (DOC_FILTERS.some((key) => url.searchParams.has(key))) {
    redirect(308, `${url.pathname.replace(/\/$/, '')}/dokumente${url.search}`);
  }
  const { commune } = await parent();
  const [finances, cantonFinances, latest]: [
    Finances | null,
    CantonFinances | null,
    DocumentPage | null
  ] = await Promise.all([
    commune.finance_figures
      ? apiOptional(fetch, `/communes/${params.id}/finances`)
      : Promise.resolve(null),
    commune.finance_figures
      ? apiOptional(fetch, `/cantons/${commune.canton}/finances`)
      : Promise.resolve(null),
    commune.documents > 0
      ? // more than the five shown: some are left out (documents.ts `newestOf`)
        apiOptional(fetch, `/documents?commune=${params.id}&limit=20`)
      : Promise.resolve(null)
  ]);
  return { finances, cantonFinances, latest };
}
