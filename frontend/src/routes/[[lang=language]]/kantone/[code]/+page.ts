import { apiOptional } from '$lib/api';
import { commune } from '$lib/copy/commune';
import type { CantonFinances } from '$lib/types';
import { error } from '@sveltejs/kit';
export async function load({ params, parent, fetch }) {
  // the code in lower case, as the links write it (server/src/routes/pages.rs answers the same)
  const code = params.code.toUpperCase();
  if (params.code !== params.code.toLowerCase() || !(code in commune.de.cantons))
    error(404, 'Canton not found');
  // the page shows the layout's list of communes: without it there is nothing to show
  const [{ communes }, finances]: [{ communes: unknown[] }, CantonFinances | null] =
    await Promise.all([parent(), apiOptional(fetch, `/cantons/${code}/finances`)]);
  if (!communes.length) error(503, 'archive unavailable');
  return { code, finances };
}
