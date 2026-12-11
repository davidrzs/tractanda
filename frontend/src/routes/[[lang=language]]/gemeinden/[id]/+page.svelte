<script lang="ts">
  import DocumentRow from '$lib/DocumentRow.svelte';
  import Holdings from '$lib/Holdings.svelte';
  import { commune as communeTexts } from '$lib/copy/commune';
  import { finance as financeTexts } from '$lib/copy/finance';
  import { readFilters } from '$lib/documents';
  import { copy, fmt, href, type Lang } from '$lib/i18n';
  import type { FinanceValue } from '$lib/types';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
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
  let latestDocs = $derived(data.latest?.items ?? []);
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
  const toneBorder = (tone: string) =>
    tone === 'negative' || tone === 'alert'
      ? 'border-l-red-600'
      : tone === 'positive'
        ? 'border-l-emerald-600'
        : 'border-l-zinc-400';
</script>

{#if brief && (brief.cards.length || brief.questions.length)}
  <section class="commune-brief mt-8" aria-labelledby="overview-brief">
    <div class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
      <h2 id="overview-brief" class="text-xl font-semibold tracking-tight">{k.briefHeading}</h2>
      <span
        class="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 text-xs text-muted-foreground"
        ><span class="size-1.5 rounded-full bg-amber-500" aria-hidden="true"
        ></span>{k.briefStatus}</span
      >
    </div>

    {#if brief.cards.length}
      <div class="mt-4 grid gap-3 sm:grid-cols-2">
        {#each brief.cards as card (card.sha256 + ':' + card.page + ':' + card.title)}
          <article
            class="flex flex-col gap-1.5 rounded-xl border border-l-[3px] border-border bg-white p-4 {toneBorder(
              card.tone
            )}"
          >
            <span
              class="w-fit rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium text-zinc-700"
              >{card.status}</span
            >
            <p class="mt-0.5 text-xl font-semibold tracking-tight tabular-nums">{card.metric}</p>
            <h3 class="text-sm font-semibold text-foreground">{card.title}</h3>
            <p class="flex-1 text-sm leading-relaxed text-zinc-600">{card.text}</p>
            <a
              class="mt-1 w-fit text-xs text-muted-foreground underline decoration-zinc-300 underline-offset-4 hover:text-foreground hover:decoration-foreground"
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
      <div class="mt-6">
        <h3 class="text-sm font-semibold tracking-tight text-muted-foreground">
          {k.briefQuestions}
        </h3>
        <div class="mt-2.5 space-y-2">
          {#each brief.questions as item (item.question)}
            <details class="group rounded-xl border border-border bg-white px-4 py-3">
              <summary
                class="cursor-pointer list-none font-medium text-foreground outline-none select-none focus-visible:underline"
              >
                <span class="flex items-center justify-between gap-3">
                  <span>{item.question}</span>
                  <span
                    class="text-xs text-muted-foreground transition-transform group-open:rotate-180"
                    aria-hidden="true">▾</span
                  >
                </span>
              </summary>
              <p class="mt-2 text-sm leading-relaxed text-zinc-700">{item.answer}</p>
              <div class="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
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
            </details>
          {/each}
        </div>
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
        </div>{/if}
    </div>
    <a
      class="mt-4 inline-block text-sm font-medium text-primary underline-offset-4 hover:underline"
      href={`${base}/finanzen`}>{f.overviewLink}</a
    >
  </section>
{/if}
