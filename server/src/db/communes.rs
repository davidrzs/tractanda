//! Communes, the register and the access observations.

use std::collections::HashMap;

use sqlx::{QueryBuilder, Sqlite, SqlitePool};

use crate::models::{
    BriefCard, BriefCommune, BriefQuestion, CantonCommuneFinance, CantonCount, CantonFinances,
    Commune, CommuneBrief, CommuneDetail, Finances, Publication, RegisterEntry, RegisterRow,
};

/// Every commune of the archive, by canton and name, with its number of documents and its
/// register status.
pub async fn list(pool: &SqlitePool) -> sqlx::Result<Vec<Commune>> {
    sqlx::query_as(
        "SELECT c.bfs_id, c.name, c.canton, c.language, c.website, c.lat, c.lon, \
         (SELECT count(*) FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) AS documents, \
         r.status AS register_status, r.note AS register_note \
         FROM communes c LEFT JOIN register r ON r.bfs_id = c.bfs_id \
         ORDER BY c.canton, c.name",
    )
    .fetch_all(pool)
    .await
}

/// Name and canton of one commune, for scoping a chatbot question to it.
pub async fn name_canton(pool: &SqlitePool, bfs_id: i64) -> sqlx::Result<Option<(String, String)>> {
    sqlx::query_as("SELECT name, canton FROM communes WHERE bfs_id = ?")
        .bind(bfs_id)
        .fetch_optional(pool)
        .await
}

/// The MCP tool `list_communes` with a filter: the communes of `canton`, or whose name contains
/// `q` (`name_matches`), or both, by canton and name, with their number of documents and their
/// register status.
pub async fn brief(
    pool: &SqlitePool,
    canton: Option<&str>,
    q: Option<&str>,
) -> sqlx::Result<Vec<BriefCommune>> {
    let mut qb = QueryBuilder::new(
        "SELECT c.bfs_id, c.name, c.canton, c.language, \
         (SELECT count(*) FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) AS documents, \
         r.status AS register_status \
         FROM communes c LEFT JOIN register r ON r.bfs_id = c.bfs_id WHERE 1",
    );
    if let Some(canton) = canton {
        qb.push(" AND c.canton = ")
            .push_bind(canton.to_ascii_uppercase());
    }
    qb.push(" ORDER BY c.canton, c.name");
    let rows: Vec<BriefCommune> = qb.build_query_as().fetch_all(pool).await?;
    Ok(match q {
        Some(q) => rows
            .into_iter()
            .filter(|c| name_matches(&c.name, q))
            .collect(),
        None => rows,
    })
}

/// The MCP tool `list_communes` without a filter: per canton, its communes and the documents they
/// link, a document linked by two of them counted once.
pub async fn per_canton(pool: &SqlitePool) -> sqlx::Result<Vec<CantonCount>> {
    sqlx::query_as(
        "SELECT c.canton, count(DISTINCT c.bfs_id) AS communes, \
         count(DISTINCT dc.sha256) AS documents \
         FROM communes c LEFT JOIN document_communes dc ON dc.bfs_id = c.bfs_id \
         GROUP BY c.canton ORDER BY c.canton",
    )
    .fetch_all(pool)
    .await
}

/// Whether a commune's name contains `q`, comparing letters and digits only, without case and
/// accents, with ä, ö and ü also read as ae, oe and ue: `zurich` and `zuerich` find Zürich,
/// `st stephan` finds St. Stephan. A `q` without a letter or a digit matches nothing.
pub fn name_matches(name: &str, q: &str) -> bool {
    let q = fold(q, false);
    !q.is_empty() && (fold(name, false).contains(&q) || fold(name, true).contains(&q))
}

