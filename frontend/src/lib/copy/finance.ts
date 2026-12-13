// Texts of the commune page's finances (FinanceTables.svelte, the tab finanzen and the overview).
// Row labels are the standard names of the Swiss harmonised accounting models (HRM2/MCH2/MCA2),
// not the labels the documents print.
import type { Lang } from '$lib/i18n';

type Texts = {
  title: string;
  status: string;
  note: string;
  view: string;
  oneYear: string;
  allYears: string;
  year: string;
  accounts: string; // {year}
  budget: string; // {year}
  inThousands: string;
  oneYearNote: string;
  allYearsNote: string;
  printed: string; // {printed}, {page}
  comparison: string;
  close: string;
  tables: {
    income: string;
    investment: string;
    balance: string;
    taxes: string;
    expenseByNature: string;
    revenueByNature: string;
    functions: string;
  };
  totalExpense: string;
  totalRevenue: string;
  functionColumns: { expense: string; revenue: string; net: string };
  hrm1: string;
  hrm2From: string; // {year}
  gaps: Record<string, string>;
  missing: string;
  keys: Record<string, string>;
  nature: Record<string, string>;
  functions: Record<string, string>;
  asData: string;
  overview: string;
  overviewResult: string; // {year}
  overviewTax: string; // {year}
  overviewLink: string;
};

