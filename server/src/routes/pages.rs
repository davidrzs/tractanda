//! The pages search engines and AI assistants read (`site.rs`): `robots.txt`, `sitemap.xml`,
//! `llms.txt`, and the HTML of the start, commune, canton, about, privacy and search pages.

use axum::extract::State;
use axum::http::{HeaderMap, StatusCode, header};
use axum::response::{Html, IntoResponse, Redirect, Response};
use serde_json::json;

use crate::AppState;
use crate::db::pages;
use crate::error::ApiError;
use crate::site::{CITATION, Lang, Page, canton_name, canton_path, date, escape, localized_path};

const SOURCE: &str = "https://github.com/davidrzs/tractanda";
const DATASET: &str = "https://huggingface.co/datasets/davidrzs/tractanda";

pub async fn robots(State(state): State<AppState>) -> Response {
    let mut body = format!(
        "# Every crawler may read the pages: search engines, AI assistants and the crawlers that\n\
         # collect training data alike. The API, the MCP server and the links to the originals are\n\
         # for direct use, and search results are not pages. The whole archive, as open data:\n\
         # {DATASET}\n\
         User-agent: *\n"
    );
    for path in ["/api/", "/mcp", "/original/"] {
        body.push_str(&format!("Disallow: {path}\n"));
    }
    for lang in Lang::ALL {
        body.push_str(&format!("Disallow: /{}/suche\n", lang.code()));
    }
    body.push_str("Allow: /\n");
    if state.site.indexing {
        body.push_str(&format!(
            "\nSitemap: {}/sitemap.xml\n",
            state.site.public_url
        ));
    }
    text("text/plain; charset=utf-8", body)
}

/// Every page in every language: the start, about, privacy, API and licences pages, and every
/// commune and canton with documents once their pages may be indexed. One file holds at most
/// 50,000 addresses; past that the sitemap needs an index.
pub async fn sitemap(State(state): State<AppState>) -> Result<Response, ApiError> {
    let mut paths: Vec<String> = [
        "",
        "/ueber-uns",
        "/datenschutz",
        "/terms",
        "/api",
        "/lizenzen",
    ]
    .map(String::from)
    .to_vec();
    if state.site.index_communes {
        let communes = pages::sitemap(&state.db).await?;
        paths.extend(communes.iter().map(|id| format!("/gemeinden/{id}")));
        let cantons = pages::cantons_with_documents(&state.db).await?;
        paths.extend(cantons.iter().map(|code| canton_path(code)));
    }
    let mut xml = String::from(
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n\
         <urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n",
    );
    for path in &paths {
        for lang in Lang::ALL {
            xml.push_str(&format!(
                "<url><loc>{}</loc></url>\n",
                escape(&state.site.url(lang, path))
            ));
        }
    }
    xml.push_str("</urlset>\n");
    Ok(text("application/xml; charset=utf-8", xml))
}

/// A short Markdown guide for AI agents (llmstxt.org): what the archive is and how to query it.
pub async fn llms(State(state): State<AppState>) -> Result<Response, ApiError> {
    let t = pages::totals(&state.db).await?;
    let base = &state.site.public_url;
    let n = |v| Lang::De.number(v);
    let (text_tools, search) = if state.fulltext {
        (", `search_text`, `read_pages`", llms_search(base))
    } else {
        ("", String::new())
    };
    let body = format!(
        "# Tractanda\n\n\
         > Open archive of the documents Swiss municipalities publish on their websites: minutes, \
         decisions, budgets, accounts, vote results and other papers of communal assemblies, \
         parliaments and councils. Each file is listed once, with its title and a link to the \
         original on the commune's website. Free to use under CC0 1.0. Please cite it as: \
         {CITATION}\n\n\
         The archive lists {} documents from {} communes, each classified by a language model: \
         its title and body as printed, the kind of body, its date and years, its languages and \
         its sections (minutes, decisions, vote results, budget, accounts and others) with their \
         pages. No person has checked this classification yet. The archive is growing: a missing \
         document does not mean that a meeting did not take place.\n\n\
         ## Query it\n\n\
         - [MCP server]({base}/mcp): streamable HTTP, no key. Tools: `search_documents` (filters by \
         commune, section type, section family, body, year and title, with counts per value), \
         `get_document`, `list_communes` (by canton or name), `get_commune`{text_tools}.\n\
         - [JSON API]({SOURCE}/blob/main/server/API.md): for example \
         `{base}/api/documents?commune=261&section=budget`, `{base}/api/documents/{{sha256}}`, \
         `{base}/api/communes`; described in `{base}/api/openapi.json`.\n\n\
         {search}\
         ## Pages\n\n\
         - A commune: `{base}/de/gemeinden/{{BFS number}}`, also in French (`/fr/`) and Italian \
         (`/it/`).\n\
         - [Sitemap]({base}/sitemap.xml), [about]({base}/de/ueber-uns).\n\n\
         ## Code\n\n\
         - [Source code]({SOURCE}) (MIT)\n\
         - Contact: zdavid@ethz.ch\n",
        n(t.documents),
        n(t.communes),
    );
    Ok(text("text/markdown; charset=utf-8", body))
}