/// Letters and digits in lower case without accents (spaces, punctuation and combining marks
/// left out); with `umlauts`, ä, ö and ü become ae, oe and ue.
fn fold(text: &str, umlauts: bool) -> String {
    let mut out = String::with_capacity(text.len());
    for c in text.chars().flat_map(char::to_lowercase) {
        match c {
            'ä' | 'ö' | 'ü' if umlauts => {
                out.push(match c {
                    'ä' => 'a',
                    'ö' => 'o',
                    _ => 'u',
                });
                out.push('e');
            }
            'à' | 'á' | 'â' | 'ã' | 'ä' | 'å' => out.push('a'),
            'ç' => out.push('c'),
            'è' | 'é' | 'ê' | 'ë' => out.push('e'),
            'ì' | 'í' | 'î' | 'ï' => out.push('i'),
            'ñ' => out.push('n'),
            'ò' | 'ó' | 'ô' | 'õ' | 'ö' => out.push('o'),
            'ù' | 'ú' | 'û' | 'ü' => out.push('u'),
            'ÿ' => out.push('y'),
            'œ' => out.push_str("oe"),
            'æ' => out.push_str("ae"),
            c if c.is_alphanumeric() => out.push(c),
            _ => {}
        }
    }
    out
}

/// One commune of the archive with its register entry and its access observations, newest
/// check first; None when the archive does not have it. An observation whose last restriction
/// or check is a week old or more is stale. `lang` picks the preferred language of `brief`
/// (`de`, `fr`, `it`, `en`), falling back to the commune's native brief when unavailable.
pub async fn detail(
    pool: &SqlitePool,
    bfs_id: i64,
    lang: Option<&str>,
) -> sqlx::Result<Option<CommuneDetail>> {
    let commune: Option<CommuneDetail> = sqlx::query_as(
        "SELECT c.bfs_id, c.name, c.canton, c.language, c.website, c.vendor, c.lat, c.lon, \
         (SELECT count(*) FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) AS documents, \
         (SELECT count(*) FROM finance_values f WHERE f.bfs_id = c.bfs_id) AS finance_figures \
         FROM communes c WHERE c.bfs_id = ?",
    )
    .bind(bfs_id)
    .fetch_optional(pool)
    .await?;
    let Some(mut commune) = commune else {
        return Ok(None);
    };
    commune.register = entries(pool, Some(bfs_id)).await?.pop();
    commune.access = sqlx::query_as(
        "SELECT status, checked_at, robots_url, restricted_at, source_url, \
         julianday('now') - julianday(coalesce(restricted_at, checked_at)) >= 7 AS stale \
         FROM access_observations WHERE bfs_id = ? ORDER BY checked_at DESC",
    )
    .bind(bfs_id)
    .fetch_all(pool)
    .await?;
    commune.holdings = sqlx::query_as(
        "SELECT y.year, s.family, count(DISTINCT d.sha256) AS documents, \
         sum(s.pages) AS pages, \
         count(DISTINCT CASE WHEN s.position = 1 THEN d.sha256 END) AS first_part_documents \
         FROM documents d \
         JOIN document_years y ON y.sha256 = d.sha256 \
         JOIN sections s ON s.sha256 = d.sha256 \
         JOIN document_communes dc ON dc.sha256 = d.sha256 \
         WHERE dc.bfs_id = ? \
         GROUP BY y.year, s.family ORDER BY y.year DESC, s.family",
    )
    .bind(bfs_id)
    .fetch_all(pool)
    .await?;
    commune.brief = brief_for(pool, bfs_id, lang).await?;
    Ok(Some(commune))
}

#[derive(serde::Deserialize)]
struct BriefPayload {
    #[serde(default)]
    cards: Vec<BriefCard>,
    #[serde(default)]
    questions: Vec<BriefQuestion>,
}

/// Machine-written overview cards and questions for one commune, if present in this build.
/// When `lang` is given (`de`, `fr`, `it`, `en`), returns that language's brief if available,
/// otherwise falls back to the commune's native language brief.
pub async fn brief_for(
    pool: &SqlitePool,
    bfs_id: i64,
    lang: Option<&str>,
) -> sqlx::Result<Option<CommuneBrief>> {
    let has_table: Option<(i64,)> = sqlx::query_as(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'commune_briefs'",
    )
    .fetch_optional(pool)
    .await?;
    if has_table.is_none() {
        return Ok(None);
    }
    let requested = lang.map(str::trim).map(str::to_ascii_lowercase);
    let mut row: Option<(String, String, String, String)> = None;
    if let Some(code) = requested.as_deref()
        && matches!(code, "de" | "fr" | "it" | "en")
    {
        row = sqlx::query_as(
            "SELECT language, payload, run_id, created_at FROM commune_briefs \
             WHERE bfs_id = ? AND language = ?",
        )
        .bind(bfs_id)
        .bind(code)
        .fetch_optional(pool)
        .await?;
    }
    if row.is_none() {
        row = sqlx::query_as(
            "SELECT b.language, b.payload, b.run_id, b.created_at \
             FROM commune_briefs b \
             LEFT JOIN communes c ON c.bfs_id = b.bfs_id \
             WHERE b.bfs_id = ? \
             ORDER BY CASE WHEN b.language = c.language THEN 0 ELSE 1 END, b.created_at ASC \
             LIMIT 1",
        )
        .bind(bfs_id)
        .fetch_optional(pool)
        .await?;
    }
    let Some((language, payload, run_id, created_at)) = row else {
        return Ok(None);
    };
    let Ok(parsed) = serde_json::from_str::<BriefPayload>(&payload) else {
        return Ok(None);
    };
    if parsed.cards.is_empty() && parsed.questions.is_empty() {
        return Ok(None);
    }
    Ok(Some(CommuneBrief {
        language,
        run_id,
        created_at,
        cards: parsed.cards,
        questions: parsed.questions,
    }))
}