export const finance: Record<Lang, Texts> = {
  de: {
    title: 'Finanzen',
    status: 'Maschinell gelesen, noch nicht von Hand geprüft',
    note: 'Aus den Budgets und Jahresrechnungen der Gemeinde, so wiedergegeben, wie sie gedruckt sind, von einem Sprachmodell gelesen und von einem Programm geprüft. Ganze Gemeinde, mit dem Vorzeichen des Ergebnisses: + Überschuss, − Defizit.',
    view: 'Ansicht',
    oneYear: 'Ein Jahr',
    allYears: 'Alle Jahre',
    year: 'Jahr',
    accounts: 'Rechnung {year}',
    budget: 'Budget {year}',
    inThousands: 'in Tausend CHF',
    oneYearNote:
      'Spalten wie in der Jahresrechnung: Rechnung, Budget, Vorjahr. Auf Tausend CHF gerundet; beim Darüberfahren oder Antippen einer Zahl erscheinen die gedruckte Zahl und ihre Seite, ein Klick öffnet das Dokument.',
    allYearsNote:
      'Die Rechnungen aller Jahre nebeneinander, auf Tausend CHF gerundet. Budgets zeigt die Ansicht „Ein Jahr“.',
    printed: 'gedruckt: {printed}, S. {page}',
    comparison: 'aus der Vergleichsspalte eines späteren Dokuments',
    close: 'Schliessen',
    tables: {
      income: 'Erfolgsrechnung',
      investment: 'Investitionen und Finanzierung',
      balance: 'Bilanz am 31. Dezember',
      taxes: 'Steuern',
      expenseByNature: 'Aufwand nach Sachgruppen',
      revenueByNature: 'Ertrag nach Sachgruppen',
      functions: 'Aufwand und Ertrag nach Aufgaben'
    },
    totalExpense: 'Total Aufwand',
    totalRevenue: 'Total Ertrag',
    functionColumns: { expense: 'Aufwand', revenue: 'Ertrag', net: 'Netto' },
    hrm1: 'Dieses Jahr ist nach HRM1 gerechnet: Die Sachgruppen sind anders nummeriert und erscheinen nicht neben den HRM2-Jahren.',
    hrm2From: 'Nach HRM2 ab {year}.',
    gaps: {
      no_summary: 'Die Dokumente drucken keine Übersicht.',
      unreadable: 'Das Dokument ist ein unlesbarer Scan.',
      other_entity: 'Die Dokumente gehören einer anderen Körperschaft.',
      not_financial: 'Kein Finanzdokument.'
    },
    missing: 'Für dieses Jahr gibt es keine Zahlen.',
    keys: {
      expense: 'Aufwand',
      revenue: 'Ertrag',
      stage_activity: 'Ergebnis aus betrieblicher Tätigkeit',
      stage_finance: 'Ergebnis aus Finanzierung',
      stage_ordinary: 'Operatives Ergebnis',
      stage_extraordinary: 'Ausserordentliches Ergebnis',
      result: 'Gesamtergebnis',
      result_general: 'davon Allgemeiner Haushalt',
      invest_out: 'Investitionsausgaben',
      invest_in: 'Investitionseinnahmen',
      invest_net: 'Nettoinvestitionen',
      self_financing: 'Selbstfinanzierung',
      financing_result: 'Finanzierungsergebnis',
      tax_rate: 'Steuerfuss',
      assets_financial: 'Finanzvermögen',
      assets_admin: 'Verwaltungsvermögen',
      balance_total: 'Bilanzsumme',
      liabilities: 'Fremdkapital',
      equity: 'Eigenkapital',
      net_debt: 'Nettoschuld'
    },
    nature: {
      n30: 'Personalaufwand',
      n31: 'Sach- und übriger Betriebsaufwand',
      n33: 'Abschreibungen Verwaltungsvermögen',
      n34: 'Finanzaufwand',
      n35: 'Einlagen in Fonds und Spezialfinanzierungen',
      n36: 'Transferaufwand',
      n37: 'Durchlaufende Beiträge',
      n38: 'Ausserordentlicher Aufwand',
      n39: 'Interne Verrechnungen',
      n40: 'Fiskalertrag',
      n41: 'Regalien und Konzessionen',
      n42: 'Entgelte',
      n43: 'Verschiedene Erträge',
      n44: 'Finanzertrag',
      n45: 'Entnahmen aus Fonds und Spezialfinanzierungen',
      n46: 'Transferertrag',
      n47: 'Durchlaufende Beiträge',
      n48: 'Ausserordentlicher Ertrag',
      n49: 'Interne Verrechnungen'
    },
    functions: {
      f0: 'Allgemeine Verwaltung',
      f1: 'Öffentliche Ordnung und Sicherheit',
      f2: 'Bildung',
      f3: 'Kultur, Sport und Freizeit',
      f4: 'Gesundheit',
      f5: 'Soziale Sicherheit',
      f6: 'Verkehr',
      f7: 'Umweltschutz und Raumordnung',
      f8: 'Volkswirtschaft',
      f9: 'Finanzen und Steuern'
    },
    asData: 'Als Daten',
    overview: 'Finanzen',
    overviewResult: 'Gesamtergebnis {year}',
    overviewTax: 'Steuerfuss {year}',
    overviewLink: 'Alle Finanzzahlen'
  },
  fr: {
    title: 'Finances',
    status: 'Lu par une machine, pas encore vérifié à la main',
    note: 'Tirés des budgets et des comptes de la commune, reproduits tels qu’imprimés, lus par un modèle de langage et vérifiés par un programme. Commune entière, avec le signe du résultat : + excédent, − déficit.',
    view: 'Affichage',
    oneYear: 'Une année',
    allYears: 'Toutes les années',
    year: 'Année',
    accounts: 'Comptes {year}',
    budget: 'Budget {year}',
    inThousands: 'en milliers de CHF',
    oneYearNote:
      'Colonnes comme dans les comptes : comptes, budget, année précédente. Arrondi au millier de francs ; survoler ou toucher un nombre montre le nombre imprimé et sa page, un clic ouvre le document.',
    allYearsNote:
      'Les comptes de toutes les années côte à côte, arrondis au millier de francs. Les budgets figurent dans l’affichage « Une année ».',
    printed: 'imprimé : {printed}, p. {page}',
    comparison: 'tiré de la colonne de comparaison d’un document ultérieur',
    close: 'Fermer',
    tables: {
      income: 'Compte de résultats',
      investment: 'Investissements et financement',
      balance: 'Bilan au 31 décembre',
      taxes: 'Impôts',
      expenseByNature: 'Charges par nature',
      revenueByNature: 'Revenus par nature',
      functions: 'Charges et revenus par fonction'
    },
    totalExpense: 'Total des charges',
    totalRevenue: 'Total des revenus',
    functionColumns: { expense: 'Charges', revenue: 'Revenus', net: 'Net' },
    hrm1: 'Cette année est tenue selon le MCH1 : les natures sont numérotées autrement et ne figurent pas à côté des années MCH2.',
    hrm2From: 'Selon le MCH2 dès {year}.',
    gaps: {
      no_summary: 'Les documents n’impriment pas de récapitulatif.',
      unreadable: 'Le document est un scan illisible.',
      other_entity: 'Les documents appartiennent à une autre collectivité.',
      not_financial: 'Pas un document financier.'
    },
    missing: 'Pas de chiffres pour cette année.',
    keys: {
      expense: 'Charges',
      revenue: 'Revenus',
      stage_activity: 'Résultat de l’activité d’exploitation',
      stage_finance: 'Résultat provenant de financements',
      stage_ordinary: 'Résultat opérationnel',
      stage_extraordinary: 'Résultat extraordinaire',
      result: 'Résultat total',
      result_general: 'dont budget général',
      invest_out: 'Dépenses d’investissement',
      invest_in: 'Recettes d’investissement',
      invest_net: 'Investissements nets',
      self_financing: 'Autofinancement',
      financing_result: 'Résultat de financement',
      tax_rate: 'Coefficient d’impôt',
      assets_financial: 'Patrimoine financier',
      assets_admin: 'Patrimoine administratif',
      balance_total: 'Total du bilan',
      liabilities: 'Capitaux de tiers',
      equity: 'Capital propre',
      net_debt: 'Dette nette'
    },
    nature: {
      n30: 'Charges de personnel',
      n31: 'Charges de biens et services et autres charges d’exploitation',
      n33: 'Amortissements du patrimoine administratif',
      n34: 'Charges financières',
      n35: 'Attributions aux fonds et financements spéciaux',
      n36: 'Charges de transfert',
      n37: 'Subventions redistribuées',
      n38: 'Charges extraordinaires',
      n39: 'Imputations internes',
      n40: 'Revenus fiscaux',
      n41: 'Patentes et concessions',
      n42: 'Taxes',
      n43: 'Revenus divers',
      n44: 'Revenus financiers',
      n45: 'Prélèvements sur les fonds et financements spéciaux',
      n46: 'Revenus de transfert',
      n47: 'Subventions à redistribuer',
      n48: 'Revenus extraordinaires',
      n49: 'Imputations internes'
    },
    functions: {
      f0: 'Administration générale',
      f1: 'Ordre et sécurité publics',
      f2: 'Formation',
      f3: 'Culture, sport et loisirs',
      f4: 'Santé',
      f5: 'Sécurité sociale',
      f6: 'Transports',
      f7: 'Protection de l’environnement et aménagement du territoire',
      f8: 'Économie publique',
      f9: 'Finances et impôts'
    },
    asData: 'En données',
    overview: 'Finances',
    overviewResult: 'Résultat total {year}',
    overviewTax: 'Coefficient d’impôt {year}',
    overviewLink: 'Tous les chiffres financiers'
  },
  it: {
    title: 'Finanze',
    status: 'Letto da una macchina, non ancora verificato a mano',
    note: 'Dai preventivi e dai consuntivi del comune, riportati come stampati, letti da un modello linguistico e verificati da un programma. Intero comune, con il segno del risultato: + avanzo, − disavanzo.',
    view: 'Vista',
    oneYear: 'Un anno',
    allYears: 'Tutti gli anni',
    year: 'Anno',
    accounts: 'Consuntivo {year}',
    budget: 'Preventivo {year}',
    inThousands: 'in migliaia di CHF',
    oneYearNote:
      'Colonne come nel consuntivo: consuntivo, preventivo, anno precedente. Arrotondato alle migliaia di franchi; passando su un numero o toccandolo appaiono il numero stampato e la pagina, un clic apre il documento.',
    allYearsNote:
      'I consuntivi di tutti gli anni affiancati, arrotondati alle migliaia di franchi. I preventivi sono nella vista «Un anno».',
    printed: 'stampato: {printed}, p. {page}',
    comparison: 'dalla colonna di confronto di un documento successivo',
    close: 'Chiudi',
    tables: {
      income: 'Conto economico',
      investment: 'Investimenti e finanziamento',
      balance: 'Bilancio al 31 dicembre',
      taxes: 'Imposte',
      expenseByNature: 'Spese per genere',
      revenueByNature: 'Ricavi per genere',
      functions: 'Spese e ricavi per funzione'
    },
    totalExpense: 'Totale spese',
    totalRevenue: 'Totale ricavi',
    functionColumns: { expense: 'Spese', revenue: 'Ricavi', net: 'Netto' },
    hrm1: 'Questo anno è tenuto secondo il MCA1: i generi sono numerati diversamente e non figurano accanto agli anni MCA2.',
    hrm2From: 'Secondo il MCA2 dal {year}.',
    gaps: {
      no_summary: 'I documenti non stampano un riepilogo.',
      unreadable: 'Il documento è una scansione illeggibile.',
      other_entity: 'I documenti appartengono a un altro ente.',
      not_financial: 'Non è un documento finanziario.'
    },
    missing: 'Nessuna cifra per questo anno.',
    keys: {
      expense: 'Spese',
      revenue: 'Ricavi',
      stage_activity: 'Risultato operativo',
      stage_finance: 'Risultato finanziario',
      stage_ordinary: 'Risultato ordinario',
      stage_extraordinary: 'Risultato straordinario',
      result: 'Risultato totale d’esercizio',
      result_general: 'di cui gestione generale',
      invest_out: 'Uscite per investimenti',
      invest_in: 'Entrate per investimenti',
      invest_net: 'Investimenti netti',
      self_financing: 'Autofinanziamento',
      financing_result: 'Risultato di finanziamento',
      tax_rate: 'Moltiplicatore d’imposta',
      assets_financial: 'Beni patrimoniali',
      assets_admin: 'Beni amministrativi',
      balance_total: 'Totale di bilancio',
      liabilities: 'Capitale di terzi',
      equity: 'Capitale proprio',
      net_debt: 'Debito netto'
    },
    nature: {
      n30: 'Spese per il personale',
      n31: 'Spese per beni e servizi e altre spese d’esercizio',
      n33: 'Ammortamenti beni amministrativi',
      n34: 'Spese finanziarie',
      n35: 'Versamenti in fondi e finanziamenti speciali',
      n36: 'Spese di trasferimento',
      n37: 'Contributi da riversare',
      n38: 'Spese straordinarie',
      n39: 'Addebiti interni',
      n40: 'Ricavi fiscali',
      n41: 'Regalie e concessioni',
      n42: 'Tasse',
      n43: 'Ricavi diversi',
      n44: 'Ricavi finanziari',
      n45: 'Prelevamenti da fondi e finanziamenti speciali',
      n46: 'Ricavi da trasferimento',
      n47: 'Contributi da riversare',
      n48: 'Ricavi straordinari',
      n49: 'Accrediti interni'
    },
    functions: {
      f0: 'Amministrazione generale',
      f1: 'Ordine pubblico e sicurezza',
      f2: 'Formazione',
      f3: 'Cultura, sport e tempo libero',
      f4: 'Sanità',
      f5: 'Sicurezza sociale',
      f6: 'Traffico',
      f7: 'Protezione dell’ambiente e pianificazione del territorio',
      f8: 'Economia pubblica',
      f9: 'Finanze e imposte'
    },
    asData: 'Come dati',
    overview: 'Finanze',
    overviewResult: 'Risultato totale {year}',
    overviewTax: 'Moltiplicatore d’imposta {year}',
    overviewLink: 'Tutte le cifre finanziarie'
  },
  en: {
    title: 'Finances',
    status: 'Read by machine, not yet checked by hand',
    note: 'From the commune’s budgets and accounts, as printed, read by a language model and checked by a program. Whole commune, with the sign of the result: + surplus, − deficit.',
    view: 'View',
    oneYear: 'One year',
    allYears: 'All years',
    year: 'Year',
    accounts: 'Accounts {year}',
    budget: 'Budget {year}',
    inThousands: 'in thousand CHF',
    oneYearNote:
      'Columns as in the accounts: accounts, budget, previous year. Rounded to thousands of francs; hovering over a number or tapping it shows the printed number and its page, a click opens the document.',
    allYearsNote:
      'The accounts of all years side by side, rounded to thousands of francs. Budgets are in the view “One year”.',
    printed: 'printed: {printed}, p. {page}',
    comparison: 'from the comparison column of a later document',
    close: 'Close',
    tables: {
      income: 'Income statement',
      investment: 'Investment and financing',
      balance: 'Balance sheet at 31 December',
      taxes: 'Taxes',
      expenseByNature: 'Expenses by nature',
      revenueByNature: 'Revenue by nature',
      functions: 'Expenses and revenue by function'
    },
    totalExpense: 'Total expenses',
    totalRevenue: 'Total revenue',
    functionColumns: { expense: 'Expenses', revenue: 'Revenue', net: 'Net' },
    hrm1: 'This year follows HRM1: its account groups are numbered differently and are not set beside the HRM2 years.',
    hrm2From: 'HRM2 from {year}.',
    gaps: {
      no_summary: 'The documents print no summary.',
      unreadable: 'The document is an unreadable scan.',
      other_entity: 'The documents belong to another body.',
      not_financial: 'Not a financial document.'
    },
    missing: 'No figures for this year.',
    keys: {
      expense: 'Expenses',
      revenue: 'Revenue',
      stage_activity: 'Operating result',
      stage_finance: 'Financial result',
      stage_ordinary: 'Result before extraordinary items',
      stage_extraordinary: 'Extraordinary result',
      result: 'Total result',
      result_general: 'of which general budget',
      invest_out: 'Capital expenditure',
      invest_in: 'Capital receipts',
      invest_net: 'Net investment',
      self_financing: 'Self-financing',
      financing_result: 'Financing result',
      tax_rate: 'Tax rate',
      assets_financial: 'Financial assets',
      assets_admin: 'Administrative assets',
      balance_total: 'Balance sheet total',
      liabilities: 'Liabilities',
      equity: 'Equity',
      net_debt: 'Net debt'
    },
    nature: {
      n30: 'Personnel expenses',
      n31: 'Goods, services and other operating expenses',
      n33: 'Depreciation of administrative assets',
      n34: 'Financial expenses',
      n35: 'Allocations to funds and special financing',
      n36: 'Transfer expenses',
      n37: 'Pass-through contributions',
      n38: 'Extraordinary expenses',
      n39: 'Internal charges',
      n40: 'Tax revenue',
      n41: 'Regalia and concessions',
      n42: 'Fees and charges',
      n43: 'Other revenue',
      n44: 'Financial revenue',
      n45: 'Withdrawals from funds and special financing',
      n46: 'Transfer revenue',
      n47: 'Pass-through contributions',
      n48: 'Extraordinary revenue',
      n49: 'Internal allocations'
    },
    functions: {
      f0: 'General administration',
      f1: 'Public order and safety',
      f2: 'Education',
      f3: 'Culture, sport and leisure',
      f4: 'Health',
      f5: 'Social security',
      f6: 'Transport',
      f7: 'Environment and spatial planning',
      f8: 'Economic affairs',
      f9: 'Finance and taxes'
    },
    asData: 'As data',
    overview: 'Finances',
    overviewResult: 'Total result {year}',
    overviewTax: 'Tax rate {year}',
    overviewLink: 'All financial figures'
  }
};
