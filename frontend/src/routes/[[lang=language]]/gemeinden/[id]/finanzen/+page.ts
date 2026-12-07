import { api } from '$lib/api';
import type { Finances } from '$lib/types';
import { redirect } from '@sveltejs/kit';
// The commune's financial figures (FinanceTables.svelte).
export async function load({ params, fetch, parent, url }) {
  const overview = url.pathname.replace(/\/finanzen\/?$/, '');
  const { commune } = await parent();
  if (!commune.finance_figures) redirect(307, overview);
  const finances: Finances = await api(fetch, `/communes/${params.id}/finances?view=tab`);
  if (!finances.values.length) redirect(307, overview);
  return { finances };
}