/// Every commune of the register with its publications.
pub async fn register(pool: &SqlitePool) -> sqlx::Result<Vec<RegisterEntry>> {
    entries(pool, None).await
}

/// Register entries by canton and BFS id with their publications in file order: all, or one
/// commune's.
async fn entries(pool: &SqlitePool, bfs_id: Option<i64>) -> sqlx::Result<Vec<RegisterEntry>> {
    let only = |qb: &mut QueryBuilder<Sqlite>| {
        if let Some(bfs_id) = bfs_id {
            qb.push(" WHERE bfs_id = ").push_bind(bfs_id);
        }
    };
    let mut qb = QueryBuilder::new(
        "SELECT bfs_id, name, canton, status, website, vendor, reachable, checked, checked_by, \
         notes FROM register",
    );
    only(&mut qb);
    qb.push(" ORDER BY canton, bfs_id");
    let rows: Vec<RegisterRow> = qb.build_query_as().fetch_all(pool).await?;
    let mut qb = QueryBuilder::new(
        "SELECT bfs_id, body, kind, status, listing_url, \"from\", \"to\", cadence, obstacle, how \
         FROM register_publications",
    );
    only(&mut qb);
    qb.push(" ORDER BY bfs_id, position");
    let publications: Vec<Publication> = qb.build_query_as().fetch_all(pool).await?;
    let mut by_commune: HashMap<i64, Vec<Publication>> = HashMap::new();
    for p in publications {
        by_commune.entry(p.bfs_id).or_default().push(p);
    }
    Ok(rows
        .into_iter()
        .map(|r| {
            let publications = by_commune.remove(&r.bfs_id).unwrap_or_default();
            RegisterEntry::new(r, publications)
        })
        .collect())
}

/// `GET /api/communes/{bfs_id}/finances`: None when the archive does not have the commune.
pub async fn finances(pool: &SqlitePool, bfs_id: i64) -> sqlx::Result<Option<Finances>> {
    let known: Option<(i64,)> = sqlx::query_as("SELECT bfs_id FROM communes WHERE bfs_id = ?")
        .bind(bfs_id)
        .fetch_optional(pool)
        .await?;
    if known.is_none() {
        return Ok(None);
    }
    let years = sqlx::query_as(
        "SELECT year, kind, status, std FROM finance_years WHERE bfs_id = ? ORDER BY year, kind",
    )
    .bind(bfs_id)
    .fetch_all(pool)
    .await?;
    let values = sqlx::query_as(
        "SELECT year, kind, key, hundredths / 100.0 AS value, printed, unit, sha256, page, std, \
         own, run_id FROM finance_values WHERE bfs_id = ? ORDER BY year, kind, key",
    )
    .bind(bfs_id)
    .fetch_all(pool)
    .await?;
    Ok(Some(Finances {
        bfs_id,
        years,
        values,
    }))
}

/// Cantons where many communes have separate school municipalities, so a political municipality's
/// printed tax rate is not directly comparable across all communes in the canton.
const SPLIT_SCHOOL_CANTONS: [&str; 2] = ["ZH", "TG"];

