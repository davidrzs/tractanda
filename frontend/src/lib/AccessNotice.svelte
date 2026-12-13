<script lang="ts">
  import Info from '@lucide/svelte/icons/info';
  import { copy, when, type Lang } from './i18n';
  import type { Access } from './types';
  let { access, lang }: { access: Access[]; lang: Lang } = $props();
  let t = $derived(copy[lang]);
  let restricted = $derived(access.some((a) => a.status === 'restricted' && !a.stale));
  const link =
    'rounded-sm text-foreground underline decoration-border underline-offset-4 outline-none hover:decoration-foreground focus-visible:ring-2 focus-visible:ring-ring';
  function message(a: Access) {
    if (a.status === 'restricted' && !a.stale) return t.accessNotice;
    if (a.restricted_at) return t.accessEarlier;
    if (a.status === 'rate_limited') return t.accessRate;
    if (a.status === 'robots_unavailable') return t.accessUnavailable;
    return t.accessTemporary;
  }
  const showRobots = (a: Access) =>
    a.status === 'restricted' || a.status === 'robots_unavailable' || Boolean(a.restricted_at);
</script>

{#if access.length}
  <aside
    class="access-notice mt-6 flex max-w-3xl gap-3 rounded-lg border border-border bg-muted/40 px-4 py-3 text-sm"
    aria-label={restricted ? t.accessRestricted : t.accessTemporary}
  >
    <Info class="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
    <ul class="min-w-0 space-y-2">
      {#each access as a}
        <li>
          <p>{message(a)}</p>
          {#if a.stale}<p class="mt-0.5 text-muted-foreground">{t.accessStale}</p>{/if}
          <p class="mt-1 text-xs text-muted-foreground">
            {#if access.length > 1}<a
                class={link}
                href={a.source_url}
                target="_blank"
                rel="noreferrer">{t.accessSource} ↗</a
              >
              ·
            {/if}{#if showRobots(a)}<a
                class={link}
                href={a.robots_url}
                target="_blank"
                rel="noreferrer">robots.txt ↗</a
              >
              ·
            {/if}{t.accessChecked}: {when(a.checked_at, lang)}
          </p>
        </li>
      {/each}
    </ul>
  </aside>
{/if}
