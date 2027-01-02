<script lang="ts">
  import DocumentList from '$lib/DocumentList.svelte';
  import AskAnswer from '$lib/AskAnswer.svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { copy, href, type Lang } from '$lib/i18n';
  import { searchCopy } from '$lib/copy/search';
  import { askCopy } from '$lib/copy/ask';
  import { answerFor, offer, type Answer } from '$lib/answer.svelte';
  import { isQuestion } from '$lib/ask';
  import { communesNamed } from '$lib/commune-names';
  import { docs } from '$lib/copy/start';
  let { data } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let t = $derived(copy[lang]);
  let tips = $derived(searchCopy[lang].tips);

  // The answer above the list: one per question and language, asked once in this visit
  // (answer.svelte.ts), so filters and the next page do not ask again. It starts by itself after
  // a search on this site's own pages that is a question or finds nothing; for keywords, whose list
  // it would push down, and on a page opened from outside there is a button (answer.svelte.ts).
  let answer = $state<Answer | null>(null);
  let question = $derived(data.filters.q.trim());
  let commune = $derived(
    /^\d+$/.test(data.filters.commune) ? Number(data.filters.commune) : undefined
  );
  // the words are a commune's name: its page is likely what the visitor wants, so do not
  // auto-run the chatbot even when full-text search finds nothing
  let named = $derived(data.filters.commune ? [] : communesNamed(data.communes, question));
  let askable = $derived(question.length >= 3 && question.length <= 500);
  $effect(() => {
    answer = !askable
      ? null
      : page.state.ask && !named.length && (isQuestion(question) || data.results.total === 0)
        ? answerFor(question, lang, commune)
        : offer(question, lang, commune);
  });
  function ask() {
    if (askable) answer = answerFor(question, lang, commune);
  }
  // When the visitor's words find nothing (a whole question usually does not), the list shows the
  // first full-text search the answer made, with a link back to the exact words.
  $effect(() => {
    const search = answer?.search;
    const { filters, results, notice } = data;
    if (!search || typeof search.q !== 'string' || filters.terms || filters.exact) return;
    if (results.total > 0 && notice !== 'invalid') return;
    const query = new URLSearchParams(page.url.searchParams);
    query.set('terms', search.q);
    for (const key of ['canton', 'commune', 'year'] as const) {
      const value = search[key];
      if ((typeof value === 'string' || typeof value === 'number') && !query.get(key))
        query.set(key, String(value));
    }
    query.delete('offset');
    goto(`?${query}`, { replaceState: true, noScroll: true, keepFocus: true, state: page.state });
  });
</script>

<svelte:head
  ><title>{data.filters.q ? `${data.filters.q} — ` : ''}{t.search} — Tractanda</title></svelte:head
>
<section class="search-page mx-auto max-w-7xl px-4 pt-8 sm:px-6">
  <h1 class="sr-only">{t.search}</h1>
  <DocumentList
    results={data.results}
    filters={data.filters}
    query={data.query}
    endpoint={data.endpoint}
    {lang}
    communes={data.communes}
    placeholder={t.textSearch}
    button={t.searchButton}
    empty={data.notice === 'invalid' ? t.textInvalid : undefined}
  >
    {#snippet help()}
      {#if data.notice && !data.filters.terms}<p
          class="search-notice rounded-md bg-muted px-3 py-2 text-sm font-medium text-foreground"
          role="status"
        >
          {data.notice === 'invalid' ? t.textInvalidWhy : t.textUnavailable}
        </p>{/if}
      <!-- one line until opened: the results start right under the field -->
      <details class="search-tips">
        <summary class="w-fit cursor-pointer select-none hover:text-foreground">{tips}</summary>
        <div class="mt-1 space-y-1">
          <p>{t.textHelp}</p>
          <p>{t.textScope}</p>
          <p>
            {askCopy[lang].notice}
            <a
              class="underline decoration-zinc-300 underline-offset-4 hover:text-foreground"
              href={href('/datenschutz', lang)}>{askCopy[lang].privacy}</a
            >
          </p>
        </div>
      </details>
    {/snippet}
    {#snippet above()}
      {#if named.length}<ul class="named-communes mt-4 flex flex-wrap gap-2 text-sm">
          {#each named as c (c.bfs_id)}<li>
              <a
                class="inline-flex min-h-10 items-center gap-2 rounded-lg border border-primary/30 bg-white px-3.5 shadow-xs outline-none hover:border-primary/60 hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50"
                href={href(`/gemeinden/${c.bfs_id}`, lang)}
                ><span class="text-muted-foreground">{searchCopy[lang].toCommune}</span>
                <span class="font-semibold text-foreground">{c.name} {c.canton}</span
                >{#if c.documents}
                  <span class="text-muted-foreground">{docs(c.documents, lang)}</span>{/if}
                <span class="text-primary" aria-hidden="true">→</span></a
              >
            </li>{/each}
        </ul>{/if}
      {#if answer}<AskAnswer {answer} {lang} onask={ask} />{/if}
    {/snippet}
  </DocumentList>
</section>