/// The part of `llms.txt` on the full-text search, for a server with the index.
fn llms_search(base: &str) -> String {
    format!(
        "## Search the text of the pages\n\n\
         - `{base}/api/pages?q=Kunstrasen*%20Kredit&canton=ZH` (MCP: `search_text`): the documents \
         whose pages hold every word, best first, each with its best pages as plain-text snippets \
         and a link to the file at that page. Each page is searched on its own. `\"a phrase\"` \
         must occur as written; `word*` matches the words that begin with it (at least 3 letters \
         before the `*`). There is no stemming, so German compounds and inflected forms need the \
         `*`: `Kunstrasen*` also finds `Kunstrasenplatz` and `Kunstrasens`. `OR` between words, \
         phrases or `(groups)`: either may occur; the words around it bind more tightly, so `a b \
         OR c` is `(a b) OR c`. `NEAR(a b, 20)`: at most 20 words apart (default 10). Operators \
         in capitals only. The documents are in German, French, Italian and Romansh, not \
         translated: join each language's words with `OR`, as `Kunstrasen* OR \"gazon \
         synthétique\"`. Case and accents do not matter. Refused with an error: a `*` other than \
         at the end of a word, `-word` and `NOT`. Filters: `commune` (BFS number), `canton`, \
         `year`, `from` and `to` (YYYY-MM-DD), `language` (de, fr, it, rm), `section` and \
         `family` (comma-separated lists), `exclude_section` and `exclude_family` (such as \
         `exclude_section=accounts,budget`), `body`, and `document` (a sha256: search inside one \
         document). `sort`: `relevance` (default), `newest` or `oldest`. `limit` up to 50, \
         `offset`, `pages_per_document` 1 to 20 (default 3), and `commune_facets` 0 to 3000 \
         (default 20): how many communes the commune facet lists.\n\
         - The search takes at most the first 20,000 matching pages (the best, or the newest or \
         oldest with `sort`). When more match, `capped` is true and `total` and the facets count \
         only those pages' documents: add a word or a filter.\n\
         - `{base}/api/documents/{{sha256}}/pages?from=1&to=10` (MCP: `read_pages`): the text of up \
         to 10 pages at a time. An `original_url` is a full link on {base} that redirects to the \
         commune's file at that page.\n\
         - The search covers the pages inside sections of these types: minutes, decisions, \
         vote_result, budget, accounts, proposal, invitation_agenda and member_request. It leaves \
         out bulletins and the documents of private bodies; pages without a text layer come in as \
         OCR reaches them.\n\
         - The text is machine-extracted (the PDF's text layer, or OCR) and no person has checked \
         it. Names, street addresses and e-mail addresses are replaced by `［name］`, `［address］` \
         and `［email］`, dates of birth and mobile numbers by `［date］` and `［phone］`, in \
         full-width brackets (U+FF3B and U+FF3D, not ASCII `[ ]`); titles write private names as \
         `[name]` in ASCII brackets. Cite the document and the page.\n\n"
    )
}

