<script lang="ts">
  import Holdings from '$lib/Holdings.svelte';
  import { finance as financeTexts } from '$lib/copy/finance';
  import { readFilters } from '$lib/documents';
  import { copy, fmt, href, type Lang } from '$lib/i18n';
  import type { FinanceValue } from '$lib/types';
  import { page } from '$app/state';
  // The overview: the documents per year (a year opens the filtered list) and, where the finance
  // extraction has them, the latest result and tax rate.
  let { data } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let f = $derived(financeTexts[lang]);
  let c = $derived(data.commune);
  let base = $derived(href(`/gemeinden/${c.bfs_id}`, lang));
  const latest = (key: string, kind?: string) =>
    (data.finances?.values ?? [])
      .filter((v) => v.key === key && (!kind || v.kind === kind))
      .reduce<FinanceValue | null>((a, v) => (!a || v.year > a.year ? v : a), null);
  let result = $derived(latest('result', 'accounts'));
  let tax = $derived(latest('tax_rate'));
  const francs = (v: FinanceValue) =>
    `${v.value > 0 ? '+' : v.value < 0 ? '−' : ''}${fmt(Math.abs(Math.round(v.value)), lang)} CHF`;
</script>

{#if c.holdings?.length}<Holdings
    holdings={c.holdings}
    years={null}
    filters={readFilters(page.url)}
    {lang}
    list="documents-title"
    to={`${base}/dokumente`}
  />{:else if c.documents === 0 && !result && !tax}<div class="empty-state mt-8 py-10">
    <h2 class="text-base font-medium">{copy[lang].accessEmpty}</h2>
  </div>{/if}

{#if result || tax}
  <section class="mt-12 border-t border-border pt-8" aria-labelledby="overview-finances">
    <div class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <h2 id="overview-finances" class="text-xl font-semibold tracking-tight">{f.overview}</h2>
      <span class="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 text-sm"
        ><span class="size-1.5 rounded-full bg-amber-500" aria-hidden="true"></span>{f.status}</span
      >
    </div>
    <div class="mt-4 grid max-w-3xl gap-4 sm:grid-cols-2">
      {#if result}<div class="rounded-xl border border-border bg-white p-4">
          <p class="text-sm text-muted-foreground">
            {f.overviewResult.replace('{year}', String(result.year))}
          </p>
          <p class="mt-1 text-2xl font-semibold tracking-tight tabular-nums">{francs(result)}</p>
        </div>{/if}
      {#if tax}<div class="rounded-xl border border-border bg-white p-4">
          <p class="text-sm text-muted-foreground">
            {f.overviewTax.replace('{year}', String(tax.year))}
          </p>
          <p class="mt-1 text-2xl font-semibold tracking-tight tabular-nums">
            {fmt(tax.value, lang)}
          </p>
        </div>{/if}
    </div>
    <a
      class="mt-4 inline-block text-sm font-medium text-primary underline-offset-4 hover:underline"
      href={`${base}/finanzen`}>{f.overviewLink}</a
    >
  </section>
{/if}
