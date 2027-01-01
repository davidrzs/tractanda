<script lang="ts">
  import DocumentRow from '$lib/DocumentRow.svelte';
  import Holdings from '$lib/Holdings.svelte';
  import { commune as communeTexts } from '$lib/copy/commune';
  import { finance as financeTexts } from '$lib/copy/finance';
  import { docs } from '$lib/copy/start';
  import { newestOf, readFilters } from '$lib/documents';
  import { copy, fmt, href, type Lang } from '$lib/i18n';
  import type { Commune, FinanceValue } from '$lib/types';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import ArrowUpRight from '@lucide/svelte/icons/arrow-up-right';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  // The overview: machine-written decision cards & questions (when available), the latest
  // documents, the documents per year (a year opens the filtered list) and, where the finance
  // extraction has them, the latest result and tax rate.
  let { data } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let k = $derived(communeTexts[lang]);
  let f = $derived(financeTexts[lang]);
  let c = $derived(data.commune);
  let base = $derived(href(`/gemeinden/${c.bfs_id}`, lang));
  let brief = $derived(c.brief);
  let latestDocs = $derived(newestOf(data.latest?.items ?? [], 5));
  const latest = (key: string, kind?: string) =>
    (data.finances?.values ?? [])
      .filter((v) => v.key === key && (!kind || v.kind === kind))
      .reduce<FinanceValue | null>((a, v) => (!a || v.year > a.year ? v : a), null);
  let result = $derived(latest('result', 'accounts'));
  let tax = $derived(latest('tax_rate'));
  const francs = (v: FinanceValue) =>
    `${v.value > 0 ? '+' : v.value < 0 ? '−' : ''}${fmt(Math.abs(Math.round(v.value)), lang)} CHF`;
  const sourceHref = (sha256: string, pageNum: number) =>
    `/original/${sha256}?commune=${c.bfs_id}&page=${pageNum}`;
  const askHref = (question: string) =>
    `${href('/suche', lang)}?${new URLSearchParams({ q: question, commune: String(c.bfs_id) })}`;
  function askFurther(e: MouseEvent, question: string) {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    goto(askHref(question), { state: { ask: true } });
  }
  // the model writes a hyphen for minus ("-1.4 Mio. CHF"): show a minus sign
  const minus = (metric: string) => metric.replace(/(^|\s)-\s?(?=\d)/g, '$1−');

  // Canton tax-rate comparison (median + rank) when the server supplies a canton median
  // (omitted for ZH/TG with separate school municipalities) and at least 3 communes have rates.
  let taxCompare = $derived.by(() => {
    const cf = data.cantonFinances;
    if (!tax || !cf || cf.tax_rate_median === null) return null;
    if (tax.value <= 0 || tax.value >= 1900) return null;
    const rates = cf.communes
      .filter((item) => item.tax_rate !== null)
      .sort((a, b) => (a.tax_rate ?? 0) - (b.tax_rate ?? 0));
    if (rates.length < 3) return null;
    const idx = rates.findIndex((item) => item.bfs_id === c.bfs_id);
    if (idx < 0) return null;
    return {
      median: cf.tax_rate_median,
      rank: idx + 1,
      total: rates.length
    };
  });

  // Up to 6 nearby municipalities with documents (using the root layout's coordinates).
  const kmBetween = (lat1: number, lon1: number, lat2: number, lon2: number) => {
    const toRad = (deg: number) => (deg * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  };
  let neighbours = $derived.by(() => {
    const all = (data.communes as Commune[] | undefined) ?? [];
    if (!all.length) return [];
    if (c.lat !== null && c.lon !== null) {
      return all
        .filter(
          (other) =>
            other.bfs_id !== c.bfs_id &&
            other.documents > 0 &&
            other.lat !== null &&
            other.lon !== null
        )
        .map((other) => ({
          commune: other,
          km: Math.max(1, Math.round(kmBetween(c.lat!, c.lon!, other.lat!, other.lon!)))
        }))
        .sort((a, b) => a.km - b.km || b.commune.documents - a.commune.documents)
        .slice(0, 6);
    }
    return all
      .filter(
        (other) => other.bfs_id !== c.bfs_id && other.canton === c.canton && other.documents > 0
      )
      .sort((a, b) => b.documents - a.documents)
      .slice(0, 6)
      .map((other) => ({ commune: other, km: null as number | null }));
  });
</script>

{#if brief && (brief.cards.length || brief.questions.length)}
  <section
    class="commune-brief mt-8"
    aria-labelledby="overview-brief"
    lang={brief.language !== lang ? brief.language : undefined}
  >
    <div class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
      <h2 id="overview-brief" class="text-xl font-semibold tracking-tight">{k.briefHeading}</h2>
      <span class="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 text-sm"
        ><span class="size-1.5 rounded-full bg-amber-500" aria-hidden="true"
        ></span>{k.briefStatus}</span
      >
    </div>

    <!-- a list like the rest of the page, not cards: what it is, the title with its figure, the
         text and the page it comes from -->
    {#if brief.cards.length}
      <div class="mt-4 grid gap-x-10 border-b border-border sm:grid-cols-2">
        {#each brief.cards as card (card.sha256 + ':' + card.page + ':' + card.title)}
          <article class="border-t border-border py-4">
            <p class="text-xs text-muted-foreground">{card.status}</p>
            <div class="mt-1 flex flex-wrap items-baseline justify-between gap-x-4">
              <h3 class="font-medium text-foreground">{card.title}</h3>
              <p class="font-semibold whitespace-nowrap text-foreground tabular-nums">
                {minus(card.metric)}
              </p>
            </div>
            <p class="mt-1 text-sm leading-relaxed text-zinc-600">{card.text}</p>
            <a
              class="mt-2 inline-block text-xs text-muted-foreground underline decoration-zinc-300 underline-offset-4 hover:text-foreground hover:decoration-foreground"
              href={sourceHref(card.sha256, card.page)}
              target="_blank"
              rel="nofollow noreferrer"
              data-from="list">{card.citation_label} ↗</a
            >
          </article>
        {/each}
      </div>
    {/if}

    {#if brief.questions.length}
      <h3 class="mt-8 font-semibold tracking-tight">{k.briefQuestions}</h3>
      <div class="mt-2 divide-y divide-border border-y border-border">
        {#each brief.questions as item (item.question)}
          <details class="group">
            <summary
              class="flex cursor-pointer list-none items-center justify-between gap-4 py-3 font-medium text-foreground outline-none select-none focus-visible:underline [&::-webkit-details-marker]:hidden"
            >
              <span>{item.question}</span>
              <ChevronDown
                class="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
                aria-hidden="true"
              />
            </summary>
            <div class="max-w-3xl pb-4">
              <p class="text-sm leading-relaxed text-zinc-700">{item.answer}</p>
              <div class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
                <a
                  class="text-muted-foreground underline decoration-zinc-300 underline-offset-4 hover:text-foreground hover:decoration-foreground"
                  href={sourceHref(item.sha256, item.page)}
                  target="_blank"
                  rel="nofollow noreferrer"
                  data-from="list">{item.citation_label} ↗</a
                >
                <a
                  class="font-medium text-primary underline-offset-4 hover:underline"
                  href={askHref(item.question)}
                  onclick={(e) => askFurther(e, item.question)}>{k.briefAskMore} →</a
                >
              </div>
            </div>
          </details>
        {/each}
      </div>
    {/if}
  </section>
{/if}

{#if latestDocs.length}
  <section class="latest-documents mt-10" aria-labelledby="overview-latest">
    <div class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <h2 id="overview-latest" class="text-xl font-semibold tracking-tight">{k.latestDocuments}</h2>
      <a
        class="text-sm font-medium text-primary underline-offset-4 hover:underline"
        href={`${base}/dokumente`}>{k.allDocuments.replace('{count}', fmt(c.documents, lang))} →</a
      >
    </div>
    <div class="mt-4 border-t border-border">
      {#each latestDocs as doc (doc.sha256)}<DocumentRow
          {doc}
          {lang}
          commune={c.bfs_id}
          from="list"
        />{/each}
    </div>
  </section>
{/if}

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
          {#if taxCompare}
            <p class="mt-1.5 text-xs text-muted-foreground">
              {k.cantonMedian
                .replace('{canton}', c.canton)
                .replace('{median}', fmt(taxCompare.median, lang))
                .replace('{rank}', fmt(taxCompare.rank, lang))
                .replace('{total}', fmt(taxCompare.total, lang))}
            </p>
          {/if}
        </div>{/if}
    </div>
    <div class="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2">
      <a
        class="inline-block text-sm font-medium text-primary underline-offset-4 hover:underline"
        href={`${base}/finanzen`}>{f.overviewLink}</a
      >
      {#if data.cantonFinances?.communes?.length && k.cantons[c.canton]}
        <a
          class="inline-block text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
          href={`${href(`/kantone/${c.canton.toLowerCase()}`, lang)}#finanzen`}
          >{k.compareCanton.replace('{canton}', k.cantons[c.canton])} →</a
        >
      {/if}
    </div>
  </section>
{/if}

{#if neighbours.length}
  <section
    class="commune-neighbours mt-12 border-t border-border pt-8"
    aria-labelledby="overview-neighbours"
  >
    <h2 id="overview-neighbours" class="text-xl font-semibold tracking-tight">{k.neighbours}</h2>
    <p class="mt-1 text-sm text-muted-foreground">{k.neighboursLead}</p>
    <!-- rows as in the canton page's list of communes, nearest first; the canton only when it is
         another one -->
    <ul class="mt-4 grid gap-x-10 sm:grid-cols-2 lg:grid-cols-3">
      {#each neighbours as { commune: n, km } (n.bfs_id)}<li class="border-b border-border">
          <a
            class="flex items-center justify-between gap-3 rounded-md px-2 py-2.5 text-sm text-foreground outline-none hover:bg-zinc-50 focus-visible:ring-3 focus-visible:ring-ring/50"
            href={href(`/gemeinden/${n.bfs_id}`, lang)}
            ><span class="min-w-0 flex-1 truncate"
              >{n.name}{#if n.canton !== c.canton}{' '}<span class="text-muted-foreground"
                  >{n.canton}</span
                >{/if}</span
            ><span class="shrink-0 text-[13px] text-muted-foreground"
              >{docs(n.documents, lang)}{#if km !== null}{' · '}{k.kmAway.replace(
                  '{km}',
                  fmt(km, lang)
                )}{/if}</span
            ><ArrowUpRight class="size-3.5 shrink-0 text-zinc-400" aria-hidden="true" /></a
          >
        </li>{/each}
    </ul>
  </section>
{/if}
