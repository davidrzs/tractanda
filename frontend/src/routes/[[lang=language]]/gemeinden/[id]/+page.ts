import { apiOptional } from '$lib/api';
import type { CantonFinances, DocumentPage, Finances } from '$lib/types';
import { redirect } from '@sveltejs/kit';
// The overview. The commune page used to be the document list, its filters in the query: an old
// link with a query goes to the list, which now has its own address.
export async function load({ params, url, parent, fetch }) {
  if (url.search) redirect(308, `${url.pathname.replace(/\/$/, '')}/dokumente${url.search}`);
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
