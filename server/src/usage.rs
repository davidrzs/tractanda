//! In-house usage statistics in a separate SQLite file: daily aggregates per channel, route
//! template, bot flag and status, kept for good, with the names of recognised crawlers and the
//! domains of the sites that link to a page, which communes' pages browsers open, and who uses the
//! API (`api_clients`: per route, whether the site's own pages asked or a client directly, and the
//! kind of client). No raw paths, query strings, search terms, headers or IP addresses are stored. The daily visitor estimates keep an HMAC of address and browser
//! under a key that is replaced every day; once the day is over its key and its HMACs are deleted
//! and only their number stays. There are two estimates: clients that load a page, and browsers
//! that also run the front end (it asks for `/api/communes` on every page load), which tells
//! people apart from programs that only fetch HTML.
//!
//! What people do on the site comes from the front end itself (`POST /api/beacon`, `beacon`): a
//! visit's steps under an id the page draws at random and keeps in memory only, with fixed values
//! for everything else. Programs that do not run the front end never send them. A visit's steps are
//! kept for 90 days (`STEP_DAYS`), then only their daily counts.
//!
//! `GET /api/usage` reports these counts to the operator: it needs the token in `USAGE_TOKEN`
//! and is not part of the public API.

use std::net::{IpAddr, SocketAddr};
use std::path::Path;
use std::str::FromStr;
use std::time::{Duration, Instant};

use axum::Json;
use axum::body::Bytes;
use axum::extract::{ConnectInfo, MatchedPath, Request, State};
use axum::http::{HeaderMap, HeaderValue, Method, StatusCode, header};
use axum::middleware::Next;
use axum::response::{IntoResponse, Response};
use hmac::{Hmac, KeyInit, Mac};
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use sqlx::SqlitePool;
use sqlx::sqlite::{SqliteConnectOptions, SqlitePoolOptions};

use crate::AppState;
use crate::error::{ApiError, Query};