/// The front end chooses the language; the start page without one is the German one.
/// The start page in the browser's language (`Accept-Language`, in its order), German when it
/// names none of the site's.
pub async fn root(headers: HeaderMap) -> Response {
    let wanted = headers
        .get(header::ACCEPT_LANGUAGE)
        .and_then(|v| v.to_str().ok())
        .unwrap_or("");
    let lang = wanted
        .split(',')
        .filter_map(|part| part.split(';').next())
        .map(|tag| {
            tag.trim()
                .split('-')
                .next()
                .unwrap_or("")
                .to_ascii_lowercase()
        })
        .find_map(|code| Lang::ALL.into_iter().find(|l| l.code() == code))
        .unwrap_or(Lang::De);
    (
        [(header::VARY, "Accept-Language")],
        Redirect::temporary(&format!("/{}", lang.code())),
    )
        .into_response()
}

pub async fn home(state: AppState, lang: Lang) -> Result<Response, ApiError> {
    let w = lang.words();
    let t = pages::totals(&state.db).await?;
    let totals = fill(
        w.totals,
        &[
            ("documents", lang.number(t.documents)),
            ("communes", lang.number(t.communes)),
        ],
    );
    let mut facts = format!(
        "<h1>Tractanda</h1><p>{}</p><p>{}</p><h2>{}</h2><ul>",
        escape(w.site),
        escape(&totals),
        escape(w.cantons)
    );
    for code in pages::cantons_with_documents(&state.db).await? {
        facts.push_str(&format!(
            "<li><a href=\"/{}{}\">{}</a></li>",
            lang.code(),
            canton_path(&code),
            escape(canton_name(&code, lang).unwrap_or(&code))
        ));
    }
    facts.push_str(&format!("</ul><h2>{}</h2><ul>", escape(w.with_documents)));
    for c in pages::communes_with_documents(&state.db).await? {
        facts.push_str(&format!(
            "<li><a href=\"/{}/gemeinden/{}\">{} ({})</a></li>",
            lang.code(),
            c.bfs_id,
            escape(&c.name),
            escape(&c.canton)
        ));
    }
    facts.push_str(&format!(
        "</ul><p><a href=\"/{}{}\">{}</a> · <a href=\"/llms.txt\">llms.txt</a></p>",
        lang.code(),
        localized_path(lang, "/ueber-uns"),
        escape(w.about)
    ));
    let lab = json!({
        "@type": "Organization",
        "name": "AI & Economics Lab",
        "url": "https://ai-econ-lab.org/",
        "parentOrganization": {"@type": "Organization", "name": "ETH Zurich", "url": "https://ethz.ch"},
    });
    let mut dataset = json!({
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "Tractanda",
            "description": w.site,
            "url": state.site.url(lang, ""),
            "license": "https://creativecommons.org/publicdomain/zero/1.0/",
            "isAccessibleForFree": true,
            "inLanguage": ["de", "fr", "it"],
            "spatialCoverage": {"@type": "Place", "name": "Switzerland"},
            "creator": [
                {"@type": "Person", "name": "David Zollikofer", "url": "https://www.davidrzs.com/", "affiliation": lab},
                {"@type": "Person", "name": "Elliott Ash", "url": "https://elliottash.com/", "affiliation": lab},
            ],
            "sameAs": [SOURCE, DATASET],
            // the open data is published on Hugging Face; the API is closed to crawlers
            "includedInDataCatalog": {
                "@type": "DataCatalog",
                "name": "Hugging Face",
                "url": "https://huggingface.co/datasets",
            },
    });
    // the released version the site serves (`/api/releases`)
    let versions = crate::db::documents::releases(&state.db, state.fulltext).await?;
    if let Some(current) = versions
        .releases
        .iter()
        .find(|r| Some(&r.version) == versions.current.as_ref())
    {
        dataset["version"] = json!(current.version);
        dataset["dateModified"] = json!(current.date);
    }
    let page = Page {
        lang,
        path: String::new(),
        title: format!("Tractanda — {}", first_clause(w.site)),
        description: w.site.to_string(),
        json_ld: Some(dataset),
        facts,
        noindex: false,
    };
    Ok(html(&state, StatusCode::OK, &page).await)
}

