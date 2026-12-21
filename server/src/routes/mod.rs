//! HTTP routes, one handler per endpoint, grouped by area. Handlers parse and validate
//! parameters, call one query function in `db` and return JSON.

mod ask;
mod communes;
mod documents;
mod fulltext;
mod openapi;
mod pages;

use axum::Router;
use axum::extract::DefaultBodyLimit;
use axum::extract::{Path, State};
use axum::routing::{get, post};

use crate::AppState;
use crate::error::ApiError;
use crate::site::{Lang, localized_path};

pub fn router() -> Router<AppState> {
    let mut router = Router::new()
        .route("/api/communes", get(communes::list))
        .route("/api/communes/{bfs_id}", get(communes::detail))
        .route("/api/communes/{bfs_id}/finances", get(communes::finances))
        .route(
            "/api/cantons/{code}/finances",
            get(communes::canton_finances),
        )
        .route("/api/register", get(communes::register))
        .route("/api/documents", get(documents::list))
        .route("/api/documents/{sha256}", get(documents::get))
        .route("/api/documents/{sha256}/pages", get(fulltext::pages))
        .route("/api/pages", get(fulltext::search))
        .route("/api/runs", get(documents::runs))
        .route("/api/releases", get(documents::releases))
        .route("/api/openapi.json", get(openapi::spec))
        // the operator's usage report: needs a token, not part of the public API
        .route("/api/usage", get(crate::usage::report))
        .route("/api/usage/questions", get(crate::usage::questions))
        .route("/api/usage/steps", get(crate::usage::steps))
        // a visit's steps from the front end (usage.rs)
        .route(
            "/api/beacon",
            post(crate::usage::beacon).layer(DefaultBodyLimit::max(2048)),
        )
        // the chatbot
        .route("/api/ask", post(ask::ask))
        .route("/api/ask/challenge", get(ask::challenge))
        .route("/api/{*rest}", get(not_found))
        .route("/original/{sha256}", get(documents::original))
        .route("/robots.txt", get(pages::robots))
        .route("/sitemap.xml", get(pages::sitemap))
        .route("/llms.txt", get(pages::llms))
        .route("/", get(pages::root));
    // the pages crawlers read, in each language; the front end serves every other path
    for lang in Lang::ALL {
        let base = format!("/{}", lang.code());
        router = router
            .route(
                &base,
                get(move |State(s): State<AppState>| pages::home(s, lang)),
            )
            .route(
                &format!("{base}/gemeinden/{{id}}"),
                get(move |State(s): State<AppState>, Path(id): Path<String>| {
                    pages::commune(s, lang, id)
                }),
            )
            .route(
                &format!("{base}/gemeinden/{{id}}/feed.xml"),
                get(move |State(s): State<AppState>, Path(id): Path<String>| {
                    pages::commune_feed(s, lang, id)
                }),
            )
            .route(
                &format!("{base}/gemeinden/{{id}}/{{tab}}"),
                get(
                    move |State(s): State<AppState>, Path((id, tab)): Path<(String, String)>| {
                        pages::commune_tab(s, lang, id, tab)
                    },
                ),
            )
            .route(
                &format!("{base}/kantone/{{code}}"),
                get(move |State(s): State<AppState>, Path(code): Path<String>| {
                    pages::canton(s, lang, code)
                }),
            )
            .route(
                &format!("{base}{}", localized_path(lang, "/ueber-uns")),
                get(move |State(s): State<AppState>| pages::about(s, lang)),
            )
            .route(
                &format!("{base}{}", localized_path(lang, "/datenschutz")),
                get(move |State(s): State<AppState>| pages::privacy(s, lang)),
            )
            .route(
                &format!("{base}{}", localized_path(lang, "/terms")),
                get(move |State(s): State<AppState>| pages::terms(s, lang)),
            )
            .route(
                &format!("{base}/suche"),
                get(move |State(s): State<AppState>| pages::search(s, lang)),
            )
            .route(
                &format!("{base}/api"),
                get(move |State(s): State<AppState>| pages::api(s, lang)),
            )
            .route(
                &format!("{base}{}", localized_path(lang, "/lizenzen")),
                get(move |State(s): State<AppState>| pages::licences(s, lang)),
            )
            .route(
                &format!("{base}/{{*rest}}"),
                get(move |State(s): State<AppState>, Path(rest): Path<String>| {
                    pages::missing(s, lang, rest)
                }),
            );
    }
    router
}

async fn not_found() -> ApiError {
    ApiError::not_found("Not Found")
}
