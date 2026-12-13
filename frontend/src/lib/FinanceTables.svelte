<script lang="ts">
  import { finance as texts } from './copy/finance';
  import X from '@lucide/svelte/icons/x';
  import { MediaQuery } from 'svelte/reactivity';
  import { copy, fmt, href, type Lang } from './i18n';
  import type { FinanceValue, Finances } from './types';
  // A commune's financial figures as tables, the way budgets and accounts print them: one year
  // (accounts, budget, the year before) or all years of accounts side by side. Rounded to
  // thousands; the printed number and its page are in the tooltip, and a click opens the
  // document at that page. A touch screen has no tooltip: there a tap shows both in a bar at the
  // bottom, with the link. Rows and columns without a figure are left out.
  let { finances, lang, bfs }: { finances: Finances; lang: Lang; bfs: number } = $props();
  let k = $derived(texts[lang]);
  let t = $derived(copy[lang]);
  const touch = new MediaQuery('hover: none');
  let tapped = $state<{ name: string; v: FinanceValue } | null>(null);

  type Column = {
    year: number;
    kind: 'accounts' | 'budget';
    suffix: string;
    head: string;
    sub: string;
  };
  type Row = { base: string; label: string; code: string; bold: boolean };

  const SIGNED = new Set([
    'result',
    'result_general',
    'stage_activity',
    'stage_finance',
    'stage_ordinary',
    'stage_extraordinary',
    'financing_result'
  ]);
  const BOLD = new Set(['result', 'invest_net', 'financing_result', 'equity']);
  const INCOME = [
    'expense',
    'revenue',
    'stage_activity',
    'stage_finance',
    'stage_ordinary',
    'stage_extraordinary',
    'result',
    'result_general'
  ];
  const INVESTMENT = [
    'invest_out',
    'invest_in',
    'invest_net',
    'self_financing',
    'financing_result'
  ];
  const BALANCE = [
    'assets_financial',
    'assets_admin',
    'balance_total',
    'liabilities',
    'equity',
    'net_debt'
  ];
  const EXPENSE_GROUPS = [30, 31, 33, 34, 35, 36, 37, 38, 39].map((n) => `n${n}`);
  const REVENUE_GROUPS = [40, 41, 42, 43, 44, 45, 46, 47, 48, 49].map((n) => `n${n}`);
  const FUNCTIONS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => `f${n}`);

  let index = $derived(new Map(finances.values.map((v) => [`${v.year}|${v.kind}|${v.key}`, v])));
  const value = (year: number, kind: string, key: string) => index.get(`${year}|${kind}|${key}`);
  let statuses = $derived(new Map(finances.years.map((y) => [`${y.year}|${y.kind}`, y])));
  let years = $derived([...new Set(finances.years.map((y) => y.year))].sort((a, b) => a - b));
  let accountsYears = $derived(
    years.filter((y) => statuses.get(`${y}|accounts`)?.status === 'figures')
  );
  let firstHrm2 = $derived(
    finances.years
      .filter((y) => y.std === 'HRM2')
      .reduce<number | null>(
        (first, y) => (first === null || y.year < first ? y.year : first),
        null
      )
  );

  let view = $state<'year' | 'all'>('year');
  let chosen = $state<number | null>(null);
  let year = $derived(chosen ?? accountsYears.at(-1) ?? years.at(-1) ?? 0);
  let hrm1 = $derived(
    ['accounts', 'budget'].some((kind) => statuses.get(`${year}|${kind}`)?.std === 'HRM1')
  );

  const row = (base: string, label: string, code = ''): Row => ({
    base,
    label,
    code,
    bold: BOLD.has(base)
  });
  const head = (kind: 'accounts' | 'budget', y: number) =>
    (kind === 'accounts' ? k.accounts : k.budget).replace('{year}', String(y));

  let tables = $derived.by(() => {
    const single = (y: number): Column[] =>
      view === 'year'
        ? [
            { year: y, kind: 'accounts', suffix: '', head: head('accounts', y), sub: '' },
            { year: y, kind: 'budget', suffix: '', head: head('budget', y), sub: '' },
            { year: y - 1, kind: 'accounts', suffix: '', head: head('accounts', y - 1), sub: '' }
          ]
        : accountsYears.map((ay) => ({
            year: ay,
            kind: 'accounts' as const,
            suffix: '',
            head: String(ay),
            sub: ''
          }));
    const cols = single(year);
    const functionColumns: Column[] =
      view === 'year'
        ? (['accounts', 'budget'] as const).flatMap((kind) =>
            (['_exp', '_rev', '_net'] as const).map((suffix) => ({
              year,
              kind,
              suffix,
              head: head(kind, year),
              sub: k.functionColumns[
                suffix === '_exp' ? 'expense' : suffix === '_rev' ? 'revenue' : 'net'
              ]
            }))
          )
        : accountsYears.map((ay) => ({
            year: ay,
            kind: 'accounts' as const,
            suffix: '_exp',
            head: String(ay),
            sub: ''
          }));
    return [
      {
        title: k.tables.income,
        rows: INCOME.map((b) => row(b, k.keys[b])),
        columns: cols,
        nature: false
      },
      {
        title: k.tables.investment,
        rows: INVESTMENT.map((b) => row(b, k.keys[b])),
        columns: cols,
        nature: false
      },
      {
        title: k.tables.balance,
        rows: BALANCE.map((b) => row(b, k.keys[b])),
        columns: cols,
        nature: false
      },
      {
        title: k.tables.taxes,
        rows: [row('tax_rate', k.keys.tax_rate)],
        columns: cols,
        nature: false
      },
      {
        title: k.tables.expenseByNature,
        rows: [
          ...EXPENSE_GROUPS.map((b) => row(b, k.nature[b], b.slice(1))),
          { ...row('expense', k.totalExpense), bold: true }
        ],
        columns: cols,
        nature: true
      },
      {
        title: k.tables.revenueByNature,
        rows: [
          ...REVENUE_GROUPS.map((b) => row(b, k.nature[b], b.slice(1))),
          { ...row('revenue', k.totalRevenue), bold: true }
        ],
        columns: cols,
        nature: true
      },
      {
        title:
          view === 'year'
            ? k.tables.functions
            : `${k.tables.functions} · ${k.functionColumns.expense}`,
        rows: FUNCTIONS.map((b) => row(b, k.functions[b], b.slice(1))),
        columns: functionColumns,
        nature: false
      }
    ]
      .map((t) => {
        // HRM1 account groups are numbered differently: they are not shown
        const cell = (r: Row, c: Column) => {
          const v = value(c.year, c.kind, r.base + c.suffix);
          return v && !(t.nature && r.code && v.std === 'HRM1') ? v : undefined;
        };
        const columns = t.columns.filter((c) => t.rows.some((r) => cell(r, c)));
        const rows = t.rows.filter((r) => columns.some((c) => cell(r, c)));
        return { ...t, rows, columns, cell };
      })
      .filter((t) => t.rows.length && (view === 'year' || t.columns.length));
  });

  const shown = (key: string, v: FinanceValue) => {
    if (key === 'tax_rate') return fmt(v.value, lang);
    const thousands = Math.round(v.value / 1000);
    const sign = SIGNED.has(key) && thousands > 0 ? '+' : thousands < 0 ? '−' : '';
    return sign + fmt(Math.abs(thousands), lang);
  };
  const tip = (v: FinanceValue) =>
    [
      k.printed.replace('{printed}', v.printed).replace('{page}', String(v.page)),
      v.own ? '' : k.comparison
    ]
      .filter(Boolean)
      .join(' · ');
  const open = (v: FinanceValue) => `/original/${v.sha256}?commune=${bfs}&page=${v.page}`;
  const gap = (kind: 'accounts' | 'budget') => {
    const s = statuses.get(`${year}|${kind}`);
    if (s?.status === 'figures') return null;
    return `${head(kind, year)}: ${s ? (k.gaps[s.status] ?? k.missing) : k.missing}`;
  };
