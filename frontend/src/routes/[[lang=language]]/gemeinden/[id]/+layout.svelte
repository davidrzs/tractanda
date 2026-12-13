<script lang="ts">
  import AccessNotice from '$lib/AccessNotice.svelte';
  import Map from '$lib/Map.svelte';
  import { Button } from '$lib/components/ui/button';
  import { Input } from '$lib/components/ui/input';
  import { askCopy } from '$lib/copy/ask';
  import { commune as texts, count } from '$lib/copy/commune';
  import { copy, href, label, when, type Lang } from '$lib/i18n';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import Rss from '@lucide/svelte/icons/rss';
  import Search from '@lucide/svelte/icons/search';
  import { MediaQuery } from 'svelte/reactivity';
  let { data, children } = $props();
  // the map stands beside the head; on narrower screens it would push the content down and is left out
  const wide = new MediaQuery('min-width: 1024px');
  let lang = $derived((page.params.lang || 'de') as Lang);
  let t = $derived(copy[lang]);
  let k = $derived(texts[lang]);
  let c = $derived(data.commune);
  let register = $derived(c.register);
  let website = $derived(c.website ?? register?.website ?? null);
  const domain = (url: string) => url.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '');
  const status = (s: string) => (k.status as Record<string, string>)[s] ?? s;
  // the register's status as a quiet dot: collected, refused, or anything else
  const dot = (s: string) =>
    s === 'configured'
      ? 'bg-emerald-600'
      : s.startsWith('blocked')
        ? 'bg-amber-500'
        : 'bg-zinc-400';
  // Only surface robots.txt restrictions on populated communes; transient crawler errors
  // (technical_error, rate_limited, robots_unavailable) are shown only when the commune has no
  // documents yet so a single network hiccup does not put a warning banner above a full archive.
  let visibleAccess = $derived(
    (c.access || []).filter(
      (a) => a.status === 'restricted' || Boolean(a.restricted_at) || !c.documents
    )
  );
  // One status line. What the crawler saw last outranks the register's entry, so the line never
  // says "collected" above a notice that collecting fails; a configured commune without documents
  // says so.
  let line = $derived.by(() => {
    const live = visibleAccess.filter((a) => !a.stale);
    const seen = live[0]?.checked_at;
    if (live.some((a) => a.status === 'restricted'))
      return { label: t.accessRestricted, dot: 'bg-amber-500', date: seen };
    if (live.length) return { label: k.disturbed, dot: 'bg-amber-500', date: seen };
    if (!register) return null;
    if (register.status === 'configured' && !c.documents)
      return { label: k.noDocumentsYet, dot: 'bg-zinc-400', date: register.checked };
    return { label: status(register.status), dot: dot(register.status), date: register.checked };
  });
  // the tabs under the head, each its own address; Finances only for a commune with figures
  let base = $derived(href(`/gemeinden/${c.bfs_id}`, lang));
  let tabs = $derived(
    [
      { to: base, label: k.tabs.overview },
      { to: `${base}/dokumente`, label: k.tabs.documents },
      ...(c.finance_figures ? [{ to: `${base}/finanzen`, label: k.tabs.finances }] : [])
    ].map((tab) => ({ ...tab, current: page.url.pathname.replace(/\/$/, '') === tab.to }))
  );

  let q = $state('');
  // the overview lists the brief's questions with their answers right below, so the head shows
  // them on the other tabs only; without a brief, general examples on every tab
  let quickQuestions = $derived(
    c.brief?.questions?.length
      ? page.route.id === '/[[lang=language]]/gemeinden/[id]'
        ? []
        : c.brief.questions.slice(0, 3).map((item) => item.question)
      : k.exampleQueries
  );
  const searchHref = (words: string) => {
    // the words first, as the form this replaced sent them and as the other search links write them
    const params = new URLSearchParams(words ? { q: words } : {});
    params.set('commune', String(c.bfs_id));
    return `${href('/suche', lang)}?${params}`;
  };
  function search(e: SubmitEvent) {
    e.preventDefault();
    const words = q.trim();
    if (!words) return;
    goto(searchHref(words), { state: { ask: true } });
  }
  function searchExample(e: MouseEvent, words: string) {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    goto(searchHref(words), { state: { ask: true } });
  }
</script>

<svelte:head
  ><title>{k.title.replace('{name}', c.name)} — Tractanda</title><link
    rel="alternate"
    type="application/atom+xml"
    title="{c.name} ({c.canton}) — Tractanda"
    href={`${base}/feed.xml`}
  /></svelte:head