/// A tab of a commune's page (its documents, its finances): the commune's page, whose canonical
/// address is the overview.
pub async fn commune_tab(
    state: AppState,
    lang: Lang,
    id: String,
    tab: String,
) -> Result<Response, ApiError> {
    if matches!(tab.as_str(), "dokumente" | "finanzen") {
        // Sub-tabs render the same SSR shell as the overview; keep them out of search indexes so
        // search engines always send visitors to the overview with its briefs and FAQPage JSON-LD.
        commune_page(state, lang, id, true).await
    } else {
        Ok(missing(state, lang, format!("gemeinden/{id}/{tab}")).await)
    }
}

/// Atom 1.0 feed of a commune's newest documents (`/{lang}/gemeinden/{id}/feed.xml` and
/// `/gemeinden/{id}/feed.xml`). Links go through `/original/{sha256}?commune={bfs_id}`, never
/// exposing raw municipal document URLs.
pub async fn commune_feed(state: AppState, lang: Lang, id: String) -> Result<Response, ApiError> {
    let found = match id.parse::<i64>() {
        Ok(bfs_id) if bfs_id > 0 => {
            pages::commune(&state.db, bfs_id, &state.site.public_url).await?
        }
        _ => None,
    };
    let Some((c, documents)) = found else {
        return Ok((StatusCode::NOT_FOUND, "Not Found").into_response());
    };
    let w = lang.words();
    let page_url = state.site.url(lang, &format!("/gemeinden/{}", c.bfs_id));
    let self_url = format!("{page_url}/feed.xml");
    let subtitle = fill(
        w.commune_line,
        &[
            ("name", c.name.clone()),
            ("canton", c.canton.clone()),
            ("documents", lang.number(c.documents)),
        ],
    );
    let updated = documents
        .items
        .iter()
        .filter_map(|d| {
            d.date
                .as_deref()
                .or(d.listing_date.as_deref())
                .or(Some(&d.first_seen))
        })
        .map(atom_timestamp)
        .max()
        .unwrap_or_else(|| "1970-01-01T00:00:00Z".to_string());

    let mut xml = format!(
        "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n\
         <feed xmlns=\"http://www.w3.org/2005/Atom\" xml:lang=\"{}\">\n\
         <id>{}</id>\n\
         <title>{} ({}) — Tractanda</title>\n\
         <subtitle>{}</subtitle>\n\
         <link rel=\"self\" type=\"application/atom+xml\" href=\"{}\"/>\n\
         <link rel=\"alternate\" type=\"text/html\" href=\"{}\"/>\n\
         <updated>{}</updated>\n",
        lang.code(),
        escape(&self_url),
        escape(&c.name),
        escape(&c.canton),
        escape(&subtitle),
        escape(&self_url),
        escape(&page_url),
        escape(&updated),
    );
    for d in &documents.items {
        let title = d.title.as_deref().unwrap_or(w.untitled);
        let entry_date = d
            .date
            .as_deref()
            .or(d.listing_date.as_deref())
            .unwrap_or(&d.first_seen);
        let mut summary_parts = Vec::new();
        if let Some(body) = d.body_name.as_deref().filter(|s| !s.is_empty()) {
            summary_parts.push(body.to_string());
        }
        let kinds: Vec<&str> = d.sections.iter().map(|s| s.section_type.as_str()).collect();
        if !kinds.is_empty() {
            summary_parts.push(kinds.join(", "));
        }
        if let Some(pages) = d.page_count {
            summary_parts.push(format!("{pages} p."));
        }
        let link = format!("{}?commune={}", d.original_url, c.bfs_id);
        xml.push_str(&format!(
            "<entry>\n\
             <id>urn:tractanda:doc:{}</id>\n\
             <title>{}</title>\n\
             <link rel=\"alternate\" href=\"{}\"/>\n\
             <updated>{}</updated>\n",
            escape(&d.sha256),
            escape(title),
            escape(&link),
            escape(&atom_timestamp(entry_date)),
        ));
        if !summary_parts.is_empty() {
            xml.push_str(&format!(
                "<summary>{}</summary>\n",
                escape(&summary_parts.join(" · "))
            ));
        }
        xml.push_str("</entry>\n");
    }
    xml.push_str("</feed>\n");

    Ok((
        StatusCode::OK,
        [
            (header::CONTENT_TYPE, "application/atom+xml; charset=utf-8"),
            (header::CACHE_CONTROL, "public, max-age=3600"),
            (header::HeaderName::from_static("x-robots-tag"), "noindex"),
        ],
        xml,
    )
        .into_response())
}

