<script lang="ts">
  // The answer above the search results (answer.svelte.ts): the steps as they arrive, then the
  // text, shown without HTML and with links to this site only (ask.ts `blocks`), plus up to two
  // follow-up rounds with suggested questions and a compact input field.
  import { page } from '$app/state';
  import { href, type Lang } from '$lib/i18n';
  import { askCopy } from '$lib/copy/ask';
  import { blocks } from '$lib/ask';
  import { MAX_FOLLOWUPS, type Answer } from '$lib/answer.svelte';
  import { Badge } from '$lib/components/ui/badge';

  // `onask`: ask the model, for a search page opened from outside without a kept answer
  let { answer, lang, onask }: { answer: Answer; lang: Lang; onask: () => void } = $props();
  let t = $derived(askCopy[lang]);
  let busy = $derived(answer.status === 'preparing' || answer.status === 'searching');
  // problems a visitor needs not see: a refusal that means something is wrong with the page
  let problem = $derived(answer.problem ? (t.problems[answer.problem] ?? t.broken) : '');
  let canFollowup = $derived(
    answer.status === 'done' && Boolean(answer.text) && answer.thread.length < MAX_FOLLOWUPS
  );
  let followupInput = $state('');

  function submitFollowup(e: SubmitEvent) {
    e.preventDefault();
    const q = followupInput.trim();
    if (q.length < 3) return;
    followupInput = '';
    answer.askFollowup(q);
  }
  function pickFollowup(q: string) {
    followupInput = '';
    answer.askFollowup(q);
  }

  function detail(args: Record<string, unknown>): string {
    if (typeof args.q === 'string') return ` «${args.q}»`;
    if (typeof args.from === 'number')
      return args.to !== undefined ? ` ${args.from}–${args.to}` : ` ${args.from}`;
    return '';
  }
  // the originals open in a new tab, as in the document list; the site's own pages in this one
  const opens = (href: string) =>
    href.startsWith('/original/')
      ? { target: '_blank', rel: 'nofollow noreferrer', 'data-from': 'ask' }
      : {};
  const link =
    'rounded-sm font-medium text-foreground underline decoration-zinc-300 underline-offset-4 hover:decoration-zinc-900';

  // To ask further in one's own assistant: connect Tractanda there (the API page explains how),
  // with the MCP address and the question to paste.
  let copied = $state<'' | 'address' | 'question'>('');
  async function copy(what: 'address' | 'question') {
    const text = what === 'address' ? `${page.url.origin}/mcp` : answer.activeQuestion;
    try {
      await navigator.clipboard.writeText(text);
      copied = what;
      setTimeout(() => (copied = ''), 2000);
    } catch {
      // the browser refused the clipboard: nothing to show
    }
  }
</script>