/// `GET /api/cantons/{code}/finances`: latest plausible tax rate (`0 < rate < 1900`) and latest
/// accounts result per commune of `code` (case-insensitive), plus the canton's median tax rate
/// (omitted for cantons in `SPLIT_SCHOOL_CANTONS`). None for an unknown canton code.
pub async fn canton_finances(
    pool: &SqlitePool,
    code: &str,
) -> sqlx::Result<Option<CantonFinances>> {
    let canton = code.to_ascii_uppercase();
    let known: Option<(i64,)> =
        sqlx::query_as("SELECT bfs_id FROM communes WHERE canton = ? LIMIT 1")
            .bind(&canton)
            .fetch_optional(pool)
            .await?;
    if known.is_none() {
        return Ok(None);
    }

    let rows: Vec<(i64, String, i64, String, String, i64, f64)> = sqlx::query_as(
        "SELECT c.bfs_id, c.name, \
         (SELECT count(*) FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) AS documents, \
         f.key, f.kind, f.year, f.hundredths / 100.0 AS value \
         FROM finance_values f \
         JOIN communes c ON c.bfs_id = f.bfs_id \
         WHERE c.canton = ? \
           AND ((f.key = 'tax_rate' AND f.hundredths > 0 AND f.hundredths < 190000) \
                OR (f.key = 'result' AND f.kind = 'accounts')) \
         ORDER BY c.name, c.bfs_id, f.year DESC",
    )
    .bind(&canton)
    .fetch_all(pool)
    .await?;

    let mut by_commune: HashMap<i64, CantonCommuneFinance> = HashMap::new();
    for (bfs_id, name, documents, key, kind, year, value) in rows {
        let entry = by_commune
            .entry(bfs_id)
            .or_insert_with(|| CantonCommuneFinance {
                bfs_id,
                name,
                documents,
                tax_rate: None,
                tax_rate_year: None,
                result: None,
                result_year: None,
            });
        match key.as_str() {
            "tax_rate" => {
                let replace = match entry.tax_rate_year {
                    None => true,
                    Some(prev) => year > prev || (year == prev && kind == "accounts"),
                };
                if replace {
                    entry.tax_rate = Some(value);
                    entry.tax_rate_year = Some(year);
                }
            }
            "result" if entry.result_year.is_none_or(|prev| year > prev) => {
                entry.result = Some(value);
                entry.result_year = Some(year);
            }
            _ => {}
        }
    }

    let mut communes: Vec<CantonCommuneFinance> = by_commune.into_values().collect();
    communes.sort_by(|a, b| a.name.cmp(&b.name).then(a.bfs_id.cmp(&b.bfs_id)));

    let tax_rate_median = if SPLIT_SCHOOL_CANTONS.contains(&canton.as_str()) {
        None
    } else {
        let mut rates: Vec<f64> = communes.iter().filter_map(|c| c.tax_rate).collect();
        rates.sort_by(f64::total_cmp);
        if rates.is_empty() {
            None
        } else {
            let mid = rates.len() / 2;
            Some(if rates.len().is_multiple_of(2) {
                ((rates[mid - 1] + rates[mid]) / 2.0 * 100.0).round() / 100.0
            } else {
                rates[mid]
            })
        }
    };

    Ok(Some(CantonFinances {
        canton,
        tax_rate_median,
        communes,
    }))
}

#[cfg(test)]
mod tests {
    use super::name_matches;

    #[test]
    fn names_match_without_case_and_accents() {
        for q in ["Zürich", "zurich", "ZUERICH", "rich"] {
            assert!(name_matches("Zürich", q), "{q}");
        }
        assert!(name_matches("Zürich", "Zu\u{308}rich")); // a decomposed ü
        assert!(name_matches("Genève", "geneve"));
        assert!(name_matches("Delémont", "DELEMONT"));
        assert!(name_matches("Biel/Bienne", "bienne"));
        // punctuation and spaces do not count
        assert!(name_matches("St. Stephan", "St Stephan"));
        assert!(name_matches("Wangen-Brüttisellen", "wangen bruettisellen"));
        assert!(name_matches("Wangen-Brüttisellen", "Wangen Brüttisellen"));
        assert!(name_matches("L'Isle", "L’Isle"));
        assert!(name_matches("Rickenbach (ZH)", "rickenbach zh"));
        assert!(name_matches("Wil (SG)", " wil "));
        assert!(!name_matches("Bern", "basel"));
        assert!(!name_matches("Bern", "-")); // no letter: nothing, not everything
    }
}