/// Normalise an ISO date (`YYYY-MM-DD`) or timestamp into RFC 3339 UTC for Atom `<updated>`.
fn atom_timestamp(raw: &str) -> String {
    let trimmed = raw.trim();
    if trimmed.len() == 10 && trimmed.as_bytes()[4] == b'-' && trimmed.as_bytes()[7] == b'-' {
        format!("{trimmed}T00:00:00Z")
    } else if trimmed.contains('T') {
        trimmed.to_string()
    } else {
        "1970-01-01T00:00:00Z".to_string()
    }
}

pub async fn commune(state: AppState, lang: Lang, id: String) -> Result<Response, ApiError> {
    commune_page(state, lang, id, false).await
}

async fn commune_page(
    state: AppState,
    lang: Lang,
    id: String,
    force_noindex: bool,
) -> Result<Response, ApiError> {
    let path = format!("/gemeinden/{id}");
    let found = match id.parse::<i64>() {
        Ok(bfs_id) if bfs_id > 0 => {
            pages::commune(&state.db, bfs_id, &state.site.public_url).await?
        }
        _ => None,
    };
    let Some((c, documents)) = found else {
        return Ok(not_found(&state, lang, path).await);
    };
    let w = lang.words();
    let line = fill(
        w.commune_line,
        &[
            ("name", c.name.clone()),
            ("canton", c.canton.clone()),
            ("documents", lang.number(c.documents)),
        ],
    );
    let website = c.website.as_deref().filter(|w| !w.is_empty());
    let canton = canton_name(&c.canton, lang).unwrap_or(&c.canton);
    let mut facts = format!(
        "<h1>{}</h1><p>{}</p><p><a href=\"/{}{}\">{}</a></p>",
        escape(&c.name),
        escape(&line),
        lang.code(),
        canton_path(&c.canton),
        escape(canton)
    );
    if let Some(site) = website {
        facts.push_str(&format!(
            "<p><a href=\"{}\">{}</a></p>",
            escape(site),
            escape(w.website)
        ));
    }
    let brief = crate::db::communes::brief_for(&state.db, c.bfs_id, Some(lang.code())).await?;
    if let Some(brief) = &brief {
        let foreign = brief.language != lang.code();
        if foreign {
            facts.push_str(&format!("<div lang=\"{}\">", escape(&brief.language)));
        }
        if !brief.cards.is_empty() {
            facts.push_str("<ul>");
            for card in &brief.cards {
                facts.push_str(&format!(
                    "<li><strong>{} — {} ({})</strong>: {} (<a href=\"{}/original/{}?commune={}&amp;page={}\" rel=\"nofollow\">{}</a>)</li>",
                    escape(&card.metric),
                    escape(&card.title),
                    escape(&card.status),
                    escape(&card.text),
                    escape(&state.site.public_url),
                    escape(&card.sha256),
                    c.bfs_id,
                    card.page,
                    escape(&card.citation_label)
                ));
            }
            facts.push_str("</ul>");
        }
        if !brief.questions.is_empty() {
            facts.push_str("<dl>");
            for q in &brief.questions {
                facts.push_str(&format!(
                    "<dt>{}</dt><dd>{} (<a href=\"{}/original/{}?commune={}&amp;page={}\" rel=\"nofollow\">{}</a>)</dd>",
                    escape(&q.question),
                    escape(&q.answer),
                    escape(&state.site.public_url),
                    escape(&q.sha256),
                    c.bfs_id,
                    q.page,
                    escape(&q.citation_label)
                ));
            }
            facts.push_str("</dl>");
        }
        if foreign {
            facts.push_str("</div>");
        }
    }
    if !documents.facets.years.is_empty() {
        let years: Vec<String> = documents
            .facets
            .years
            .iter()
            .map(|y| {
                let year = y.value.map_or(w.no_year.to_string(), |v| v.to_string());
                format!("{year}: {}", lang.number(y.count))
            })
            .collect();
        facts.push_str(&format!(
            "<h2>{}</h2><p>{}</p>",
            escape(w.by_year),
            escape(&years.join(" · "))
        ));
    }
    if !documents.items.is_empty() {
        facts.push_str(&format!("<h2>{}</h2><ul>", escape(w.recent)));
        for d in &documents.items {
            let day = d.date.as_deref().or(d.listing_date.as_deref());
            facts.push_str(&format!(
                // nofollow: robots.txt keeps crawlers off /original/, this tells those that read links
                "<li>{}<a href=\"{}?commune={}\" rel=\"nofollow\">{}</a></li>",
                day.map(|day| format!("{}: ", date(day)))
                    .unwrap_or_default(),
                escape(&d.original_url),
                c.bfs_id,
                escape(d.title.as_deref().unwrap_or(w.untitled))
            ));
        }
        facts.push_str("</ul>");
    }
    let neighbours = pages::neighbours(&state.db, c.bfs_id, &c.canton, c.lat, c.lon, 6).await?;
    if !neighbours.is_empty() {
        facts.push_str(&format!("<h2>{}</h2><ul>", escape(w.neighbours)));
        for n in &neighbours {
            let label = if n.canton == c.canton {
                escape(&n.name)
            } else {
                format!("{} ({})", escape(&n.name), escape(&n.canton))
            };
            facts.push_str(&format!(
                "<li><a href=\"/{}/gemeinden/{}\">{}</a></li>",
                lang.code(),
                n.bfs_id,
                label
            ));
        }
        facts.push_str("</ul>");
    }
    let mut place = json!({
        "@context": "https://schema.org",
        "@type": "AdministrativeArea",
        "name": c.name,
        "identifier": {"@type": "PropertyValue", "propertyID": "BFS", "value": c.bfs_id},
        "containedInPlace": {
            "@type": "AdministrativeArea",
            "name": canton,
            "url": state.site.url(lang, &canton_path(&c.canton)),
        },
        "url": state.site.url(lang, &path),
    });
    if let Some(site) = website {
        place["sameAs"] = json!(site);
    }
    let json_ld = match brief
        .as_ref()
        .filter(|b| !b.questions.is_empty() && b.language == lang.code())
    {
        Some(b) => {
            let mut place_node = place;
            if let Some(obj) = place_node.as_object_mut() {
                obj.remove("@context");
            }
            let main_entity: Vec<_> = b
                .questions
                .iter()
                .map(|q| {
                    json!({
                        "@type": "Question",
                        "name": q.question,
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": q.answer,
                        }
                    })
                })
                .collect();
            json!({
                "@context": "https://schema.org",
                "@graph": [
                    place_node,
                    {
                        "@type": "FAQPage",
                        "mainEntity": main_entity,
                    }
                ]
            })
        }
        None => place,
    };
    // the span of years the documents concern, for the description in search results
    let known: Vec<i64> = documents
        .facets
        .years
        .iter()
        .filter_map(|y| y.value)
        .collect();
    let years = match (known.iter().min(), known.iter().max()) {
        (Some(first), Some(last)) if first < last => format!(" {first}–{last}"),
        (Some(year), _) => format!(" {year}"),
        _ => String::new(),
    };
    let description = if c.documents > 0 {
        fill(
            w.commune_description,
            &[
                ("name", c.name.clone()),
                ("canton", c.canton.clone()),
                ("years", years),
                ("documents", lang.number(c.documents)),
            ],
        )
    } else {
        line
    };
    let page = Page {
        lang,
        title: format!(
            "{} — Tractanda",
            fill(w.commune_title, &[("name", c.name.clone())])
        ),
        description,
        path,
        json_ld: Some(json_ld),
        facts,
        // a commune without documents has nothing to find yet; sub-tabs stay noindex so search
        // engines consolidate on the main overview URL
        noindex: force_noindex || !state.site.index_communes || c.documents == 0,
    };
    Ok(html(&state, StatusCode::OK, &page).await)
}