const SCHEMA: &str = "
CREATE TABLE IF NOT EXISTS totals (
    day TEXT, channel TEXT, route TEXT, bot INTEGER, status INTEGER,
    requests INTEGER NOT NULL, searches INTEGER NOT NULL,
    empty_searches INTEGER NOT NULL, duration_ms REAL NOT NULL,
    PRIMARY KEY (day, channel, route, bot, status)
);
CREATE TABLE IF NOT EXISTS visitors (day TEXT, token TEXT, PRIMARY KEY (day, token));
CREATE TABLE IF NOT EXISTS daily_keys (day TEXT PRIMARY KEY, secret BLOB);
CREATE TABLE IF NOT EXISTS daily_visitors (day TEXT PRIMARY KEY, visitors INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS browser_visitors (day TEXT, token TEXT, PRIMARY KEY (day, token));
CREATE TABLE IF NOT EXISTS daily_browser_visitors (day TEXT PRIMARY KEY, visitors INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS referrers (
    day TEXT, host TEXT, requests INTEGER NOT NULL, PRIMARY KEY (day, host)
);
CREATE TABLE IF NOT EXISTS bots (
    day TEXT, name TEXT, requests INTEGER NOT NULL, PRIMARY KEY (day, name)
);
CREATE TABLE IF NOT EXISTS communes (
    day TEXT, bfs_id INTEGER, requests INTEGER NOT NULL, PRIMARY KEY (day, bfs_id)
);
CREATE TABLE IF NOT EXISTS api_clients (
    day TEXT, route TEXT, source TEXT, client TEXT, requests INTEGER NOT NULL,
    searches INTEGER NOT NULL, empty_searches INTEGER NOT NULL,
    PRIMARY KEY (day, route, source, client)
);
CREATE TABLE IF NOT EXISTS steps (
    day TEXT, session TEXT, seq INTEGER, ms INTEGER, kind TEXT, page TEXT, commune INTEGER,
    detail TEXT, PRIMARY KEY (session, seq)
);
CREATE INDEX IF NOT EXISTS steps_day ON steps (day);
-- held only steps older than 90 days, so it was still empty when daily_visits replaced it
DROP TABLE IF EXISTS daily_sessions;
CREATE TABLE IF NOT EXISTS daily_visits (
    day TEXT PRIMARY KEY, sessions INTEGER NOT NULL, people INTEGER NOT NULL
);
-- A visit, by its first day. It counts as a person's when it lasted at least 1.5 seconds or opened
-- an original: crawlers that run the site's scripts load a page and leave within a second.
DROP VIEW IF EXISTS visits;
CREATE VIEW visits AS SELECT min(day) AS day, session, count(*) AS steps,
    max(ms) >= 1500 OR max(kind = 'open') AS person FROM steps GROUP BY session;
CREATE TABLE IF NOT EXISTS daily_steps (
    day TEXT, kind TEXT, page TEXT, steps INTEGER NOT NULL, sessions INTEGER NOT NULL,
    PRIMARY KEY (day, kind, page)
);
";

const REFERRERS: &str = "SELECT day, host, requests FROM referrers WHERE day >= date('now', ?) \
                         ORDER BY day, requests DESC, host";
const BOTS: &str = "SELECT day, name, requests FROM bots WHERE day >= date('now', ?) \
                    ORDER BY day, requests DESC, name";
const COMMUNES: &str = "SELECT day, bfs_id, requests FROM communes WHERE day >= date('now', ?) \
                        ORDER BY day, requests DESC, bfs_id";
const API_CLIENTS: &str = "SELECT day, route, source, client, requests, searches, empty_searches \
                           FROM api_clients WHERE day >= date('now', ?) \
                           ORDER BY day, route, source, requests DESC, client";
const SESSIONS: &str = "SELECT day, max(sessions), max(people), max(steps) FROM ( \
                        SELECT day, count(*) AS sessions, sum(person) AS people, \
                        sum(steps) AS steps FROM visits GROUP BY day \
                        UNION ALL SELECT d.day, d.sessions, d.people, (SELECT sum(steps) \
                        FROM daily_steps s WHERE s.day = d.day) FROM daily_visits d) \
                        WHERE day >= date('now', ?) GROUP BY day ORDER BY day";

/// How long a visit's steps are kept; after that only their daily counts.
pub const STEP_DAYS: i64 = 90;
/// The most steps one visit may send, and the most stored on one day.
const STEPS_PER_SESSION: u32 = 300;
const STEPS_PER_DAY: i64 = 200_000;

/// The route whose requests count browsers that run the front end: its layout asks for it on
/// every page load.
const FRONT_END_ROUTE: &str = "/api/communes";

/// The route the front end asks for on a commune page: the page opened, or its filters changed.
const COMMUNE_ROUTE: &str = "/api/communes/{bfs_id}";

/// A row of `totals`: day, channel, route, bot, status, requests, searches, empty searches and
/// the summed duration in milliseconds.
type TotalsRow = (String, String, String, i64, i64, i64, i64, i64, f64);

/// Set as a response extension by a handler that ran a search: the number of results.
#[derive(Clone, Copy)]
pub struct SearchTotal(pub i64);

/// One counted request.
pub struct Hit {
    pub channel: &'static str,
    pub route: String,
    /// The crawler's name (`bot_name`) when the client is a recognisable automated one.
    pub bot: Option<&'static str>,
    pub status: u16,
    pub duration_ms: f64,
    pub search_total: Option<i64>,
    /// Client address and user agent; hashed, never stored.
    pub visitor: Option<(String, String)>,
    /// The domain of the linking site, for a page opened from a link elsewhere.
    pub referrer: Option<String>,
    /// The commune whose page a browser opened (`COMMUNE_ROUTE`).
    pub commune: Option<i64>,
    /// For a request to the API or an original: whether the site's own pages made it ("site") or a
    /// client directly ("direct"), counted with the kind of client in `api_clients`.
    pub source: Option<&'static str>,
}

#[derive(Clone)]
pub struct Usage {
    pool: SqlitePool,
    visitors: bool,
    /// SHA-256 of the token `GET /api/usage` asks for; without one the report is off.
    token: Option<Vec<u8>>,
}

impl Usage {
    /// Turn on `GET /api/usage` for the holder of `token`.
    pub fn with_token(mut self, token: Option<&str>) -> Self {
        self.token = token.map(|t| Sha256::digest(t.as_bytes()).to_vec());
        self
    }

    fn authorised(&self, headers: &HeaderMap) -> bool {
        let given = headers
            .get(header::AUTHORIZATION)
            .and_then(|v| v.to_str().ok())
            .and_then(|v| v.strip_prefix("Bearer "))
            .map(str::trim);
        // digests are compared, so the time taken tells nothing about the token
        matches!((&self.token, given), (Some(expected), Some(given))
            if Sha256::digest(given.as_bytes()).as_slice() == expected.as_slice())
    }

    pub async fn open(path: &Path, visitors: bool) -> Result<Self, sqlx::Error> {
        if let Some(dir) = path.parent() {
            std::fs::create_dir_all(dir)?;
        }
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(true)
            .busy_timeout(Duration::from_secs(1))
            .pragma("secure_delete", "ON");
        let pool = SqlitePoolOptions::new()
            .max_connections(1)
            .connect_with(options)
            .await?;
        sqlx::raw_sql(SCHEMA).execute(&pool).await?;
        Ok(Self {
            pool,
            visitors,
            token: None,
        })
    }

    /// The counts of the last `days` days, today included: the rows of `totals`, the visitor
    /// estimates (today's so far), the linking domains, the crawlers, the communes whose pages
    /// browsers opened, the API's clients and the visits the front end reported.
    pub async fn report(&self, days: i64) -> sqlx::Result<Value> {
        let since = format!("-{} days", days - 1);
        let totals: Vec<TotalsRow> = sqlx::query_as(
            "SELECT day, channel, route, bot, status, requests, searches, empty_searches, \
                 duration_ms FROM totals WHERE day >= date('now', ?) \
                 ORDER BY day, channel, route, bot, status",
        )
        .bind(&since)
        .fetch_all(&self.pool)
        .await?;
        let visitors: Vec<(String, Option<i64>, Option<i64>)> = sqlx::query_as(
            "SELECT day, max(pages), max(browsers) FROM ( \
             SELECT day, visitors AS pages, NULL AS browsers FROM daily_visitors \
             UNION ALL SELECT day, count(*), NULL FROM visitors GROUP BY day \
             UNION ALL SELECT day, NULL, visitors FROM daily_browser_visitors \
             UNION ALL SELECT day, NULL, count(*) FROM browser_visitors GROUP BY day) \
             WHERE day >= date('now', ?) GROUP BY day ORDER BY day",
        )
        .bind(&since)
        .fetch_all(&self.pool)
        .await?;
        let referrers = self.daily_counts(REFERRERS, &since).await?;
        let bots = self.daily_counts(BOTS, &since).await?;
        let communes: Vec<(String, i64, i64)> = sqlx::query_as(COMMUNES)
            .bind(&since)
            .fetch_all(&self.pool)
            .await?;
        type ApiRow = (String, String, String, String, i64, i64, i64);
        let api_clients: Vec<ApiRow> = sqlx::query_as(API_CLIENTS)
            .bind(&since)
            .fetch_all(&self.pool)
            .await?;
        let sessions: Vec<(String, i64, i64, Option<i64>)> = sqlx::query_as(SESSIONS)
            .bind(&since)
            .fetch_all(&self.pool)
            .await?;
        Ok(json!({
            "totals": totals.into_iter().map(|r| json!({
                "day": r.0, "channel": r.1, "route": r.2, "bot": r.3 != 0, "status": r.4,
                "requests": r.5, "searches": r.6, "empty_searches": r.7, "duration_ms": r.8,
            })).collect::<Vec<_>>(),
            "visitors": visitors.into_iter().map(|r| json!({
                "day": r.0, "pages": r.1, "browsers": r.2,
            })).collect::<Vec<_>>(),
            "referrers": referrers.into_iter().map(|r| json!({
                "day": r.0, "host": r.1, "requests": r.2,
            })).collect::<Vec<_>>(),
            "bots": bots.into_iter().map(|r| json!({
                "day": r.0, "name": r.1, "requests": r.2,
            })).collect::<Vec<_>>(),
            "communes": communes.into_iter().map(|r| json!({
                "day": r.0, "bfs_id": r.1, "requests": r.2,
            })).collect::<Vec<_>>(),
            "api_clients": api_clients.into_iter().map(|r| json!({
                "day": r.0, "route": r.1, "source": r.2, "client": r.3, "requests": r.4,
                "searches": r.5, "empty_searches": r.6,
            })).collect::<Vec<_>>(),
            "sessions": sessions.into_iter().map(|r| json!({
                "day": r.0, "sessions": r.1, "people": r.2, "steps": r.3,
            })).collect::<Vec<_>>(),
        }))
    }

    /// `(day, key, requests)` rows of `REFERRERS` or `BOTS` since `since`.
    async fn daily_counts(
        &self,
        sql: &'static str,
        since: &str,
    ) -> sqlx::Result<Vec<(String, String, i64)>> {
        sqlx::query_as(sql).bind(since).fetch_all(&self.pool).await
    }

    /// Store a hit in the background; a failure is logged and never reaches the request.
    pub fn record(&self, hit: Hit) {
        let pool = self.pool.clone();
        tokio::spawn(async move {
            if write(&pool, hit).await.is_err() {
                // no error details: they may contain environment details
                tracing::warn!("usage statistics could not be stored");
            }
        });
    }
}

async fn write(pool: &SqlitePool, hit: Hit) -> sqlx::Result<()> {
    let mut tx = pool.begin().await?;
    // the first statement writes, so the transaction holds the write lock from the start; a past
    // day's visitors become a number, and its HMACs and key go
    for statement in [
        "INSERT OR IGNORE INTO daily_visitors \
         SELECT day, count(*) FROM visitors WHERE day < date('now') GROUP BY day",
        "DELETE FROM visitors WHERE day < date('now')",
        "INSERT OR IGNORE INTO daily_browser_visitors \
         SELECT day, count(*) FROM browser_visitors WHERE day < date('now') GROUP BY day",
        "DELETE FROM browser_visitors WHERE day < date('now')",
        "DELETE FROM daily_keys WHERE day != date('now')",
    ] {
        sqlx::query(statement).execute(&mut *tx).await?;
    }
    sqlx::query(
        "INSERT INTO totals VALUES (date('now'), ?, ?, ?, ?, 1, ?, ?, ?) \
         ON CONFLICT (day, channel, route, bot, status) DO UPDATE SET \
         requests = requests + 1, searches = searches + excluded.searches, \
         empty_searches = empty_searches + excluded.empty_searches, \
         duration_ms = duration_ms + excluded.duration_ms",
    )
    .bind(hit.channel)
    .bind(&hit.route)
    .bind(hit.bot.is_some())
    .bind(i64::from(hit.status))
    .bind(hit.search_total.is_some())
    .bind(hit.search_total == Some(0))
    .bind(hit.duration_ms)
    .execute(&mut *tx)
    .await?;
    if let Some(name) = hit.bot {
        sqlx::query(
            "INSERT INTO bots VALUES (date('now'), ?, 1) \
             ON CONFLICT (day, name) DO UPDATE SET requests = requests + 1",
        )
        .bind(name)
        .execute(&mut *tx)
        .await?;
    }
    let person = hit.bot.is_none() && (200..300).contains(&hit.status);
    if let Some(host) = hit.referrer.as_deref().filter(|_| person) {
        sqlx::query(
            "INSERT INTO referrers VALUES (date('now'), ?, 1) \
             ON CONFLICT (day, host) DO UPDATE SET requests = requests + 1",
        )
        .bind(host)
        .execute(&mut *tx)
        .await?;
    }
    // an unknown commune answers 404, so only the register's communes are counted
    if let Some(bfs_id) = hit.commune.filter(|_| person) {
        sqlx::query(
            "INSERT INTO communes VALUES (date('now'), ?, 1) \
             ON CONFLICT (day, bfs_id) DO UPDATE SET requests = requests + 1",
        )
        .bind(bfs_id)
        .execute(&mut *tx)
        .await?;
    }
    if let Some(source) = hit.source {
        sqlx::query(
            "INSERT INTO api_clients VALUES (date('now'), ?, ?, ?, 1, ?, ?) \
             ON CONFLICT (day, route, source, client) DO UPDATE SET requests = requests + 1, \
             searches = searches + excluded.searches, \
             empty_searches = empty_searches + excluded.empty_searches",
        )
        .bind(&hit.route)
        .bind(source)
        .bind(hit.bot.unwrap_or("browser"))
        .bind(hit.search_total.is_some())
        .bind(hit.search_total == Some(0))
        .execute(&mut *tx)
        .await?;
    }
    let insert = match (hit.channel, hit.route.as_str()) {
        ("web", _) => Some("INSERT OR IGNORE INTO visitors VALUES (date('now'), ?)"),
        ("api", FRONT_END_ROUTE) => {
            Some("INSERT OR IGNORE INTO browser_visitors VALUES (date('now'), ?)")
        }
        _ => None,
    };
    if let (Some(visitor), Some(insert), true) = (&hit.visitor, insert, person) {
        sqlx::query("INSERT OR IGNORE INTO daily_keys VALUES (date('now'), randomblob(32))")
            .execute(&mut *tx)
            .await?;
        let key: Vec<u8> =
            sqlx::query_scalar("SELECT secret FROM daily_keys WHERE day = date('now')")
                .fetch_one(&mut *tx)
                .await?;
        sqlx::query(insert)
            .bind(token(&key, visitor))
            .execute(&mut *tx)
            .await?;
    }
    tx.commit().await
}

fn token(key: &[u8], visitor: &(String, String)) -> String {
    let mut mac = <Hmac<Sha256> as KeyInit>::new_from_slice(key).expect("HMAC takes any key");
    mac.update(
        serde_json::to_string(visitor)
            .unwrap_or_default()
            .as_bytes(),
    );
    mac.finalize()
        .into_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}

/// Recognisable automated clients; a heuristic.
pub fn is_bot(user_agent: &str) -> bool {
    const MARKERS: [&str; 9] = [
        "bot", "crawler", "spider", "slurp", "headless", "curl", "wget", "python", "httpx",
    ];
    let ua = user_agent.to_ascii_lowercase();
    ua.is_empty() || MARKERS.iter().any(|m| ua.contains(m))
}

/// Crawlers counted by name: a marker in the lower-cased user agent, and the name.
const CRAWLERS: [(&str, &str); 39] = [
    ("googlebot", "Googlebot"),
    ("bingbot", "Bingbot"),
    ("applebot", "Applebot"),
    ("duckduckbot", "DuckDuckBot"),
    ("yandex", "YandexBot"),
    ("baiduspider", "Baiduspider"),
    ("slurp", "Yahoo Slurp"),
    ("qwant", "Qwant"),
    ("seznambot", "SeznamBot"),
    ("petalbot", "PetalBot"),
    ("gptbot", "GPTBot"),
    ("oai-searchbot", "OAI-SearchBot"),
    ("claudebot", "ClaudeBot"),
    ("claude-searchbot", "Claude-SearchBot"),
    ("perplexitybot", "PerplexityBot"),
    ("ccbot", "CCBot"),
    ("bytespider", "Bytespider"),
    ("amazonbot", "Amazonbot"),
    ("meta-externalagent", "Meta"),
    ("ahrefsbot", "AhrefsBot"),
    ("semrushbot", "SemrushBot"),
    ("mj12bot", "MJ12bot"),
    ("dotbot", "DotBot"),
    ("dataforseobot", "DataForSeoBot"),
    ("linkedinbot", "LinkedInBot"),
    ("twitterbot", "Twitterbot"),
    ("slackbot", "Slackbot"),
    ("discordbot", "Discordbot"),
    ("telegrambot", "TelegramBot"),
    ("tractandabot", "TractandaBot"),
    ("opencommunebot", "OpenCommuneBot"),
    ("headless", "Headless browser"),
    ("curl", "curl"),
    ("wget", "Wget"),
    ("python", "Python"),
    ("httpx", "httpx"),
    ("go-http-client", "Go"),
    ("java/", "Java"),
    ("node-fetch", "Node"),
];

/// The name an automated client is counted under (`is_bot`), or None for a browser: a known
/// crawler's name, "none" without a user agent, "other" for the rest. The user agent itself is
/// never stored.
pub fn bot_name(user_agent: &str) -> Option<&'static str> {
    if !is_bot(user_agent) {
        return None;
    }
    if user_agent.is_empty() {
        return Some("none");
    }
    let ua = user_agent.to_ascii_lowercase();
    Some(
        CRAWLERS
            .iter()
            .find(|(marker, _)| ua.contains(marker))
            .map_or("other", |(_, name)| name),
    )
}

/// The domain of a `Referer` value, lower case, without user, port or path; None for anything
/// that is not a domain name (an address, `localhost`, a malformed value).
pub fn referrer_host(referer: &str) -> Option<String> {
    let (_, rest) = referer.split_once("://")?;
    let authority = rest.split(['/', '?', '#']).next()?;
    let host = authority.rsplit('@').next()?.split(':').next()?;
    let host = host.trim_end_matches('.').to_ascii_lowercase();
    let name = host.len() <= 253
        && host.contains('.')
        && host
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'.')
        && !host.bytes().all(|b| b.is_ascii_digit() || b == b'.');
    name.then_some(host)
}

