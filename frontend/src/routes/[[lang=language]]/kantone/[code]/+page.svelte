<script lang="ts">
  import Map from '$lib/Map.svelte';
  import { canton as texts } from '$lib/copy/canton';
  import { commune } from '$lib/copy/commune';
  import { finance as financeTexts } from '$lib/copy/finance';
  import { docs, start } from '$lib/copy/start';
  import { copy, fmt, href, type Lang } from '$lib/i18n';
  import { type CantonCommuneFinance, type Commune, hasDocuments } from '$lib/types';
  import { page } from '$app/state';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  let { data } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let t = $derived(copy[lang]);
  let k = $derived(texts[lang]);
  let f = $derived(financeTexts[lang]);
  let name = $derived(commune[lang].cantons[data.code]);
  let splitSchool = $derived(data.code === 'ZH' || data.code === 'TG');
  // the canton's communes from the layout's list, by name
  let communes = $derived((data.communes as Commune[]).filter((c) => c.canton === data.code));
  let collected = $derived(communes.filter(hasDocuments).length);

  type SortKey = 'name' | 'tax_rate' | 'result' | 'documents';
  let sortKey = $state<SortKey>('name');
  let sortAsc = $state(true);
  let expanded = $state(false);
  const PREVIEW_ROWS = 10;

  function sortBy(key: SortKey) {
    if (sortKey === key) sortAsc = !sortAsc;
    else {
      sortKey = key;
      sortAsc = key === 'name' || key === 'tax_rate';
    }
  }

  let financeRows = $derived.by(() => {
    const list = [...(data.finances?.communes ?? [])];
    const dir = sortAsc ? 1 : -1;
    const cmpNum = (a: number | null, b: number | null) => {
      if (a === null && b === null) return 0;
      if (a === null) return 1;
      if (b === null) return -1;
      return (a - b) * dir;
    };
    list.sort((a: CantonCommuneFinance, b: CantonCommuneFinance) => {
      if (sortKey === 'name') return a.name.localeCompare(b.name, lang) * dir;
      if (sortKey === 'tax_rate')
        return cmpNum(a.tax_rate, b.tax_rate) || a.name.localeCompare(b.name, lang);
      if (sortKey === 'result')
        return cmpNum(a.result, b.result) || a.name.localeCompare(b.name, lang);
      return (a.documents - b.documents) * dir || a.name.localeCompare(b.name, lang);
    });
    return list;
  });
  let visibleFinanceRows = $derived(expanded ? financeRows : financeRows.slice(0, PREVIEW_ROWS));
  // the francs in the column head, not in every cell
  const francs = (v: number) =>
    `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmt(Math.abs(Math.round(v)), lang)}`;
  const arrow = (key: SortKey) => (sortKey === key ? (sortAsc ? ' ↑' : ' ↓') : '');
  const ariaSort = (key: SortKey) =>
    sortKey === key ? (sortAsc ? 'ascending' : 'descending') : undefined;
  // the year most rows have goes in the column head; a cell names its year only when it differs
  const usualYear = (years: (number | null)[]) => {
    const counts: Record<number, number> = {};
    for (const y of years) if (y !== null) counts[y] = (counts[y] ?? 0) + 1;
    let best: number | null = null;
    for (const [key, n] of Object.entries(counts)) {
      const y = Number(key);
      const top = best === null ? 0 : counts[best];
      if (n > top || (n === top && best !== null && y > best)) best = y;
    }
    return best;
  };
  let taxYear = $derived(usualYear(financeRows.map((r) => r.tax_rate_year)));
  let resultYear = $derived(usualYear(financeRows.map((r) => r.result_year)));
</script>