/// A canton: its communes with documents, each linked to its page. `code` is the canton's code in
/// lower case, as the links write it.
pub async fn canton(state: AppState, lang: Lang, code: String) -> Result<Response, ApiError> {
    let path = format!("/kantone/{code}");
    let name = canton_name(&code, lang).filter(|_| code.bytes().all(|b| b.is_ascii_lowercase()));
    let Some(name) = name else {
        return Ok(not_found(&state, lang, path).await);
    };
    let w = lang.words();
    let communes = pages::canton(&state.db, &code).await?;
    let with_documents: Vec<_> = communes.iter().filter(|c| c.documents > 0).collect();
    let values = [
        ("name", name.to_string()),
        ("communes", lang.number(with_documents.len() as i64)),
    ];
    let mut facts = format!(
        "<h1>{}</h1><p>{}</p>",
        escape(name),
        escape(&fill(w.canton_line, &values))
    );
    if !with_documents.is_empty() {
        facts.push_str(&format!("<h2>{}</h2><ul>", escape(w.communes)));
        for c in &with_documents {
            facts.push_str(&format!(
                "<li><a href=\"/{}/gemeinden/{}\">{}</a> ({})</li>",
                lang.code(),
                c.bfs_id,
                escape(&c.name),
                lang.number(c.documents)
            ));
        }
        facts.push_str("</ul>");
    }
    if let Some(cf) = crate::db::communes::canton_finances(&state.db, &code).await?
        && !cf.communes.is_empty()
    {
        facts.push_str(&format!("<h2>{}</h2><table><tbody>", escape(w.finances)));
        for c in &cf.communes {
            let tax = match (c.tax_rate, c.tax_rate_year) {
                (Some(r), Some(y)) => {
                    let s = if r.fract().abs() < 1e-9 {
                        format!("{}", r.round() as i64)
                    } else {
                        format!("{r:.2}")
                    };
                    format!("{s} ({y})")
                }
                _ => String::new(),
            };
            let res = match (c.result, c.result_year) {
                (Some(v), Some(y)) => format!("{} CHF ({y})", lang.number(v.round() as i64)),
                _ => String::new(),
            };
            facts.push_str(&format!(
                "<tr><td><a href=\"/{}/gemeinden/{}/finanzen\">{}</a></td><td>{}</td><td>{}</td></tr>",
                lang.code(),
                c.bfs_id,
                escape(&c.name),
                escape(&tax),
                escape(&res)
            ));
        }
        facts.push_str("</tbody></table>");
    }
    let page = Page {
        lang,
        title: format!("{} — Tractanda", fill(w.canton_title, &values)),
        description: fill(w.canton_description, &values),
        json_ld: Some(json!({
            "@context": "https://schema.org",
            "@type": "AdministrativeArea",
            "name": name,
            "identifier": code.to_ascii_uppercase(),
            "containedInPlace": {"@type": "Country", "name": "Switzerland"},
            "url": state.site.url(lang, &path),
        })),
        path,
        facts,
        // like a commune's page: nothing to find without documents
        noindex: !state.site.index_communes || with_documents.is_empty(),
    };
    Ok(html(&state, StatusCode::OK, &page).await)
}