/// The route template of a page, without the language prefix; None for anything else (assets,
/// unknown paths).
pub fn page_template(path: &str) -> Option<&'static str> {
    match path {
        "/robots.txt" => return Some("/robots.txt"),
        "/sitemap.xml" => return Some("/sitemap.xml"),
        "/llms.txt" => return Some("/llms.txt"),
        _ => {}
    }
    let rest = ["/de", "/fr", "/it", "/en"]
        .iter()
        .find_map(|l| {
            path.strip_prefix(l)
                .filter(|r| r.is_empty() || r.starts_with('/'))
        })
        .unwrap_or(path);
    match rest {
        "" | "/" => Some("/"),
        "/suche" => Some("/suche"),
        "/ueber-uns" | "/about" => Some("/ueber-uns"),
        "/datenschutz" | "/privacy" => Some("/datenschutz"),
        "/terms" | "/nutzungsbedingungen" | "/conditions" | "/condizioni" => Some("/terms"),
        "/api" => Some("/api"),
        "/lizenzen" | "/licences" => Some("/lizenzen"),
        _ => {
            if let Some(id) = rest.strip_prefix("/gemeinden/") {
                (!id.is_empty() && id.bytes().all(|b| b.is_ascii_digit()))
                    .then_some("/gemeinden/{id}")
            } else if let Some(code) = rest.strip_prefix("/kantone/") {
                (code.len() == 2 && code.bytes().all(|b| b.is_ascii_lowercase()))
                    .then_some("/kantone/{code}")
            } else {
                None
            }
        }
    }
}