<svelte:head><title>{k.title.replace('{name}', name)} — Tractanda</title></svelte:head>
<div class="mx-auto max-w-7xl px-4 sm:px-6">
  <nav class="mt-6 text-sm text-muted-foreground" aria-label={commune[lang].path}>
    <ol class="flex flex-wrap items-center gap-x-1.5">
      <li>
        <a
          class="rounded-sm outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
          href={`${href('/', lang)}#gemeinden`}>{t.communes}</a
        >
      </li>
      <li>
        <span aria-hidden="true">/</span>
        <span class="text-foreground" aria-current="page">{name}</span>
      </li>
    </ol>
  </nav>

  <div class="mt-4 grid gap-8 lg:grid-cols-12 lg:gap-10">
    <div class="min-w-0 lg:col-span-8">
      <h1 class="text-3xl font-semibold tracking-tight sm:text-4xl">{name}</h1>
      <p class="canton-count mt-2 text-muted-foreground">
        <strong class="font-medium text-foreground">{fmt(collected, lang)}</strong>
        {t.withDocuments}
      </p>
    </div>
    <div class="lg:col-span-4">
      <div class="mini-map max-w-md lg:max-w-none">
        <Map {communes} compact />
      </div>
    </div>
  </div>

  {#if financeRows.length}
    <section
      id="finanzen"
      class="canton-finances mt-12 scroll-mt-6 border-t border-border pt-8"
      aria-labelledby="finances-title"
    >
      <div class="flex max-w-3xl flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
        <h2 id="finances-title" class="text-xl font-semibold tracking-tight">{k.financesTitle}</h2>
        <span class="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 text-sm"
          ><span class="size-1.5 rounded-full bg-amber-500" aria-hidden="true"
          ></span>{f.status}</span
        >
      </div>
      <p class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <span>{k.financesSummary.replace('{count}', fmt(financeRows.length, lang))}</span>
        {#if data.finances?.tax_rate_median !== null && data.finances?.tax_rate_median !== undefined}
          <span class="font-medium text-foreground"
            >{k.medianTax.replace('{median}', fmt(data.finances.tax_rate_median, lang))}</span
          >
        {/if}
      </p>
      {#if splitSchool}
        <p class="mt-1.5 max-w-3xl text-xs text-muted-foreground">{k.splitSchoolNote}</p>
      {/if}
      <!-- plain rows like the list of communes below, narrow enough to read across -->
      <div class="mt-4 max-w-3xl overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="border-b border-border text-xs text-muted-foreground">
            <tr>
              <th class="px-2 py-2 font-medium" aria-sort={ariaSort('name')}>
                <button type="button" class="hover:text-foreground" onclick={() => sortBy('name')}
                  >{k.colCommune}{arrow('name')}</button
                >
              </th>
              <th class="px-2 py-2 text-right font-medium" aria-sort={ariaSort('tax_rate')}>
                <button
                  type="button"
                  class="hover:text-foreground"
                  onclick={() => sortBy('tax_rate')}
                  >{k.colTax}{taxYear ? ` ${taxYear}` : ''}{arrow('tax_rate')}</button
                >
              </th>
              <th class="px-2 py-2 text-right font-medium" aria-sort={ariaSort('result')}>
                <button type="button" class="hover:text-foreground" onclick={() => sortBy('result')}
                  >{k.colResult}{resultYear ? ` ${resultYear}` : ''} (CHF){arrow('result')}</button
                >
              </th>
              <th
                class="hidden px-2 py-2 text-right font-medium sm:table-cell"
                aria-sort={ariaSort('documents')}
              >
                <button
                  type="button"
                  class="hover:text-foreground"
                  onclick={() => sortBy('documents')}>{k.colDocs}{arrow('documents')}</button
                >
              </th>
            </tr>
          </thead>
          <tbody>
            {#each visibleFinanceRows as row (row.bfs_id)}
              <tr class="border-b border-border hover:bg-zinc-50">
                <td class="px-2 py-2.5">
                  <a
                    class="underline-offset-4 hover:underline"
                    href={href(`/gemeinden/${row.bfs_id}`, lang)}>{row.name}</a
                  >
                </td>
                <td class="px-2 py-2.5 text-right whitespace-nowrap tabular-nums">
                  {#if row.tax_rate !== null}<a
                      class="underline-offset-4 hover:underline"
                      href={href(`/gemeinden/${row.bfs_id}/finanzen`, lang)}
                      >{#if row.tax_rate_year && row.tax_rate_year !== taxYear}<span
                          class="mr-1.5 text-xs text-muted-foreground">{row.tax_rate_year}</span
                        >{/if}{fmt(row.tax_rate, lang)}</a
                    >{:else}<span class="text-muted-foreground">—</span>{/if}
                </td>
                <td class="px-2 py-2.5 text-right whitespace-nowrap tabular-nums">
                  {#if row.result !== null}<a
                      class="underline-offset-4 hover:underline"
                      href={href(`/gemeinden/${row.bfs_id}/finanzen`, lang)}
                      >{#if row.result_year && row.result_year !== resultYear}<span
                          class="mr-1.5 text-xs text-muted-foreground">{row.result_year}</span
                        >{/if}{francs(row.result)}</a
                    >{:else}<span class="text-muted-foreground">—</span>{/if}
                </td>
                <td
                  class="hidden px-2 py-2.5 text-right text-muted-foreground tabular-nums sm:table-cell"
                >
                  {fmt(row.documents, lang)}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if financeRows.length > PREVIEW_ROWS}
        <button
          type="button"
          class="mt-3 text-sm font-medium text-primary underline-offset-4 hover:underline"
          onclick={() => (expanded = !expanded)}
        >
          {expanded ? k.showLess : k.showAll.replace('{count}', fmt(financeRows.length, lang))}
        </button>
      {/if}
    </section>
  {/if}

  <section class="mt-12 border-t border-border pt-8" aria-labelledby="communes-title">
    <h2 id="communes-title" class="text-xl font-semibold tracking-tight">{t.communes}</h2>
    <p class="mt-1 text-sm text-muted-foreground">{k.byName}</p>
    <ul class="communes-list mt-4 gap-x-10 sm:columns-2 lg:columns-3">
      {#each communes as c (c.bfs_id)}<li class="break-inside-avoid border-b border-border">
          <a
            class="commune-row flex items-center justify-between gap-3 rounded-md px-2 py-2.5 text-sm text-foreground outline-none hover:bg-zinc-50 focus-visible:ring-3 focus-visible:ring-ring/50"
            href={href(`/gemeinden/${c.bfs_id}`, lang)}
            ><span class="min-w-0 flex-1 truncate">{c.name}</span><span
              class="shrink-0 text-[13px] text-muted-foreground"
              >{c.documents ? docs(c.documents, lang) : start[lang].noDocuments}</span
            ><ArrowUpRight class="size-3.5 shrink-0 text-zinc-400" aria-hidden="true" /></a
          >
        </li>{/each}
    </ul>
  </section>
</div>
