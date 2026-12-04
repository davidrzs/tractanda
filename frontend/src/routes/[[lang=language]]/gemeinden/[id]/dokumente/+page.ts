import { api, apiOptional } from '$lib/api';
import { documentQuery, readFilters } from '$lib/documents';
import type { DocumentPage, Facet } from '$lib/types';
// The commune's documents; the selectors' state is the URL query (documents.ts).
export async function load({ params, url, fetch, parent }) {
  const filters = readFilters(url);
  const query = String(documentQuery(filters, params.id));
  const [{ commune }, results]: [Awaited<ReturnType<typeof parent>>, DocumentPage] =
    await Promise.all([parent(), api(fetch, `/documents?${query}`)]);
  // A server without pages per family: the chart shows the documents per year, the year facet of
  // the commune's list without filters (a facet leaves out only its own filter).
  let years: Facet[] | null = null;
  if (commune.holdings.length && commune.holdings.some((h) => h.pages === undefined)) {
    const plain =
      !filters.q && !filters.section && !filters.family && !filters.first_family && !filters.body;
    const unfiltered: DocumentPage | null = plain
      ? results
      : await apiOptional(fetch, `/documents?commune=${params.id}&limit=0`);
    years = unfiltered?.facets.years ?? null;
  }
  return { results, filters, query, years };
}