/// The channel and route a request is counted under, or None when it is not counted.
fn classify(matched: Option<&str>, path: &str) -> Option<(&'static str, String)> {
    match matched {
        // MCP tools are counted one by one by the MCP handler; the operator's report is not counted
        Some("/mcp")
        | Some("/api/{*rest}")
        | Some("/api/usage")
        | Some("/api/usage/questions")
        | Some("/api/usage/steps") => None,
        Some(route) if route.starts_with("/api/") => Some(("api", route.to_string())),
        Some(route @ "/original/{sha256}") => Some(("original", route.to_string())),
        // pages, whether the server renders their facts or only serves the front end
        _ => page_template(path).map(|r| ("web", r.to_string())),
    }
}

/// An IP address or CIDR range whose `X-Forwarded-For` header is trusted (`TRUSTED_PROXIES`).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum IpNet {
    V4 { network: u32, mask: u32 },
    V6 { network: u128, mask: u128 },
}

impl IpNet {
    pub fn contains(&self, ip: IpAddr) -> bool {
        match (self, ip.to_canonical()) {
            (Self::V4 { network, mask }, IpAddr::V4(v4)) => (u32::from(v4) & *mask) == *network,
            (Self::V6 { network, mask }, IpAddr::V6(v6)) => (u128::from(v6) & *mask) == *network,
            _ => false,
        }
    }
}

