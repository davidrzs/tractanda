import type { Lang } from '$lib/i18n';

// Texts of the search page and the document list that i18n.ts does not hold.
export const searchCopy: Record<
  Lang,
  {
    about: string;
    inText: string;
    inTitles: string;
    bestFirst: string;
    newestFirst: string;
    filters: string;
    pages: string;
    pageOf: string;
    tips: string;
    firstFamily: string;
    answerTerms: string;
    exactWords: string;
    readHere: string;
    hidePage: string;
    loadingPage: string;
    pageUnavailable: string;
    toCommune: string;
    moreHits: string;
    moreSections: string;
    withoutBudgets: string;
    sort: string;
    everywhere: string;
  }
> = {
  de: {
    about: 'zu «{q}»',
    inText: 'Gesucht im Text der Seiten',
    inTitles: 'Gesucht in den Titeln',
    bestFirst: 'Beste Treffer zuerst',
    newestFirst: 'Neueste zuerst',
    filters: 'Filter',
    pages: 'Seiten der Ergebnisse',
    pageOf: 'Seite {n} von {total}',
    tips: 'Suchtipps',
    firstFamily: 'Erster Teil:',
    answerTerms: 'Die Suche, die die Antwort gemacht hat',
    exactWords: 'Nach Ihren genauen Wörtern suchen',
    readHere: 'Seite hier lesen',
    hidePage: 'Ausblenden',
    loadingPage: 'Seite wird geladen …',
    pageUnavailable: 'Seitentext nicht verfügbar.',
    toCommune: 'Gemeinde',
    moreHits: 'Weitere Stellen zeigen ({n})',
    moreSections: '+ {n} weitere',
    withoutBudgets: 'Ohne Budgets und Rechnungen',
    sort: 'Sortieren',
    everywhere: 'In allen Gemeinden suchen'
  },
  fr: {
    about: 'pour « {q} »',
    inText: 'Recherche dans le texte des pages',
    inTitles: 'Recherche dans les titres',
    bestFirst: 'Meilleurs résultats d’abord',
    newestFirst: 'Plus récents d’abord',
    filters: 'Filtres',
    pages: 'Pages de résultats',
    pageOf: 'Page {n} sur {total}',
    tips: 'Conseils de recherche',
    firstFamily: 'Première partie :',
    answerTerms: 'La recherche faite par la réponse',
    exactWords: 'Chercher vos mots exacts',
    readHere: 'Lire la page ici',
    hidePage: 'Masquer',
    loadingPage: 'Chargement de la page …',
    pageUnavailable: 'Texte de la page indisponible.',
    toCommune: 'Commune',
    moreHits: 'Afficher les autres passages ({n})',
    moreSections: '+ {n} autres',
    withoutBudgets: 'Sans budgets ni comptes',
    sort: 'Trier',
    everywhere: 'Chercher dans toutes les communes'
  },
  it: {
    about: 'per «{q}»',
    inText: 'Ricerca nel testo delle pagine',
    inTitles: 'Ricerca nei titoli',
    bestFirst: 'Prima i risultati migliori',
    newestFirst: 'Prima i più recenti',
    filters: 'Filtri',
    pages: 'Pagine dei risultati',
    pageOf: 'Pagina {n} di {total}',
    tips: 'Consigli di ricerca',
    firstFamily: 'Prima parte:',
    answerTerms: 'La ricerca fatta dalla risposta',
    exactWords: 'Cercare le vostre parole esatte',
    readHere: 'Leggi la pagina qui',
    hidePage: 'Nascondi',
    loadingPage: 'Caricamento della pagina …',
    pageUnavailable: 'Testo della pagina non disponibile.',
    toCommune: 'Comune',
    moreHits: 'Mostra gli altri passaggi ({n})',
    moreSections: '+ altri {n}',
    withoutBudgets: 'Senza preventivi e consuntivi',
    sort: 'Ordina',
    everywhere: 'Cerca in tutti i comuni'
  },
  en: {
    about: 'for “{q}”',
    inText: 'Searched in the text of the pages',
    inTitles: 'Searched in the titles',
    bestFirst: 'Best matches first',
    newestFirst: 'Newest first',
    filters: 'Filters',
    pages: 'Result pages',
    pageOf: 'Page {n} of {total}',
    tips: 'Search tips',
    firstFamily: 'First part:',
    answerTerms: 'The search the answer made',
    exactWords: 'Search your exact words',
    readHere: 'Read page here',
    hidePage: 'Hide',
    loadingPage: 'Loading page …',
    pageUnavailable: 'Page text unavailable.',
    toCommune: 'Municipality',
    moreHits: 'Show more passages ({n})',
    moreSections: '+ {n} more',
    withoutBudgets: 'Without budgets and accounts',
    sort: 'Sort',
    everywhere: 'Search all municipalities'
  }
};
