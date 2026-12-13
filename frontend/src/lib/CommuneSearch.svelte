<script lang="ts">
  // A field that suggests communes by name; a suggestion opens the commune's page. Arrow keys
  // move through the suggestions, Enter opens one, Escape closes the list.
  // `search`: the start page's search field, large and inside a form. It suggests communes too, but
  // Enter submits the form unless a suggestion was chosen: "Wald" and "Stein" are communes and
  // keywords. `query`: what is typed.
  import { copy, href, type Lang } from '$lib/i18n';
  import { docs } from '$lib/copy/start';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import Search from '@lucide/svelte/icons/search';
  import type { Commune } from './types';
  import { communeFinder } from './commune-names';
  let {
    communes,
    search,
    query = $bindable('')
  }: {
    communes: Commune[];
    search?: { label: string; placeholder: string };
    query?: string;
  } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let t = $derived(copy[lang]);
  const id = $props.id();
  let open = $state(false);
  let active = $state(-1);
  let find = $derived(communeFinder(communes));
  // fewer under the start page's field, where a keyword is as likely as a name
  let matches = $derived(find(query, search ? 5 : 8));
  let expanded = $derived(open && matches.length > 0);
  const link = (c: Commune) => href(`/gemeinden/${c.bfs_id}`, lang);

  function keydown(e: KeyboardEvent) {
    if (e.key === 'ArrowDown' && matches.length) {
      open = true;
      active = Math.min(active + 1, matches.length - 1);
    } else if (e.key === 'ArrowUp' && matches.length) {
      active = Math.max(active - 1, 0);
    } else if (e.key === 'Enter' && open && matches.length && (!search || active >= 0)) {
      goto(link(matches[Math.max(active, 0)]));
    } else if (e.key === 'Escape' && open) {
      open = false;
      active = -1;
    } else return;
    e.preventDefault();
  }
</script>

<div class={['commune-search relative z-20', search && 'min-w-0 flex-1']}>
  <label for="{id}-input" class="text-sm font-medium text-foreground"
    >{search?.label ?? t.find}</label
  >
  <div class="relative mt-2">
    <Search
      class={[
        'pointer-events-none absolute top-1/2 -translate-y-1/2 text-zinc-400',
        search ? 'left-3.5 size-5' : 'left-3 size-4'
      ]}
      aria-hidden="true"
    />
    <input
      id="{id}-input"
      name={search && 'q'}
      maxlength={search && 500}
      bind:value={query}
      oninput={() => {
        open = true;
        active = -1;
      }}
      onfocus={() => (open = true)}
      onblur={() => {
        open = false;
        active = -1;
      }}
      onkeydown={keydown}
      placeholder={search?.placeholder ?? t.placeholder}
      autocomplete="off"
      spellcheck="false"
      type={search ? 'search' : 'text'}
      role="combobox"
      aria-autocomplete="list"
      aria-expanded={expanded}
      aria-controls="{id}-list"
      aria-activedescendant={expanded && active >= 0
        ? `${id}-${matches[active].bfs_id}`
        : undefined}
      aria-describedby="{id}-hint"
      class={[
        'w-full rounded-lg border border-input bg-white pr-3 text-base shadow-xs outline-none placeholder:text-zinc-400 focus-visible:border-zinc-900 focus-visible:ring-4 focus-visible:ring-ring/15',
        search ? 'h-12 pl-11' : 'h-10 pl-9 sm:text-sm'
      ]}
    />
    <!-- mousedown would move the focus away from the field and close the list before the click -->
    <div
      id="{id}-list"
      role="listbox"
      tabindex="-1"
      aria-label={t.communes}
      hidden={!expanded}
      class="suggestions absolute z-10 mt-1 w-full rounded-lg border border-border bg-white p-1 shadow-lg"
      onmousedown={(e) => e.preventDefault()}
    >
      {#if search}<p class="px-3 pt-1.5 pb-1 text-xs text-muted-foreground" aria-hidden="true">
          {t.communes}
        </p>{/if}
      {#each matches as c, i (c.bfs_id)}<a
          id="{id}-{c.bfs_id}"
          href={link(c)}
          role="option"
          tabindex="-1"
          aria-selected={i === active}
          class="flex items-center justify-between gap-3 rounded-md px-3 py-2 text-sm text-foreground hover:bg-muted aria-selected:bg-muted"
          ><span class="min-w-0 truncate"
            >{c.name}{#if c.as}<span class="text-muted-foreground"> ({c.as})</span>{/if}
            <small class="text-[13px] text-muted-foreground">{c.canton}</small></span
          ><small class="shrink-0 text-[13px] text-muted-foreground"
            >{c.documents ? docs(c.documents, lang) : '–'}</small
          ></a
        >{/each}
    </div>
    {#if !search && open && query.trim() && !matches.length}<p
        class="absolute z-10 mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 text-sm text-muted-foreground shadow-lg"
      >
        {t.noMatch}
      </p>{/if}
  </div>
  <p id="{id}-hint" class="sr-only" aria-live="polite">
    {query.trim()
      ? matches.length
        ? `${matches.length} ${t.communes}`
        : search
          ? ''
          : t.noMatch
      : ''}
  </p>
</div>
