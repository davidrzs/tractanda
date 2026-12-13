<script lang="ts">
  import { apiOptional } from './api';
  import { searchCopy } from './copy/search';
  import { marked, originalLink, type Origin } from './documents';
  import { copy, fmt, label, type Lang } from './i18n';
  import type { DocumentPages, PageHit, Section } from './types';
  // A document's best pages in a full-text search: the page with a link to the original there, the
  // types of the sections that hold it, and the snippet with the matched words marked, plus an
  // inline reader that loads the redacted page text on demand.
  let {
    hits,
    matching,
    sha256,
    sections,
    languages,
    lang,
    at,
    from,
    position
  }: {
    hits: PageHit[];
    matching: number;
    sha256: string;
    sections: Section[];
    languages: string[];
    lang: Lang;
    at?: number;
    from?: Origin;
    position?: number;
  } = $props();
  let t = $derived(copy[lang]);
  let s = $derived(searchCopy[lang]);

  type LoadedPage = { open: boolean; loading: boolean; text: string | null; reason: string | null };
  let loaded = $state<Record<number, LoadedPage>>({});
  // the best passage; the others once asked for
  let every = $state(false);
  let shown = $derived(every ? hits : hits.slice(0, 1));

  async function togglePage(pageNum: number) {
    const existing = loaded[pageNum];
    if (existing) {
      loaded = { ...loaded, [pageNum]: { ...existing, open: !existing.open } };
      return;
    }
    loaded = { ...loaded, [pageNum]: { open: true, loading: true, text: null, reason: null } };
    const res: DocumentPages | null = await apiOptional(
      fetch,
      `/documents/${sha256}/pages?from=${pageNum}&to=${pageNum}`
    );
    const entry = res?.pages?.[0];
    loaded = {
      ...loaded,
      [pageNum]: {
        open: true,
        loading: false,
        text: entry?.text ?? null,
        reason: entry?.reason ?? (entry?.text ? null : s.pageUnavailable)
      }
    };
  }

  // the text layer keeps the layout's spaces, empty lines and line breaks: one space, at most one
  // empty line, and a long line (prose the layout wrapped) joined to the next; short ones
  // (headings, table cells) keep their breaks
  const tidy = (text: string) =>
    text
      .replace(/[ \t]+/g, ' ')
      .replace(/ +$/gm, '')
      .replace(/\n{3,}/g, '\n\n')
      .replace(/([^\n]{60,})\n(?=\S)/g, '$1 ')
      .trim();
  const escape = (word: string) => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  // the page with the words the snippet marks marked again
  function markPage(text: string, hit: PageHit) {
    const words = [
      ...new Set(
        marked(hit.snippet, hit.highlights)
          .filter((run) => run.marked)
          .map((run) => run.text.trim())
          .filter((word) => word.length > 1)
      )
    ];
    if (!words.length) return [{ text, marked: false }];
    const pattern = new RegExp(`(${words.map(escape).join('|')})`, 'giu');
    return text.split(pattern).map((part, i) => ({ text: part, marked: i % 2 === 1 }));
  }

  const types = (hit: PageHit) =>
    [...new Set(hit.section_types)].map((type) => label(lang, 'section', type)).join(', ');
  // the colour of the first section that holds the page (DocumentRow sets the family colours)
  const family = (hit: PageHit) =>
    sections.find(
      (sec) =>
        sec.type === hit.section_types[0] && sec.first_page <= hit.page && hit.page <= sec.last_page
    )?.family ?? 'other';
  // the snippet's language, when the document has one
  let textLang = $derived(
    languages.length === 1 && languages[0] !== 'other' ? languages[0] : undefined
  );
</script>

<div class="hits mt-3">
  <p class="hits-count text-xs font-medium text-muted-foreground">
    {matching === 1 ? t.matchingPageOne : t.matchingPages.replace('{n}', fmt(matching, lang))}
  </p>
  <ol class="mt-1.5 space-y-2">
    {#each shown as hit (hit.page)}
      {@const pageState = loaded[hit.page]}
      <li class="hit family-{family(hit)} rounded-lg border border-border bg-white px-3 py-2.5">
        <!-- the page and its section types, and beside them (not in that line) the button that
             reads the page here -->
        <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
          <p class="hit-meta flex flex-wrap items-center gap-x-1.5 text-xs text-muted-foreground">
            <a
              class="font-medium text-foreground underline-offset-4 hover:text-primary hover:underline"
              href={originalLink(hit.original_url, at)}
              data-from={from}
              data-position={position}
              target="_blank"
              rel="nofollow noreferrer"
              title={t.openAt.replace('{n}', fmt(hit.page, lang))}
              >{t.pageAbbr} {fmt(hit.page, lang)} ↗</a
            >{#if hit.section_types.length}{' · '}<span class="inline-flex items-center gap-1.5"
                ><i class="size-2 rounded-full bg-(--family)" aria-hidden="true"></i>{types(
                  hit
                )}</span
              >{/if}
          </p>
          <button
            type="button"
            class="ml-auto rounded-sm text-xs text-muted-foreground underline decoration-border underline-offset-4 hover:text-foreground hover:decoration-foreground"
            aria-expanded={Boolean(pageState?.open)}
            onclick={() => togglePage(hit.page)}>{pageState?.open ? s.hidePage : s.readHere}</button
          >
        </div>
        <!-- the open page takes the snippet's place -->
        {#if pageState?.open && pageState.text}
          <div
            class="page-preview mt-1.5 max-h-96 overflow-y-auto text-sm leading-relaxed whitespace-pre-line text-zinc-700 [overflow-wrap:anywhere]"
            lang={textLang}
          >
            {#each markPage(tidy(pageState.text), hit) as run}{#if run.marked}<mark
                  class="rounded-sm bg-primary/10 font-medium text-foreground">{run.text}</mark
                >{:else}{run.text}{/if}{/each}
          </div>
        {:else}
          <p
            class="snippet mt-1 text-sm leading-relaxed text-zinc-700 [overflow-wrap:anywhere]"
            lang={textLang}
          >
            {#each marked(hit.snippet, hit.highlights) as run}{#if run.marked}<mark
                  class="rounded-sm bg-primary/10 font-medium text-foreground">{run.text}</mark
                >{:else}{run.text}{/if}{/each}
          </p>
          {#if pageState?.open}<p class="mt-1 text-xs text-muted-foreground">
              {pageState.loading ? s.loadingPage : (pageState.reason ?? s.pageUnavailable)}
            </p>{/if}
        {/if}
      </li>
    {/each}
  </ol>
  {#if shown.length < hits.length}<button
      type="button"
      class="more-hits mt-2 rounded-sm text-sm text-muted-foreground underline decoration-border underline-offset-4 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
      onclick={() => (every = true)}>{s.moreHits.replace('{n}', fmt(hits.length - 1, lang))}</button
    >{/if}
</div>
