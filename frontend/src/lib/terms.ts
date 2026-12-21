// Terms of use (/de/nutzungsbedingungen, /fr/conditions, /it/condizioni, /en/terms).
// Applies to the website, the JSON API and the MCP server.
import type { Lang } from '$lib/i18n';

type Section = { title: string; paragraphs: string[] };
export const terms: Record<
  Lang,
  {
    title: string;
    updated: string;
    intro: string;
    sections: Section[];
    privacyLink: string;
    licencesLink: string;
    contact: string;
  }
> = {
  de: {
    title: 'Nutzungsbedingungen',
    updated: 'Stand: 21. Dezember 2026',
    intro:
      'Diese Bedingungen gelten für die Nutzung der Website von Tractanda, der öffentlichen JSON-API und des MCP-Servers.',
    sections: [
      {
        title: 'Anbieter und Zweck',
        paragraphs: [
          'Tractanda ist ein unabhängiges, nicht-kommerzielles Open-Science-Projekt im AI & Economics Lab der ETH Zürich. Es steht in keiner Verbindung zu einer Schweizer Gemeinde, einem Kanton oder einer Bundesbehörde.',
          'Das Angebot macht öffentlich zugängliche Dokumente Schweizer Gemeinden auffindbar und verlinkt auf die Originaldateien auf den Websites der Gemeinden.'
        ]
      },
      {
        title: 'Keine Gewähr — massgeblich ist das Original',
        paragraphs: [
          'Titel, Daten, Gremien, Einordnungen, ausgelesene Seitentexte (Textschicht und Texterkennung), Finanzzahlen sowie maschinell erstellte Zusammenfassungen und Antworten stammen aus automatischen Verfahren und wurden nicht von Hand geprüft. Sie können Fehler, Lücken oder Ungenauigkeiten enthalten.',
          'Die Abdeckung ist von Gemeinde zu Gemeinde unterschiedlich und wächst laufend; ein fehlender Treffer bedeutet nicht, dass kein entsprechendes Dokument besteht. Massgeblich ist immer das Originaldokument der Gemeinde.',
          'Die Inhalte stellen keine Rechts-, Finanz- oder Behördenauskunft dar. Website, API und MCP-Server werden kostenlos und ohne Gewähr für Richtigkeit, Vollständigkeit oder unterbrechungsfreie Verfügbarkeit bereitgestellt.'
        ]
      },
      {
        title: 'Lizenzen und Weiterverwendung',
        paragraphs: [
          'Die von Tractanda erstellten Metadaten, Einordnungen und anonymisierten Textauszüge stehen unter CC0 1.0 (gemeinfrei); der Quellcode steht unter der MIT-Lizenz. Einzelheiten finden sich auf der Seite «Lizenzen und Dank».',
          'Für die verlinkten Originaldokumente auf den Websites der Gemeinden gelten die jeweiligen gesetzlichen Bestimmungen und Rechte der Gemeinden.'
        ]
      },
      {
        title: 'Nutzung von API und MCP-Server',
        paragraphs: [
          'Die JSON-API und der MCP-Server sind kostenlos, nur lesend und ohne Konto oder Schlüssel nutzbar. Sie dürfen für Forschung, Journalismus, eigene Werkzeuge und KI-Assistenten (wie Claude oder ChatGPT) verwendet werden.',
          'Nicht zulässig sind übermässige automatisierte Abfragen, die den Betrieb beeinträchtigen, das Umgehen von Schutz- oder Begrenzungsmechanismen sowie Versuche, geschwärzte Privatpersonen wieder zu identifizieren. Für vollständige Datenabzüge sind die veröffentlichten Datensatz-Releases zu nutzen statt die API systematisch auszulesen.',
          'Wir behalten uns vor, missbräuchliche Zugriffe zu drosseln oder zu sperren sowie Schnittstellen und Funktionen jederzeit anzupassen oder einzustellen.'
        ]
      },
      {
        title: 'Datenschutz und Meldungen',
        paragraphs: [
          'Informationen zur Datenverarbeitung stehen in der Datenschutzerklärung.',
          'Wer einen Fehler oder Angaben zu einer Privatperson findet, die nicht im Archiv erscheinen sollten, kann uns per E-Mail schreiben. Wir prüfen jede Meldung und entfernen oder korrigieren den Eintrag, wo nötig.'
        ]
      },
      {
        title: 'Anwendbares Recht',
        paragraphs: ['Es gilt Schweizer Recht unter Ausschluss der Kollisionsnormen.']
      }
    ],
    privacyLink: 'Datenschutzerklärung',
    licencesLink: 'Lizenzen und Dank',
    contact: 'E-Mail schreiben'
  },
  fr: {
    title: 'Conditions d’utilisation',
    updated: 'État au 21 décembre 2026',
    intro:
      'Les présentes conditions s’appliquent à l’utilisation du site Web de Tractanda, de l’API JSON publique et du serveur MCP.',
    sections: [
      {
        title: 'Exploitant et objet',
        paragraphs: [
          'Tractanda est un projet indépendant et non commercial de science ouverte mené à l’AI & Economics Lab de l’ETH Zurich. Il n’est affilié à aucune commune suisse, aucun canton ni aucune autorité fédérale.',
          'La plateforme permet de rechercher des documents publics des communes suisses et renvoie vers les fichiers originaux sur les sites des communes.'
        ]
      },
      {
        title: 'Absence de garantie — seul l’original fait foi',
        paragraphs: [
          'Les titres, dates, organes, classifications, textes de pages extraits (couche texte et reconnaissance optique), chiffres financiers ainsi que les résumés et réponses générés automatiquement proviennent de procédés automatisés et n’ont pas été vérifiés manuellement. Ils peuvent comporter des erreurs, des lacunes ou des imprécisions.',
          'La couverture varie selon les communes et s’enrichit continuellement ; l’absence de résultat ne prouve pas qu’aucun document n’existe. Seul le document original publié par la commune fait foi.',
          'Les contenus ne constituent pas un avis juridique, financier ou officiel. Le site, l’API et le serveur MCP sont fournis gratuitement et « en l’état », sans garantie d’exactitude, d’exhaustivité ni de disponibilité ininterrompue.'
        ]
      },
      {
        title: 'Licences et réutilisation',
        paragraphs: [
          'Les métadonnées, classifications et extraits textuels anonymisés produits par Tractanda sont publiés sous licence CC0 1.0 (domaine public) ; le code source est sous licence MIT. Les détails figurent sur la page « Licences et remerciements ».',
          'Les documents originaux liés sur les sites des communes restent soumis aux dispositions légales et aux droits des communes concernées.'
        ]
      },
      {
        title: 'Utilisation de l’API et du serveur MCP',
        paragraphs: [
          'L’API JSON et le serveur MCP sont gratuits, en lecture seule et accessibles sans compte ni clé. Ils peuvent être utilisés pour la recherche, le journalisme, des outils personnels et des assistants IA (tels que Claude ou ChatGPT).',
          'Sont interdits les requêtes automatisées excessives perturbant le service, le contournement des limites de débit ou des vérifications de sécurité, ainsi que toute tentative de réidentification de personnes privées anonymisées. Pour les téléchargements en masse, veuillez utiliser les versions publiées du jeu de données plutôt que d’aspirer l’API.',
          'Nous nous réservons le droit de limiter ou de bloquer tout accès abusif et de modifier ou d’interrompre des points d’accès à tout moment.'
        ]
      },
      {
        title: 'Protection des données et signalements',
        paragraphs: [
          'Le traitement des données est décrit dans la page « Protection des données ».',
          'Si vous constatez une erreur ou des informations concernant une personne privée qui ne devraient pas figurer dans l’archive, écrivez-nous par e-mail. Nous examinons chaque signalement et corrigeons ou retirons l’élément si nécessaire.'
        ]
      },
      {
        title: 'Droit applicable',
        paragraphs: ['Le droit suisse est applicable, à l’exclusion des règles de conflit de lois.']
      }
    ],
    privacyLink: 'Protection des données',
    licencesLink: 'Licences et remerciements',
    contact: 'Écrire un e-mail'
  },
  it: {
    title: 'Condizioni d’uso',
    updated: 'Stato: 21 dicembre 2026',
    intro:
      'Le presenti condizioni si applicano all’utilizzo del sito Web di Tractanda, dell’API JSON pubblica e del server MCP.',
    sections: [
      {
        title: 'Gestore e scopo',
        paragraphs: [
          'Tractanda è un progetto indipendente e non commerciale di scienza aperta dell’AI & Economics Lab del Politecnico federale di Zurigo (ETH). Non è affiliato ad alcun comune svizzero, cantone o autorità federale.',
          'Il servizio rende ricercabili i documenti pubblici dei comuni svizzeri e rimanda ai file originali sui siti Web dei comuni.'
        ]
      },
      {
        title: 'Esclusione di garanzia — fa stato l’originale',
        paragraphs: [
          'Titoli, date, organi, classificazioni, testi delle pagine estratti (livello testo e OCR), dati finanziari nonché sintesi e risposte generate automaticamente derivano da procedure automatizzate e non sono stati verificati manualmente. Possono contenere errori, lacune o imprecisioni.',
          'La copertura varia da comune a comune ed è in continua crescita; l’assenza di risultati non dimostra che un documento non esista. Fa sempre stato il documento originale pubblicato dal comune.',
          'I contenuti non costituiscono consulenza legale, finanziaria o ufficiale. Sito, API e server MCP sono forniti gratuitamente e «così come sono», senza alcuna garanzia di accuratezza, completezza o disponibilità continua.'
        ]
      },
      {
        title: 'Licenze e riutilizzo',
        paragraphs: [
          'I metadati, le classificazioni e gli estratti testuali anonimizzati prodotti da Tractanda sono rilasciati con licenza CC0 1.0 (pubblico dominio); il codice sorgente è pubblicato con licenza MIT. I dettagli figurano nella pagina «Licenze e ringraziamenti».',
          'Ai documenti originali collegati sui siti dei comuni si applicano le rispettive disposizioni di legge e i diritti dei comuni.'
        ]
      },
      {
        title: 'Uso dell’API e del server MCP',
        paragraphs: [
          'L’API JSON e il server MCP sono gratuiti, di sola lettura e utilizzabili senza account né chiave. Possono essere impiegati per ricerca, giornalismo, strumenti personali e assistenti IA (come Claude o ChatGPT).',
          'Non sono consentite richieste automatizzate eccessive che compromettano il servizio, l’elusione di limiti di frequenza o controlli di sicurezza, né tentativi di reidentificare persone private anonimizzate. Per scaricare grandi volumi di dati si prega di utilizzare le versioni pubblicate del dataset anziché interrogare sistematicamente l’API.',
          'Ci riserviamo il diritto di limitare o bloccare accessi abusivi e di modificare o sospendere endpoint in qualsiasi momento.'
        ]
      },
      {
        title: 'Protezione dei dati e segnalazioni',
        paragraphs: [
          'Il trattamento dei dati è descritto nella pagina «Protezione dei dati».',
          'Chi riscontra un errore o informazioni relative a una persona privata che non dovrebbero comparire nell’archivio può scriverci via e-mail. Esaminiamo ogni segnalazione e correggiamo o rimuoviamo il contenuto ove necessario.'
        ]
      },
      {
        title: 'Diritto applicabile',
        paragraphs: [
          'Si applica il diritto svizzero, con esclusione delle norme di diritto internazionale privato.'
        ]
      }
    ],
    privacyLink: 'Protezione dei dati',
    licencesLink: 'Licenze e ringraziamenti',
    contact: 'Scrivere un’e-mail'
  },
  en: {
    title: 'Terms of use',
    updated: 'As of 21 December 2026',
    intro:
      'These terms apply to the Tractanda website, the public JSON API and the MCP server.',
    sections: [
      {
        title: 'Operator and purpose',
        paragraphs: [
          'Tractanda is an independent, non-commercial open-science project at the AI & Economics Lab at ETH Zurich. It is not affiliated with any Swiss municipality, canton or federal authority.',
          'The service makes publicly accessible documents of Swiss municipalities searchable and links to the original files on the municipalities’ own websites.'
        ]
      },
      {
        title: 'No warranty — the original document is authoritative',
        paragraphs: [
          'Titles, dates, council bodies, document classifications, extracted page text (PDF text layer and OCR), financial figures and machine-written summaries or answers are produced automatically and have not been checked by hand. They may contain errors, omissions or inaccuracies.',
          'Coverage differs across municipalities and grows over time: no search result does not mean that no document exists. The original document published by the municipality is always authoritative.',
          'Nothing on Tractanda is legal, financial or official advice. The website, API and MCP server are provided free of charge and “as is”, without warranty of accuracy, completeness or uninterrupted availability.'
        ]
      },
      {
        title: 'Licences and reuse',
        paragraphs: [
          'The structured metadata, classifications and redacted text extracts produced by Tractanda are released under CC0 1.0 (public domain); the source code is released under the MIT Licence. See “Licences and thanks” for full details.',
          'The linked original PDF files remain subject to the statutory rules and rights of the publishing municipalities.'
        ]
      },
      {
        title: 'API and MCP server fair use',
        paragraphs: [
          'The JSON API and MCP server are free, strictly read-only and require no account or API key. You may use them for research, journalism, personal tools and AI assistants (such as Claude or ChatGPT).',
          'You may not place excessive automated load on the service, attempt to bypass rate limits or proof-of-work checks, or attempt to re-identify redacted private individuals. For bulk downloads, use the published dataset releases rather than scraping the API.',
          'We reserve the right to throttle or block abusive traffic and to change or discontinue endpoints at any time.'
        ]
      },
      {
        title: 'Privacy and takedown notices',
        paragraphs: [
          'Data handling is described in the Privacy policy.',
          'If you find an error or personal information about a private individual that should not appear in the archive, write to us by e-mail. We review every notice and correct or remove the entry where necessary.'
        ]
      },
      {
        title: 'Governing law',
        paragraphs: ['Swiss law applies, excluding conflict-of-law rules.']
      }
    ],
    privacyLink: 'Privacy policy',
    licencesLink: 'Licences and thanks',
    contact: 'Send an e-mail'
  }
};