{#snippet renderedText(markdown: string)}
  <div class="answer-text space-y-2 text-[0.9375rem] leading-relaxed text-zinc-800">
    {#each blocks(markdown, page.url.origin) as block}
      {#if block.list}
        <ul class="list-disc space-y-1 pl-6">
          {#each block.lines as line}<li>
              {#each line as part}{#if part.href}<a
                    class={link}
                    href={part.href}
                    {...opens(part.href)}>{part.text}</a
                  >{:else if part.bold}<strong>{part.text}</strong>{:else}{part.text}{/if}{/each}
            </li>{/each}
        </ul>
      {:else}
        {#each block.lines as line}<p>
            {#each line as part}{#if part.href}<a
                  class={link}
                  href={part.href}
                  {...opens(part.href)}>{part.text}</a
                >{:else if part.bold}<strong>{part.text}</strong>{:else}{part.text}{/if}{/each}
          </p>{/each}
      {/if}
    {/each}
  </div>
{/snippet}

{#if answer.status === 'none'}
  <section
    class="ask-answer ask-offer mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-dashed border-[#ecd3d5] bg-[#fdf8f8] px-4 py-3 text-sm"
  >
    <span class="text-zinc-700">{t.askHint}</span>
    <Badge variant="secondary" class="text-brand">{t.beta}</Badge>
    <button
      type="button"
      class="ml-auto h-9 rounded-lg bg-primary px-4 font-medium text-primary-foreground shadow-xs hover:bg-brand-dark"
      onclick={onask}>{t.askButton}</button
    >
  </section>
{:else if answer.status !== 'off' && answer.status !== 'checking'}
  <section
    class="ask-answer mt-4 rounded-xl border border-[#ecd3d5] bg-[#fdf8f8] px-4 py-3.5 sm:px-5"
    aria-live="polite"
    aria-busy={busy}
  >
    <div class="flex flex-wrap items-center gap-2 text-sm font-semibold">
      {t.answer}<Badge variant="secondary" class="text-brand">{t.beta}</Badge>
      <span class="ml-auto text-xs font-normal text-muted-foreground"
        >{busy ? (answer.status === 'preparing' ? t.preparing : t.searching) : t.written}</span
      >
    </div>

    {#if answer.thread.length}
      <div class="mt-3 space-y-3 border-b border-[#ecd3d5] pb-3">
        {#each answer.thread as turn, i (i)}
          <div class="space-y-1.5 opacity-85">
            <p class="text-xs font-semibold text-zinc-700">{turn.question}</p>
            {@render renderedText(turn.answer)}
          </div>
        {/each}
      </div>
      <p class="mt-3 text-sm font-semibold text-foreground">{answer.activeQuestion}</p>
    {/if}

    {#if answer.steps.length}
      <ol class="steps mt-2 space-y-0.5 text-xs text-muted-foreground">
        {#each answer.steps as step}<li>
            {t.steps[step.tool] ?? step.tool}{detail(step.args)}
          </li>{/each}
      </ol>
    {/if}
    {#if busy}<div class="mt-3 h-0.5 overflow-hidden rounded bg-[#f4e1e2]">
        <div class="h-full w-1/3 animate-pulse bg-brand"></div>
      </div>{/if}
    {#if answer.text}
      <div class="mt-3">
        {@render renderedText(answer.text)}
      </div>
    {/if}
    {#if problem}<p class="answer-problem mt-2 text-sm text-zinc-700" role="status">
        {problem}
      </p>{/if}

    {#if canFollowup}
      <div class="ask-followups mt-3.5 space-y-2.5 border-t border-[#ecd3d5] pt-3">
        {#if answer.followups.length}
          <div class="flex flex-wrap gap-1.5">
            {#each answer.followups as q (q)}
              <button
                type="button"
                onclick={() => pickFollowup(q)}
                class="rounded-md border border-[#e3c3c6] bg-white px-2.5 py-1 text-left text-xs font-medium text-zinc-800 transition-colors hover:border-zinc-400 hover:bg-zinc-50 outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >{q}</button
              >
            {/each}
          </div>
        {/if}
        <form class="flex flex-col gap-2 sm:flex-row" onsubmit={submitFollowup}>
          <input
            type="text"
            minlength="3"
            maxlength="500"
            bind:value={followupInput}
            placeholder={t.followupPlaceholder}
            aria-label={t.followupPlaceholder}
            class="h-9 min-w-0 flex-1 rounded-lg border border-input bg-white px-3 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-zinc-900 focus-visible:ring-3 focus-visible:ring-primary/15"
          />
          <button
            type="submit"
            class="h-9 shrink-0 rounded-lg border border-border bg-white px-4 text-sm font-medium text-foreground shadow-xs hover:bg-muted"
            >{t.followupButton}</button
          >
        </form>
      </div>
    {/if}

    {#if answer.text}
      <p
        class="ask-continue mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-[#ecd3d5] pt-3 text-xs text-muted-foreground"
      >
        <span>{t.continueIn}</span>
        <a class={link} href={`${href('/api', lang)}#mcp`}>{t.connect}</a>
        <button type="button" class={link} onclick={() => copy('address')} aria-live="polite"
          >{copied === 'address' ? t.copied : t.copyAddress}</button
        >
        <button type="button" class={link} onclick={() => copy('question')} aria-live="polite"
          >{copied === 'question' ? t.copied : t.copyQuestion}</button
        >
      </p>
    {/if}
    <p class="mt-3 text-xs text-muted-foreground">
      {t.logged} · <a class={link} href={href('/datenschutz', lang)}>{t.privacy}</a>
    </p>
  </section>
{/if}