</script>

<section class="finances mt-8" aria-labelledby="finance-title">
  <div class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
    <h2 id="finance-title" class="text-xl font-semibold tracking-tight">{k.title}</h2>
    <span
      class="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 text-sm text-foreground"
      ><span class="size-1.5 rounded-full bg-amber-500" aria-hidden="true"></span>{k.status}</span
    >
  </div>
  <p class="mt-1 max-w-3xl text-sm text-muted-foreground">
    {k.note}{#if firstHrm2}{' '}{k.hrm2From.replace('{year}', String(firstHrm2))}{/if}
  </p>

  <div class="mt-6 flex flex-wrap items-center gap-x-6 gap-y-3">
    <div
      class="inline-flex rounded-lg border border-border p-0.5 text-sm"
      role="group"
      aria-label={k.view}
    >
      {#each [['year', k.oneYear], ['all', k.allYears]] as const as [v, name]}<button
          type="button"
          aria-pressed={view === v}
          onclick={() => (view = v)}
          class="rounded-md px-3 py-1 outline-none focus-visible:ring-2 focus-visible:ring-ring {view ===
          v
            ? 'bg-foreground text-background'
            : 'text-muted-foreground hover:text-foreground'}">{name}</button
        >{/each}
    </div>
    {#if view === 'year'}
      <div class="flex flex-wrap items-center gap-3">
        <span class="text-sm font-semibold">{k.year}</span>
        <div
          class="inline-flex flex-wrap rounded-lg border border-border p-0.5 text-sm"
          role="group"
          aria-label={k.year}
        >
          {#each years as y}<button
              type="button"
              aria-pressed={y === year}
              onclick={() => (chosen = y)}
              class="rounded-md px-2.5 py-1 tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-ring {y ===
              year
                ? 'bg-foreground text-background'
                : 'text-muted-foreground hover:text-foreground'}">{y}</button
            >{/each}
        </div>
      </div>
    {/if}
  </div>
  <p class="mt-3 text-sm text-muted-foreground">
    {view === 'year' ? k.oneYearNote : k.allYearsNote}
  </p>
  {#if view === 'year'}
    {@const notes = [gap('accounts'), gap('budget'), hrm1 ? k.hrm1 : null].filter(Boolean)}
    {#if notes.length}<p
        class="list-note mt-3 max-w-3xl rounded-lg bg-zinc-50 px-4 py-3 text-sm leading-6 text-zinc-600"
      >
        {notes.join(' ')}
      </p>{/if}
  {/if}

  <div class="mt-6 grid gap-6 {view === 'year' ? 'xl:grid-cols-2' : ''} items-start">
    {#each tables as t (t.title)}
      <div class="min-w-0 rounded-xl border border-border bg-white">
        <h3 class="px-4 pt-4 text-base font-semibold tracking-tight">{t.title}</h3>
        <div class="mt-3 overflow-x-auto">
          <table class="w-full text-sm tabular-nums">
            <thead class="text-xs text-muted-foreground">
              <tr>
                <th class="px-4 pb-1.5 text-left font-normal">{k.inThousands}</th>
                {#each t.columns as c}<th
                    class="px-3 pb-1.5 text-right font-normal whitespace-nowrap"
                    >{c.head}{#if c.sub}<br /><span>{c.sub}</span>{/if}</th
                  >{/each}
              </tr>
            </thead>
            <tbody>
              {#each t.rows as r (r.base)}
                <tr class="border-t border-border {r.bold ? 'font-semibold' : ''}">
                  <th
                    scope="row"
                    class="px-4 py-1.5 text-left {r.bold ? 'font-semibold' : 'font-normal'}"
                    >{#if r.code}<span class="mr-2 inline-block w-6 text-muted-foreground"
                        >{r.code}</span
                      >{/if}{r.label}</th
                  >
                  {#each t.columns as c}
                    {@const v = t.cell(r, c)}
                    <td class="px-3 py-1.5 text-right whitespace-nowrap">
                      {#if v && touch.current}<button
                          type="button"
                          class="figure -my-1 rounded-sm py-1 underline decoration-border decoration-dotted underline-offset-4 outline-none focus-visible:ring-2 focus-visible:ring-ring {v.own
                            ? ''
                            : 'text-muted-foreground'}"
                          onclick={() => (tapped = { name: `${r.label} · ${c.head}`, v })}
                          >{shown(r.base + c.suffix, v)}</button
                        >{:else if v}<a
                          class="rounded-sm text-foreground outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring {v.own
                            ? ''
                            : 'text-muted-foreground'}"
                          href={open(v)}
                          data-from="finances"
                          target="_blank"
                          rel="nofollow noreferrer"
                          title={tip(v)}>{shown(r.base + c.suffix, v)}</a
                        >{:else}<span class="text-zinc-300">–</span>{/if}
                    </td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </div>
    {/each}
  </div>

  {#if tapped}<div
      class="tapped fixed inset-x-0 bottom-0 z-30 flex items-start gap-3 border-t border-border bg-white px-4 py-3 text-sm shadow-lg"
      role="status"
    >
      <p class="min-w-0 flex-1">
        <span class="font-medium">{tapped.name}</span><br />{tip(tapped.v)}<br />
        <a
          class="mt-1 inline-block font-medium text-primary underline-offset-4 hover:underline"
          href={open(tapped.v)}
          data-from="finances"
          target="_blank"
          rel="nofollow noreferrer">{t.original} ↗</a
        >
      </p>
      <button
        type="button"
        class="-m-1 rounded-md p-2 text-muted-foreground outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-label={k.close}
        onclick={() => (tapped = null)}><X class="size-5" aria-hidden="true" /></button
      >
    </div>{/if}

  <div
    class="as-data mt-6 flex flex-wrap items-baseline gap-x-3 gap-y-1 border-t border-border pt-4 text-xs text-muted-foreground"
  >
    <span>{k.asData}:</span>
    <a
      class="rounded bg-muted px-1.5 py-0.5 font-mono text-foreground [overflow-wrap:anywhere] hover:underline"
      href="/api/communes/{bfs}/finances">/api/communes/{bfs}/finances</a
    >
    <a
      class="text-foreground underline underline-offset-4 hover:text-primary"
      href={href('/api', lang)}>API</a
    >
  </div>
</section>
