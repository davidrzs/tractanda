// How to cite Tractanda, the one place the site keeps it. The server's llms.txt and MCP instructions
// (server/src/site.rs) and CITATION.cff give the same reference.
export const CITE = {
  lead: 'Zollikofer, D., & Ash, E. (2026).',
  title: 'Tractanda: An open archive of documents published by Swiss municipalities',
  tail: '[Data set]. https://www.tractanda.ch'
};
export const CITATION = `${CITE.lead} ${CITE.title} ${CITE.tail}`;
export const BIBTEX = `@misc{tractanda,
  author       = {Zollikofer, David and Ash, Elliott},
  title        = {Tractanda: An Open Archive of Documents Published by Swiss Municipalities},
  year         = {2026},
  howpublished = {\\url{https://www.tractanda.ch}},
  note         = {Data set}
}
`;