impl FromStr for IpNet {
    type Err = String;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        let s = s.trim();
        let (addr_str, prefix_str) = match s.split_once('/') {
            Some((a, p)) => (a, Some(p)),
            None => (s, None),
        };
        let ip: IpAddr = addr_str
            .parse()
            .map_err(|e| format!("{s:?}: invalid IP address ({e})"))?;
        match ip {
            IpAddr::V4(v4) => {
                let prefix = match prefix_str {
                    None => 32u32,
                    Some(p) => p
                        .parse::<u32>()
                        .ok()
                        .filter(|&n| n <= 32)
                        .ok_or_else(|| format!("{s:?}: invalid IPv4 prefix length"))?,
                };
                let mask = if prefix == 0 {
                    0
                } else {
                    !0u32 << (32 - prefix)
                };
                Ok(Self::V4 {
                    network: u32::from(v4) & mask,
                    mask,
                })
            }
            IpAddr::V6(v6) => {
                let prefix = match prefix_str {
                    None => 128u32,
                    Some(p) => p
                        .parse::<u32>()
                        .ok()
                        .filter(|&n| n <= 128)
                        .ok_or_else(|| format!("{s:?}: invalid IPv6 prefix length"))?,
                };
                let mask = if prefix == 0 {
                    0
                } else {
                    !0u128 << (128 - prefix)
                };
                Ok(Self::V6 {
                    network: u128::from(v6) & mask,
                    mask,
                })
            }
        }
    }
}

/// The client's address: the peer, or behind a reverse proxy on loopback or in `trusted_proxies`
/// the address it forwards. Forwarded headers from anyone else are ignored.
pub fn client_address(
    peer: Option<SocketAddr>,
    headers: &HeaderMap,
    trusted_proxies: &[IpNet],
) -> Option<String> {
    let ip = peer?.ip().to_canonical();
    let trusted = ip.is_loopback() || trusted_proxies.iter().any(|net| net.contains(ip));
    if trusted
        && let Some(forwarded) = headers
            .get("x-forwarded-for")
            .and_then(|v| v.to_str().ok())
            .and_then(|v| v.rsplit(',').next())
            .map(str::trim)
            .filter(|v| !v.is_empty())
    {
        return Some(forwarded.to_string());
    }
    Some(ip.to_string())
}

/// Middleware: count GET requests to API routes, the document redirect and front-end pages.
pub async fn count(State(state): State<AppState>, request: Request, next: Next) -> Response {
    let Some(usage) = state.usage.clone() else {
        return next.run(request).await;
    };
    let matched = request
        .extensions()
        .get::<MatchedPath>()
        .map(|m| m.as_str());
    let counted = if request.method() == Method::GET {
        classify(matched, request.uri().path())
    } else {
        None
    };
    let Some((channel, route)) = counted else {
        return next.run(request).await;
    };
    let headers = request.headers();
    let header = |name: &str| {
        headers
            .get(name)
            .and_then(|v| v.to_str().ok())
            .unwrap_or("")
    };
    let user_agent = header("user-agent").to_string();
    let bot = bot_name(&user_agent);
    let opted_out = header("dnt") == "1" || header("sec-gpc") == "1";
    let person = bot.is_none() && !opted_out;
    // a page from a link on another site
    let referrer = (person && channel == "web")
        .then(|| referrer_host(header("referer")))
        .flatten()
        .filter(|host| !state.site.is_own_host(host));
    let commune = (person && channel == "api" && route == COMMUNE_ROUTE)
        .then(|| {
            request
                .uri()
                .path()
                .strip_prefix("/api/communes/")?
                .parse()
                .ok()
        })
        .flatten();
    // a request the site's own pages made: the front end sends its page as referrer
    let source = matches!(channel, "api" | "original").then(|| {
        if referrer_host(header("referer")).is_some_and(|h| state.site.is_own_host(&h)) {
            "site"
        } else {
            "direct"
        }
    });
    let estimated = channel == "web" || (channel == "api" && route == FRONT_END_ROUTE);
    let visitor = if usage.visitors && estimated && person {
        let peer = request
            .extensions()
            .get::<ConnectInfo<SocketAddr>>()
            .map(|c| c.0);
        client_address(peer, headers, &state.trusted_proxies).map(|address| (address, user_agent))
    } else {
        None
    };
    let started = Instant::now();
    let response = next.run(request).await;
    let status = response.status().as_u16();
    let search_total = response.extensions().get::<SearchTotal>().map(|s| s.0);
    usage.record(Hit {
        channel,
        route,
        bot,
        status,
        duration_ms: started.elapsed().as_secs_f64() * 1000.0,
        search_total,
        visitor,
        referrer,
        commune,
        source,
    });
    response
}

/// One step of a visit as the front end sends it (`POST /api/beacon`); `step` checks every field.
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BeaconStep {
    /// The visit: drawn at random by the page, kept in its memory only.
    session: String,
    /// The step's number in the visit, from 0.
    seq: u32,
    /// Milliseconds since the visit began.
    ms: u64,
    kind: String,
    /// The page's route template, without the language.
    page: Option<String>,
    commune: Option<i64>,
    canton: Option<String>,
    /// The first step's linking domain.
    referrer: Option<String>,
    lang: Option<String>,
    device: Option<String>,
    /// A search: titles or text, its number of results, the filters set (names only) and the
    /// page of results.
    mode: Option<String>,
    hits: Option<u64>,
    filters: Option<Vec<String>>,
    results_page: Option<u32>,
    /// An original opened: where on the site, and a search result's position.
    from: Option<String>,
    position: Option<u32>,
}

/// A checked step, as it is stored.
#[derive(Debug, PartialEq)]
pub struct Step {
    pub session: String,
    pub seq: u32,
    pub ms: u64,
    pub kind: &'static str,
    pub page: Option<&'static str>,
    pub commune: Option<i64>,
    /// The kind's other fields, from fixed values; None when there are none.
    pub detail: Option<Value>,
}