pub async fn about(state: AppState, lang: Lang) -> Response {
    let w = lang.words();
    let page = Page {
        lang,
        path: "/ueber-uns".to_string(),
        title: format!("{} — Tractanda", w.about),
        description: w.about_text.to_string(),
        json_ld: None,
        facts: format!(
            "<h1>{}</h1><p>{}</p><p>{}</p><p><a href=\"{SOURCE}\">GitHub</a></p>",
            escape(w.about),
            escape(w.about_text),
            escape(w.site)
        ),
        noindex: false,
    };
    html(&state, StatusCode::OK, &page).await
}

pub async fn privacy(state: AppState, lang: Lang) -> Response {
    let w = lang.words();
    let page = Page {
        lang,
        path: "/datenschutz".to_string(),
        title: format!("{} — Tractanda", w.privacy),
        description: w.privacy_text.to_string(),
        json_ld: None,
        facts: format!(
            "<h1>{}</h1><p>{}</p><p><a href=\"mailto:zdavid@ethz.ch\">zdavid@ethz.ch</a></p>",
            escape(w.privacy),
            escape(w.privacy_text)
        ),
        noindex: false,
    };
    html(&state, StatusCode::OK, &page).await
}

pub async fn terms(state: AppState, lang: Lang) -> Response {
    let w = lang.words();
    let page = Page {
        lang,
        path: "/terms".to_string(),
        title: format!("{} — Tractanda", w.terms),
        description: w.terms_text.to_string(),
        json_ld: None,
        facts: format!(
            "<h1>{}</h1><p>{}</p><p><a href=\"/{}{}\">{}</a> · \
             <a href=\"/{}{}\">{}</a> · <a href=\"mailto:zdavid@ethz.ch\">zdavid@ethz.ch</a></p>",
            escape(w.terms),
            escape(w.terms_text),
            lang.code(),
            localized_path(lang, "/datenschutz"),
            escape(w.privacy),
            lang.code(),
            localized_path(lang, "/lizenzen"),
            escape(w.licences),
        ),
        noindex: false,
    };
    html(&state, StatusCode::OK, &page).await
}

