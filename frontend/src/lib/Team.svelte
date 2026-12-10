<script lang="ts">
  import { teamLinks } from '$lib/about';
  // a sentence that names the people and the lab behind Tractanda, each name linked to its page
  let { text, class: linkClass = '' }: { text: string; class?: string } = $props();
  let parts = $derived(text.split(new RegExp(`(${Object.keys(teamLinks).join('|')})`)));
</script>

{#each parts as part, i (i)}{#if teamLinks[part]}<a class={linkClass} href={teamLinks[part]}
      >{part}</a
    >{:else}{part}{/if}{/each}