/// `view` a page, `search` (a search submitted, or its next page of results), `open` an original,
/// `hide` the tab (the visit's end, or a pause).
const STEP_KINDS: [&str; 4] = ["view", "search", "open", "hide"];
const STEP_PAGES: [&str; 11] = [
    "/",
    "/suche",
    "/ueber-uns",
    "/datenschutz",
    "/terms",
    "/api",
    "/lizenzen",
    "/gemeinden/{id}",
    "/gemeinden/{id}/dokumente",
    "/gemeinden/{id}/finanzen",
    "/kantone/{code}",
];
const LANGS: [&str; 4] = ["de", "fr", "it", "en"];
const DEVICES: [&str; 2] = ["mobile", "desktop"];
const SEARCH_MODES: [&str; 2] = ["titles", "text"];
/// The document list's filters (frontend/src/lib/documents.ts), by name.
const FILTER_NAMES: [&str; 7] = [
    "section",
    "family",
    "first_family",
    "body",
    "year",
    "canton",
    "commune",
];
/// Where on the site an original is opened from.
const OPEN_FROM: [&str; 4] = ["search", "list", "finances", "ask"];
const CANTONS: [&str; 26] = [
    "AG", "AI", "AR", "BE", "BL", "BS", "FR", "GE", "GL", "GR", "JU", "LU", "NE", "NW", "OW", "SG",
    "SH", "SO", "SZ", "TG", "TI", "UR", "VD", "VS", "ZG", "ZH",
];

/// The fixed value equal to `given`, if there is one.
fn fixed(values: &[&'static str], given: Option<&str>) -> Option<&'static str> {
    let given = given?;
    values.iter().find(|v| **v == given).copied()
}

/// A number of search results in the ranges stored.
fn hits_range(hits: u64) -> &'static str {
    match hits {
        0 => "0",
        1..=9 => "1-9",
        10..=99 => "10-99",
        _ => "100+",
    }
}

/// The step to store, or None when a field is not one of the fixed values: an unknown kind, page or
/// value, a malformed visit id, a visit past `STEPS_PER_SESSION`. `own_host` tells the site's own
/// domains, which are no linking site.
pub fn step(raw: BeaconStep, own_host: impl Fn(&str) -> bool) -> Option<Step> {
    let session_ok = (16..=64).contains(&raw.session.len())
        && raw
            .session
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-');
    if !session_ok || raw.seq >= STEPS_PER_SESSION {
        return None;
    }
    let kind = fixed(&STEP_KINDS, Some(&raw.kind))?;
    let page = match raw.page.as_deref() {
        None => None,
        given => Some(fixed(&STEP_PAGES, given)?),
    };
    let commune = match raw.commune {
        None => None,
        Some(id @ 1..=9999) => Some(id),
        Some(_) => return None,
    };
    let mut detail = serde_json::Map::new();
    let mut put = |key: &str, value: Value| {
        detail.insert(key.to_string(), value);
    };
    if let Some(code) = raw.canton.as_deref() {
        put(
            "canton",
            json!(fixed(&CANTONS, Some(&code.to_ascii_uppercase()))?),
        );
    }
    match kind {
        "view" => {
            if let Some(host) = raw.referrer.as_deref() {
                let host = referrer_host(&format!("https://{host}/")).filter(|h| h == host)?;
                // a page of this site is no linking site
                if !own_host(&host) {
                    put("referrer", json!(host));
                }
            }
            if let Some(lang) = raw.lang.as_deref() {
                put("lang", json!(fixed(&LANGS, Some(lang))?));
            }
            if let Some(device) = raw.device.as_deref() {
                put("device", json!(fixed(&DEVICES, Some(device))?));
            }
        }
        "search" => {
            put("mode", json!(fixed(&SEARCH_MODES, raw.mode.as_deref())?));
            put("hits", json!(hits_range(raw.hits?)));
            let mut filters = Vec::new();
            for name in raw.filters.unwrap_or_default() {
                let name = fixed(&FILTER_NAMES, Some(&name))?;
                if !filters.contains(&name) {
                    filters.push(name);
                }
            }
            filters.sort_unstable();
            if !filters.is_empty() {
                put("filters", json!(filters));
            }
            put(
                "results_page",
                json!(raw.results_page.unwrap_or(1).clamp(1, 1000)),
            );
        }
        "open" => {
            let from = fixed(&OPEN_FROM, raw.from.as_deref())?;
            put("from", json!(from));
            if let Some(position) = raw.position.filter(|p| (1..=10_000).contains(p)) {
                put("position", json!(position));
            }
        }
        _ => {}
    }
    Some(Step {
        session: raw.session,
        seq: raw.seq,
        ms: raw.ms.min(86_400_000),
        kind,
        page,
        commune,
        detail: (!detail.is_empty()).then_some(Value::Object(detail)),
    })
}

impl Usage {
    /// Store a visit's step in the background, and turn the steps past `STEP_DAYS` into daily
    /// counts.
    pub fn record_step(&self, step: Step) {
        let pool = self.pool.clone();
        tokio::spawn(async move {
            if write_step(&pool, step).await.is_err() {
                tracing::warn!("a visit's step could not be stored");
            }
        });
    }

    /// The visits' steps of the last `days` days, in order.
    pub async fn steps(&self, days: i64) -> sqlx::Result<Value> {
        type StepRow = (
            String,
            String,
            i64,
            i64,
            String,
            Option<String>,
            Option<i64>,
            Option<String>,
        );
        let rows: Vec<StepRow> = sqlx::query_as(
            "SELECT day, session, seq, ms, kind, page, commune, detail FROM steps \
             WHERE day >= date('now', ?) ORDER BY day, session, seq",
        )
        .bind(format!("-{} days", days - 1))
        .fetch_all(&self.pool)
        .await?;
        Ok(Value::Array(
            rows.into_iter()
                .map(|r| {
                    let detail =
                        r.7.and_then(|d| serde_json::from_str(&d).ok())
                            .unwrap_or(Value::Null);
                    json!({
                        "day": r.0, "session": r.1, "seq": r.2, "ms": r.3, "kind": r.4,
                        "page": r.5, "commune": r.6, "detail": detail,
                    })
                })
                .collect(),
        ))
    }
}

async fn write_step(pool: &SqlitePool, step: Step) -> sqlx::Result<()> {
    let mut tx = pool.begin().await?;
    // the first statement writes, so the transaction holds the write lock from the start
    let kept = format!("-{STEP_DAYS} days");
    for statement in [
        "INSERT OR IGNORE INTO daily_visits SELECT day, count(*), sum(person) FROM visits \
         WHERE day < date('now', ?) GROUP BY day",
        "INSERT OR IGNORE INTO daily_steps SELECT day, kind, coalesce(page, ''), count(*), \
         count(DISTINCT session) FROM steps WHERE day < date('now', ?) GROUP BY 1, 2, 3",
        "DELETE FROM steps WHERE day < date('now', ?)",
    ] {
        sqlx::query(statement).bind(&kept).execute(&mut *tx).await?;
    }
    sqlx::query(
        "INSERT OR IGNORE INTO steps SELECT date('now'), ?, ?, ?, ?, ?, ?, ? \
         WHERE (SELECT count(*) FROM steps WHERE day = date('now')) < ?",
    )
    .bind(&step.session)
    .bind(i64::from(step.seq))
    .bind(i64::try_from(step.ms).unwrap_or(i64::MAX))
    .bind(step.kind)
    .bind(step.page)
    .bind(step.commune)
    .bind(step.detail.as_ref().map(Value::to_string))
    .bind(STEPS_PER_DAY)
    .execute(&mut *tx)
    .await?;
    tx.commit().await
}

/// `POST /api/beacon`: a step of a visit from the front end (`BeaconStep`), stored when every field
/// is one of the fixed values. Nothing is stored for a crawler's user agent, for a browser that
/// asks not to be tracked (`DNT`, `Sec-GPC`) or while visitors are not estimated. 204, or 400 for a
/// step that is not one.
pub async fn beacon(State(state): State<AppState>, headers: HeaderMap, body: Bytes) -> StatusCode {
    let Some(usage) = state.usage.as_ref().filter(|u| u.visitors) else {
        return StatusCode::NO_CONTENT;
    };
    let header = |name: &str| {
        headers
            .get(name)
            .and_then(|v| v.to_str().ok())
            .unwrap_or("")
    };
    if bot_name(header("user-agent")).is_some() || header("dnt") == "1" || header("sec-gpc") == "1"
    {
        return StatusCode::NO_CONTENT;
    }
    let Some(step) = serde_json::from_slice(&body)
        .ok()
        .and_then(|raw| step(raw, |host| state.site.is_own_host(host)))
    else {
        return StatusCode::BAD_REQUEST;
    };
    usage.record_step(step);
    StatusCode::NO_CONTENT
}

#[derive(Deserialize)]
pub struct ReportParams {
    days: Option<i64>,
}

/// The usage statistics for the holder of the report's token: 404 while no token is set, 401
/// without the right one.
fn operator<'a>(state: &'a AppState, headers: &HeaderMap) -> Result<&'a Usage, Box<Response>> {
    let Some(usage) = state.usage.as_ref().filter(|u| u.token.is_some()) else {
        return Err(Box::new(ApiError::not_found("Not Found").into_response()));
    };
    if !usage.authorised(headers) {
        let mut response = ApiError::unauthorized().into_response();
        response
            .headers_mut()
            .insert(header::WWW_AUTHENTICATE, HeaderValue::from_static("Bearer"));
        return Err(Box::new(response));
    }
    Ok(usage)
}