>
<div class="mx-auto max-w-7xl px-4 sm:px-6">
  <nav class="mt-6 text-sm text-muted-foreground" aria-label={k.path}>
    <ol class="flex flex-wrap items-center gap-x-1.5">
      <li>
        <a
          class="rounded-sm outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
          href={`${href('/', lang)}#gemeinden`}>{t.communes}</a
        >
      </li>
      <li>
        <span aria-hidden="true">/</span>
        {#if k.cantons[c.canton]}<a
            class="rounded-sm outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
            href={href(`/kantone/${c.canton.toLowerCase()}`, lang)}>{k.cantons[c.canton]}</a
          >{:else}{c.canton}{/if}
      </li>
      <li>
        <span aria-hidden="true">/</span>
        <span class="text-foreground" aria-current="page">{c.name}</span>
      </li>
    </ol>
  </nav>

  <div class="mt-4 grid gap-8 lg:grid-cols-12 lg:gap-10">
    <div class="min-w-0 lg:col-span-8">
      <div class="flex flex-wrap items-baseline gap-x-3">
        <h1 class="text-3xl font-semibold tracking-tight sm:text-4xl">{c.name}</h1>
        <span class="text-base text-muted-foreground">{c.canton}</span>
      </div>
      <p class="mt-2 text-muted-foreground">
        {c.documents
          ? count(c.documents, 'document', lang)
          : t.missing}{#if c.language}{' · '}{label(
            lang,
            'language',
            c.language
          )}{/if}{#if website}{' · '}<a
            class="text-link rounded-sm text-foreground underline decoration-border underline-offset-4 outline-none hover:decoration-foreground focus-visible:ring-2 focus-visible:ring-ring"
            href={website}
            target="_blank"
            rel="noreferrer">{domain(website)} ↗</a
          >{/if}{#if c.documents}{' · '}<a
            class="rounded-sm whitespace-nowrap text-muted-foreground underline decoration-border underline-offset-4 outline-none hover:text-foreground hover:decoration-foreground focus-visible:ring-2 focus-visible:ring-ring"
            href={`${base}/feed.xml`}
            rel="alternate"
            type="application/atom+xml"
            ><Rss class="mr-1 inline size-3.5 align-[-2px]" aria-hidden="true" />{k.feed}</a
          >{/if}
      </p>
      {#if line}<div class="status-line mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
          <span
            class="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 text-foreground"
            ><span class="size-1.5 rounded-full {line.dot}" aria-hidden="true"
            ></span>{line.label}</span
          >
          {#if line.date}<span class="text-muted-foreground"
              >{k.checked.replace('{date}', when(line.date, lang))}</span
            >{/if}
        </div>{/if}
      <!-- the search page's full-text search, filtered to this commune -->
      {#if c.documents}<form
          class="text-search mt-6 max-w-2xl"
          method="GET"
          action={href('/suche', lang)}
          role="search"
          onsubmit={search}
        >
          <div class="flex gap-2">
            <div class="relative min-w-0 flex-1">
              <label for="commune-text-search" class="sr-only">{t.communeSearch}</label>
              <Search
                class="pointer-events-none absolute top-1/2 left-3.5 size-5 -translate-y-1/2 text-muted-foreground max-sm:hidden"
                aria-hidden="true"
              />
              <Input
                id="commune-text-search"
                name="q"
                type="search"
                required
                maxlength={500}
                bind:value={q}
                placeholder={k.searchPlaceholder.replace('{name}', c.name)}
                class="h-11 bg-background pr-3 pl-3 text-base sm:pl-11 md:text-base"
              />
            </div>
            <input type="hidden" name="commune" value={c.bfs_id} />
            <Button type="submit" class="h-11 px-3 sm:px-6"
              ><Search class="size-5 sm:hidden" aria-hidden="true" /><span class="max-sm:sr-only"
                >{t.searchButton}</span
              ></Button
            >
          </div>
          {#if quickQuestions.length}<div class="commune-examples mt-3 text-sm max-sm:hidden">
              <p class="text-muted-foreground">{k.examples}</p>
              <ul class="mt-1 space-y-1">
                {#each quickQuestions as example (example)}<li>
                    <a
                      href={searchHref(example)}
                      onclick={(e) => searchExample(e, example)}
                      class="rounded-sm text-foreground underline decoration-border underline-offset-4 outline-none hover:decoration-foreground focus-visible:ring-2 focus-visible:ring-ring"
                      >{example}</a
                    >
                  </li>{/each}
              </ul>
            </div>{/if}
          <p class="ask-notice mt-2 text-xs leading-5 text-muted-foreground">
            {askCopy[lang].notice}
            <a
              href={href('/datenschutz', lang)}
              class="rounded-sm text-zinc-700 underline decoration-zinc-300 underline-offset-4 hover:decoration-zinc-900"
              >{askCopy[lang].privacy}</a
            >
          </p>
        </form>{/if}
    </div>
    {#if wide.current}<div class="lg:col-span-4">
        <div class="mini-map">
          <Map communes={[{ ...c, register_status: null, register_note: null }]} compact />
        </div>
      </div>{/if}
  </div>

  <AccessNotice access={visibleAccess} {lang} />

  <nav
    class="commune-tabs mt-5 flex sm:mt-12 gap-7 border-b border-border"
    aria-label={k.tabs.label}
  >
    {#each tabs as tab (tab.to)}<a
        href={tab.to}
        aria-current={tab.current ? 'page' : undefined}
        class="-mb-px border-b-2 px-0.5 py-3 text-base font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring {tab.current
          ? 'border-foreground text-foreground'
          : 'border-transparent text-foreground/60 hover:text-foreground'}">{tab.label}</a
      >{/each}
  </nav>

  {@render children()}
</div>
