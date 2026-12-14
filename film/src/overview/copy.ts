import de from '../../public/overview/de/manifest.json';
import en from '../../public/overview/en/manifest.json';

export type Lang = 'de' | 'en';
export type SceneProps = {lang: Lang};

// where things stand on the stills (scripts/capture-overview.mjs)
export const site: Record<Lang, typeof de> = {de, en};

type Texts = {
  title: [string, string];
  lead: (communes: string) => string;
  legend: {shade: string; none: string; restricted: string; borders: string};
  search: [string, string];
  commune: [string, string];
  original: [string, string];
  finances: [string, string];
  mcp: [string, string];
  connect: string;
  question: string;
  answer: string;
  // commune, canton, what, how much, when: each from the page the MCP call found
  items: [string, string, string, string, string][];
  outro: string;
};

export const copy: Record<Lang, Texts> = {
  de: {
    title: ['Die Dokumente der', 'Schweizer Gemeinden'],
    lead: (n) =>
      `Protokolle, Beschlüsse, Budgets und Anträge aus über ${n} Gemeinden, durchsuchbar an einem Ort, mit Link zum Original.`,
    legend: {
      shade: 'Je kräftiger die Farbe, desto mehr Dokumente',
      none: 'Noch keine Dokumente',
      restricted: 'Sammlung teilweise eingeschränkt',
      borders: 'Grenzen: © swisstopo / swiss-maps',
    },
    search: ['Suchen', 'im Text der Dokumente, über alle Gemeinden'],
    commune: ['Eine Seite pro Gemeinde', 'mit den neuesten Entscheiden'],
    original: ['Immer mit Quelle', 'das Original auf der Website der Gemeinde'],
    finances: ['Finanzen', 'maschinell gelesen, vorerst in der Deutschschweiz'],
    mcp: ['JSON-API und MCP', 'Ein KI-Assistent durchsucht das Archiv direkt.'],
    connect: 'Das Archiv als MCP-Server in Claude Code einbinden:',
    question: 'Welche Gemeinden haben 2026 Geld für Photovoltaik auf eigenen Gebäuden bewilligt?',
    answer: 'Drei Beispiele aus den Protokollen:',
    items: [
      ['Zollikon', 'ZH', 'Schulanlage Rüterwis: Dach und Photovoltaik', "CHF 725'000", 'September 2026'],
      ['Lauterbrunnen', 'BE', 'Betriebsgebäude der ARA: Dach und Photovoltaik', "CHF 270'000", 'Juni 2026'],
      ['Schlieren', 'ZH', 'Asylunterkunft: Aufstockung und Photovoltaik', "CHF 2'160'000", 'Mai 2026'],
    ],
    outro: 'Die Schweiz. Gemeinde für Gemeinde.',
  },
  en: {
    title: ['The documents of', 'Swiss municipalities'],
    lead: (n) =>
      `Minutes, decisions, budgets and proposals from over ${n} municipalities, searchable in one place, with a link to the original.`,
    legend: {
      shade: 'The stronger the colour, the more documents',
      none: 'No documents yet',
      restricted: 'Collection partly restricted',
      borders: 'Borders: © swisstopo / swiss-maps',
    },
    search: ['Search', 'the text of the documents, across all municipalities'],
    commune: ['A page per municipality', 'with its latest decisions'],
    original: ['Always with its source', 'the original on the municipality’s website'],
    finances: ['Finances', 'read by machine, so far in German-speaking Switzerland'],
    mcp: ['JSON API and MCP', 'An AI assistant searches the archive directly.'],
    connect: 'Add the archive to Claude Code as an MCP server:',
    question: 'Which municipalities approved money for solar panels on their own buildings in 2026?',
    answer: 'Three examples from the minutes:',
    items: [
      ['Zollikon', 'ZH', 'Rüterwis school: roof and solar panels', "CHF 725'000", 'September 2026'],
      ['Lauterbrunnen', 'BE', 'Wastewater plant: roof and solar panels', "CHF 270'000", 'June 2026'],
      ['Schlieren', 'ZH', 'Asylum housing: extra storey and solar panels', "CHF 2'160'000", 'May 2026'],
    ],
    outro: 'Switzerland, municipality by municipality.',
  },
};