/// `GET /api/usage/steps?days=<n>`: the visits' steps of the last 7 days, or of `days` (1 to
/// `STEP_DAYS`); for the operator, with the token of the usage report.
pub async fn steps(
    State(state): State<AppState>,
    headers: HeaderMap,
    Query(params): Query<ReportParams>,
) -> Response {
    let usage = match operator(&state, &headers) {
        Ok(usage) => usage,
        Err(response) => return *response,
    };
    match usage
        .steps(params.days.unwrap_or(7).clamp(1, STEP_DAYS))
        .await
    {
        Ok(rows) => ([(header::CACHE_CONTROL, "no-store")], Json(rows)).into_response(),
        Err(error) => ApiError::from(error).into_response(),
    }
}

/// `GET /api/usage?days=<n>`: the operator's report (`Usage::report`) of the last 30 days, or of
/// `days` (1 to 3660). 404 while no token is set, 401 without the right one.
pub async fn report(
    State(state): State<AppState>,
    headers: HeaderMap,
    Query(params): Query<ReportParams>,
) -> Response {
    let usage = match operator(&state, &headers) {
        Ok(usage) => usage,
        Err(response) => return *response,
    };
    let days = params.days.unwrap_or(30).clamp(1, 3660);
    let mut report = match usage.report(days).await {
        Ok(report) => report,
        Err(error) => return ApiError::from(error).into_response(),
    };
    // the chatbot's questions and dollars per day and outcome
    if let Some(ask) = &state.ask {
        match ask.store.report(days).await {
            Ok(counts) => report["ask"] = counts,
            Err(error) => return ApiError::from(error).into_response(),
        }
    }
    ([(header::CACHE_CONTROL, "no-store")], Json(report)).into_response()
}

