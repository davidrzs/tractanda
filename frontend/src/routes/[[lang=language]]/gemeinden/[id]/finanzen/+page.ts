import { api } from '$lib/api';
import type { Finances } from '$lib/types';
// The commune's financial figures (FinanceTables.svelte).
export async function load({ params, fetch }) {
  const finances: Finances = await api(fetch, `/communes/${params.id}/finances`);
  return { finances };
}