pub async fn api(state: AppState, lang: Lang) -> Response {
    let w = lang.words();
    let base = &state.site.public_url;
    let page = Page {
        lang,
        path: "/api".to_string(),
        title: format!("{} — Tractanda", w.api),
        description: w.api_text.to_string(),
        json_ld: None,
        facts: format!(
            "<h1>{}</h1><p>{}</p><ul><li><a href=\"{base}/llms.txt\">llms.txt</a></li>\
             <li><a href=\"{base}/api/openapi.json\">OpenAPI</a></li><li>MCP: {base}/mcp</li></ul>",
            escape(w.api),
            escape(w.api_text),
        ),
        noindex: false,
    };
    html(&state, StatusCode::OK, &page).await
}

pub async fn licences(state: AppState, lang: Lang) -> Response {
    let w = lang.words();
    let page = Page {
        lang,
        path: "/lizenzen".to_string(),
        title: format!("{} — Tractanda", w.licences),
        description: w.licences_text.to_string(),
        json_ld: None,
        facts: format!(
            "<h1>{}</h1><p>{}</p><p><a href=\"{SOURCE}\">GitHub</a> · \
             <a href=\"{DATASET}\">Hugging Face</a></p>",
            escape(w.licences),
            escape(w.licences_text),
        ),
        noindex: false,
    };
    html(&state, StatusCode::OK, &page).await
}

/// A path under a language that is no page: the front end shows its error page, with status 404.
pub async fn missing(state: AppState, lang: Lang, rest: String) -> Response {
    not_found(&state, lang, format!("/{rest}")).await
}

/// Search results are never indexed: the page carries only its title.
pub async fn search(state: AppState, lang: Lang) -> Response {
    let w = lang.words();
    let page = Page {
        lang,
        path: "/suche".to_string(),
        title: format!("{} — Tractanda", w.search),
        description: w.site.to_string(),
        json_ld: None,
        facts: format!("<h1>{}</h1>", escape(w.search)),
        noindex: true,
    };
    html(&state, StatusCode::OK, &page).await
}

async fn not_found(state: &AppState, lang: Lang, path: String) -> Response {
    let page = Page {
        lang,
        path,
        title: "Tractanda".to_string(),
        description: lang.words().site.to_string(),
        json_ld: None,
        facts: String::new(),
        noindex: true,
    };
    html(state, StatusCode::NOT_FOUND, &page).await
}

async fn html(state: &AppState, status: StatusCode, page: &Page) -> Response {
    let shell = state.site.shell().await;
    (status, Html(state.site.render(&shell, page))).into_response()
}

fn text(content_type: &'static str, body: String) -> Response {
    ([(header::CONTENT_TYPE, content_type)], body).into_response()
}

/// `{key}` in `template` replaced by the values.
fn fill(template: &str, values: &[(&str, String)]) -> String {
    values
        .iter()
        .fold(template.to_string(), |text, (key, value)| {
            text.replace(&format!("{{{key}}}"), value)
        })
}

/// The text before the first colon: the start page's title.
fn first_clause(text: &str) -> &str {
    text.split([':', '：']).next().unwrap_or(text).trim()
}

#[cfg(test)]
mod tests {
    use super::{fill, first_clause};

    #[test]
    fn helpers() {
        assert_eq!(
            fill("{a} und {b}", &[("a", "1".into()), ("b", "2".into())]),
            "1 und 2"
        );
        assert_eq!(first_clause("Offenes Archiv: Protokolle"), "Offenes Archiv");
    }
}
