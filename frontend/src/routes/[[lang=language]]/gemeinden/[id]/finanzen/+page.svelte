<script lang="ts">
  import FinanceTables from '$lib/FinanceTables.svelte';
  import { finance as texts } from '$lib/copy/finance';
  import { type Lang } from '$lib/i18n';
  import { page } from '$app/state';
  let { data } = $props();
  let lang = $derived((page.params.lang || 'de') as Lang);
  let k = $derived(texts[lang]);
</script>

<svelte:head><title>{k.title}: {data.commune.name} — Tractanda</title></svelte:head>
<FinanceTables finances={data.finances} {lang} bfs={data.commune.bfs_id} />
