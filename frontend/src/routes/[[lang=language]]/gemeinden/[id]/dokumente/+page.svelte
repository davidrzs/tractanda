<script lang="ts">
  import DocumentList from '$lib/DocumentList.svelte';
  import { filtered } from '$lib/documents';
  import { copy, type Lang } from '$lib/i18n';
  import { page } from '$app/state';
  let { data } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let t = $derived(copy[lang]);
  let c = $derived(data.commune);
</script>

<!-- on a phone the list comes first: the tab already names it, and the note goes under it -->
<section class="mt-5 flex flex-col sm:mt-8" aria-labelledby="documents-title">
  <h2
    id="documents-title"
    tabindex="-1"
    class="scroll-mt-6 text-xl font-semibold tracking-tight outline-none max-sm:sr-only"
  >
    {t.documents}
  </h2>
  <p class="mt-1 max-w-3xl text-sm text-muted-foreground max-sm:order-last max-sm:mt-6">
    {t.gaps}
    {t.note}
  </p>
  <div class="document-list sm:mt-4">
    <DocumentList
      results={data.results}
      filters={data.filters}
      query={data.query}
      {lang}
      commune={c.bfs_id}
      empty={c.documents === 0 && !filtered(data.filters) ? t.accessEmpty : undefined}
    />
  </div>
</section>
