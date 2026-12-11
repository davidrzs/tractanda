import { apiOptional } from '$lib/api';
import type { DocumentPage, Finances } from '$lib/types';
import { redirect } from '@sveltejs/kit';
// The overview. The commune page used to be the document list, its filters in the query: an old
// link with a query goes to the list, which now has its own address.
export async function load({ params, url, parent, fetch }) {
  if (url.search) redirect(308, `${url.pathname.replace(/\/$/, '')}/dokumente${url.search}`);
  const { commune } = await parent();
  const [finances, latest]: [Finances | null, DocumentPage | null] = await Promise.all([
    commune.finance_figures
      ? apiOptional(fetch, `/communes/${params.id}/finances`)
      : Promise.resolve(null),
    commune.documents > 0
      ? apiOptional(fetch, `/documents?commune=${params.id}&limit=5`)
      : Promise.resolve(null)
  ]);
  return { finances, latest };
}
