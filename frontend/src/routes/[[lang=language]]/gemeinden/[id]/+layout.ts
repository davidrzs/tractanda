import { api } from '$lib/api';
import type { CommuneDetail } from '$lib/types';
import { error } from '@sveltejs/kit';
// The commune, for its head and tabs (+layout.svelte); each tab loads what it shows.
export async function load({ params, fetch }) {
  if (!/^\d+$/.test(params.id)) error(404, 'Commune not found');
  const commune: CommuneDetail = await api(fetch, `/communes/${params.id}`);
  return { commune };
}
