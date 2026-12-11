// Texts of the canton page (src/routes/[[lang=language]]/kantone/[code]/+page.svelte) and the
// start page's list of cantons. The canton names are the commune page's (copy/commune.ts).
import type { Lang } from '$lib/i18n';

type CantonCopy = {
  title: string;
  byCanton: string;
  byName: string;
  financesTitle: string;
  financesSummary: string;
  medianTax: string;
  splitSchoolNote: string;
  colCommune: string;
  colTax: string;
  colResult: string;
  colDocs: string;
  showAll: string;
  showLess: string;
};

export const canton: Record<Lang, CantonCopy> = {
  de: {
    // the server's title of the page (server/src/site.rs)
    title: '{name}: Protokolle, Budgets und Finanzen der Gemeinden',
    byCanton: 'Gemeinden nach Kanton',
    byName: 'Nach Namen geordnet.',
    financesTitle: 'Steuerfüsse und Rechnungsabschlüsse',
    financesSummary: '{count} Gemeinden mit erfassten Finanzkennzahlen',
    medianTax: 'Kantonsmedian Steuerfuss: {median}',
    splitSchoolNote:
      'Hinweis: In Gemeinden mit eigener Schulgemeinde zeigt der Steuerfuss aus dem Budget nur den Anteil der politischen Gemeinde.',
    colCommune: 'Gemeinde',
    colTax: 'Steuerfuss',
    colResult: 'Rechnungsergebnis',
    colDocs: 'Dokumente',
    showAll: 'Alle {count} Gemeinden anzeigen',
    showLess: 'Weniger anzeigen'
  },
  fr: {
    title: '{name} : procès-verbaux, budgets et finances des communes',
    byCanton: 'Communes par canton',
    byName: 'Classées par nom.',
    financesTitle: 'Taux d’imposition et comptes',
    financesSummary: '{count} communes avec chiffres financiers extraits',
    medianTax: 'Médiane cantonale : {median}',
    splitSchoolNote:
      'Remarque : dans les communes dotées d’une commune scolaire séparée, le taux imprimé au budget ne couvre que la commune politique.',
    colCommune: 'Commune',
    colTax: 'Taux d’imposition',
    colResult: 'Résultat des comptes',
    colDocs: 'Documents',
    showAll: 'Afficher les {count} communes',
    showLess: 'Afficher moins'
  },
  it: {
    title: '{name}: verbali, preventivi e finanze dei comuni',
    byCanton: 'Comuni per cantone',
    byName: 'Ordinati per nome.',
    financesTitle: 'Moltiplicatori d’imposta e consuntivi',
    financesSummary: '{count} comuni con cifre finanziarie estratte',
    medianTax: 'Mediana cantonale: {median}',
    splitSchoolNote:
      'Nota: nei comuni con un comune scolastico separato, il moltiplicatore indicato nel preventivo riguarda solo il comune politico.',
    colCommune: 'Comune',
    colTax: 'Moltiplicatore',
    colResult: 'Risultato del consuntivo',
    colDocs: 'Documenti',
    showAll: 'Mostra tutti i {count} comuni',
    showLess: 'Mostra meno'
  },
  en: {
    title: '{name}: minutes, budgets and finances of the municipalities',
    byCanton: 'Municipalities by canton',
    byName: 'Sorted by name.',
    financesTitle: 'Tax rates and accounts',
    financesSummary: '{count} municipalities with extracted financial figures',
    medianTax: 'Canton median tax rate: {median}',
    splitSchoolNote:
      'Note: in municipalities with separate school districts, the rate printed in the budget covers only the political municipality.',
    colCommune: 'Municipality',
    colTax: 'Tax rate',
    colResult: 'Result of the accounts',
    colDocs: 'Documents',
    showAll: 'Show all {count} municipalities',
    showLess: 'Show fewer'
  }
};