/// `GET /api/usage/questions?days=<n>`: the chatbot's questions and answers of the last 7 days, or
/// of `days` (1 to 90), newest first; for the operator, with the token of the usage report.
pub async fn questions(
    State(state): State<AppState>,
    headers: HeaderMap,
    Query(params): Query<ReportParams>,
) -> Response {
    let Some(ask) = state.ask.as_ref() else {
        return ApiError::not_found("Not Found").into_response();
    };
    if let Err(response) = operator(&state, &headers) {
        return *response;
    }
    match ask
        .store
        .questions(params.days.unwrap_or(7).clamp(1, 90))
        .await
    {
        Ok(rows) => ([(header::CACHE_CONTROL, "no-store")], Json(rows)).into_response(),
        Err(error) => ApiError::from(error).into_response(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pages_are_counted_by_template() {
        assert_eq!(page_template("/"), Some("/"));
        assert_eq!(page_template("/fr"), Some("/"));
        assert_eq!(page_template("/de/gemeinden/261"), Some("/gemeinden/{id}"));
        assert_eq!(page_template("/gemeinden/261"), Some("/gemeinden/{id}"));
        assert_eq!(page_template("/it/suche"), Some("/suche"));
        assert_eq!(page_template("/_app/immutable/x.js"), None);
        assert_eq!(page_template("/dex"), None);
        assert_eq!(page_template("/de/gemeinden/x"), None);
        assert_eq!(page_template("/fr/entscheide/dec-1a"), None);
        assert_eq!(page_template("/llms.txt"), Some("/llms.txt"));
        assert_eq!(page_template("/en"), Some("/"));
        assert_eq!(page_template("/en/gemeinden/261"), Some("/gemeinden/{id}"));
        assert_eq!(page_template("/en/lizenzen"), Some("/lizenzen"));
        assert_eq!(page_template("/en/licences"), Some("/lizenzen"));
        assert_eq!(page_template("/en/privacy"), Some("/datenschutz"));
        assert_eq!(page_template("/en/about"), Some("/ueber-uns"));
        assert_eq!(page_template("/en/terms"), Some("/terms"));
        assert_eq!(page_template("/de/nutzungsbedingungen"), Some("/terms"));
        assert_eq!(page_template("/fr/conditions"), Some("/terms"));
        assert_eq!(page_template("/it/condizioni"), Some("/terms"));
        assert_eq!(page_template("/fr/api"), Some("/api"));
        assert_eq!(page_template("/it/kantone/ti"), Some("/kantone/{code}"));
        assert_eq!(page_template("/de/kantone/ZH"), None);
        assert_eq!(page_template("/enx"), None);
    }

    #[test]
    fn forwarded_addresses_are_trusted_from_loopback_only() {
        let mut headers = HeaderMap::new();
        headers.insert(
            "x-forwarded-for",
            "203.0.113.9, 198.51.100.7".parse().unwrap(),
        );
        let local = Some("127.0.0.1:5000".parse().unwrap());
        let remote = Some("192.0.2.1:5000".parse().unwrap());
        assert_eq!(
            client_address(local, &headers, &[]).as_deref(),
            Some("198.51.100.7")
        );
        assert_eq!(
            client_address(remote, &headers, &[]).as_deref(),
            Some("192.0.2.1")
        );
    }

    #[test]
    fn forwarded_addresses_are_trusted_from_configured_proxies() {
        let mut headers = HeaderMap::new();
        headers.insert(
            "x-forwarded-for",
            "203.0.113.9, 198.51.100.7".parse().unwrap(),
        );
        let proxies: Vec<IpNet> = vec![
            "172.18.0.0/16".parse().unwrap(),
            "10.0.0.5".parse().unwrap(),
            "fd00::/8".parse().unwrap(),
        ];
        assert_eq!(
            client_address(Some("172.18.0.2:4321".parse().unwrap()), &headers, &proxies).as_deref(),
            Some("198.51.100.7")
        );
        // IPv4-mapped IPv6 peer matches IPv4 CIDR
        assert_eq!(
            client_address(
                Some("[::ffff:172.18.0.2]:4321".parse().unwrap()),
                &headers,
                &proxies
            )
            .as_deref(),
            Some("198.51.100.7")
        );
        assert_eq!(
            client_address(Some("10.0.0.5:4321".parse().unwrap()), &headers, &proxies).as_deref(),
            Some("198.51.100.7")
        );
        assert_eq!(
            client_address(Some("[fd12::1]:4321".parse().unwrap()), &headers, &proxies).as_deref(),
            Some("198.51.100.7")
        );
        assert_eq!(
            client_address(Some("10.0.0.6:4321".parse().unwrap()), &headers, &proxies).as_deref(),
            Some("10.0.0.6")
        );
        assert!("172.18.0.0/33".parse::<IpNet>().is_err());
        assert!("fd00::/129".parse::<IpNet>().is_err());
        assert!("not-an-ip".parse::<IpNet>().is_err());
    }

    #[test]
    fn bots_are_recognised() {
        assert!(is_bot(""));
        assert!(is_bot("curl/8.0"));
        assert!(is_bot("Googlebot/2.1"));
        assert!(!is_bot("Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0"));
    }

    #[test]
    fn bots_are_counted_by_name() {
        let firefox = "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0";
        assert_eq!(bot_name(firefox), None);
        assert_eq!(bot_name(""), Some("none"));
        assert_eq!(
            bot_name("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"),
            Some("Googlebot")
        );
        assert_eq!(
            bot_name("Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2)"),
            Some("GPTBot")
        );
        assert_eq!(
            bot_name("Mozilla/5.0 (compatible; ClaudeBot/1.0; +claudebot@anthropic.com)"),
            Some("ClaudeBot")
        );
        assert_eq!(bot_name("python-requests/2.32"), Some("Python"));
        assert_eq!(bot_name("SomeNewCrawler/0.1"), Some("other"));
        // every name is reachable: no earlier marker hides a later one
        for (marker, name) in CRAWLERS {
            assert_eq!(bot_name(&format!("x {marker} bot")), Some(name), "{marker}");
        }
    }

    #[test]
    fn referrers_keep_the_domain_only() {
        let host = |r: &str| referrer_host(r);
        assert_eq!(
            host("https://www.google.com/").as_deref(),
            Some("www.google.com")
        );
        assert_eq!(
            host("https://User@News.Example.CH:8443/a/b?q=Name#x").as_deref(),
            Some("news.example.ch")
        );
        assert_eq!(
            host("android-app://com.linkedin.android/").as_deref(),
            Some("com.linkedin.android")
        );
        for none in [
            "",
            "google.com",
            "http://localhost:5173/de",
            "http://192.168.1.4/",
            "http://[2001:db8::1]/",
            "https://exa mple.com/",
        ] {
            assert_eq!(host(none), None, "{none}");
        }
    }
}
