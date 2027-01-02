//! What the crawler-facing pages read: the archive's totals, the communes and cantons with
//! documents, the sitemap's communes and the facts of a commune or canton page.

use sqlx::SqlitePool;

use crate::db::{communes, documents};
use crate::models::{BriefCommune, CommuneDetail, CommuneRef, DocumentPage, PageTotals};

/// Documents and the communes that link them.
pub async fn totals(pool: &SqlitePool) -> sqlx::Result<PageTotals> {
    sqlx::query_as(
        "SELECT (SELECT count(*) FROM documents) AS documents, \
         (SELECT count(DISTINCT bfs_id) FROM document_communes) AS communes",
    )
    .fetch_one(pool)
    .await
}

/// Communes with at least one document, by name.
pub async fn communes_with_documents(pool: &SqlitePool) -> sqlx::Result<Vec<CommuneRef>> {
    sqlx::query_as(
        "SELECT c.bfs_id, c.name, c.canton FROM communes c \
         WHERE EXISTS (SELECT 1 FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) \
         ORDER BY c.name, c.bfs_id",
    )
    .fetch_all(pool)
    .await
}

/// The sitemap's communes: those of the archive with documents.
pub async fn sitemap(pool: &SqlitePool) -> sqlx::Result<Vec<i64>> {
    // communes with documents only: a page without any has nothing to find
    sqlx::query_scalar(
        "SELECT bfs_id FROM communes c WHERE EXISTS \
         (SELECT 1 FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) ORDER BY bfs_id",
    )
    .fetch_all(pool)
    .await
}

/// The cantons with documents, by code.
pub async fn cantons_with_documents(pool: &SqlitePool) -> sqlx::Result<Vec<String>> {
    sqlx::query_scalar(
        "SELECT DISTINCT c.canton FROM communes c WHERE EXISTS \
         (SELECT 1 FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) ORDER BY c.canton",
    )
    .fetch_all(pool)
    .await
}

/// A canton's communes by name, each with its documents.
pub async fn canton(pool: &SqlitePool, code: &str) -> sqlx::Result<Vec<BriefCommune>> {
    communes::brief(pool, Some(code), None).await
}

/// A commune with the first page of its documents, as `/api/documents?commune=` gives it; None
/// when the archive does not have the commune. Links start with `base`.
pub async fn commune(
    pool: &SqlitePool,
    bfs_id: i64,
    base: &str,
) -> sqlx::Result<Option<(CommuneDetail, DocumentPage)>> {
    let Some(commune) = communes::detail(pool, bfs_id, None).await? else {
        return Ok(None);
    };
    let search = documents::Search {
        commune: Some(bfs_id),
        ..Default::default()
    };
    let documents = documents::search(pool, &search, base).await?;
    Ok(Some((commune, documents)))
}

/// Up to `limit` nearby communes with documents, matching the front end's neighbour list: nearest
/// by great-circle distance when coordinates are known, otherwise the canton's communes with the
/// most documents.
pub async fn neighbours(
    pool: &SqlitePool,
    bfs_id: i64,
    canton: &str,
    lat: Option<f64>,
    lon: Option<f64>,
    limit: usize,
) -> sqlx::Result<Vec<CommuneRef>> {
    if let (Some(lat1), Some(lon1)) = (lat, lon) {
        let rows: Vec<(i64, String, String, f64, f64)> = sqlx::query_as(
            "SELECT c.bfs_id, c.name, c.canton, c.lat, c.lon FROM communes c \
             WHERE c.bfs_id != ? AND c.lat IS NOT NULL AND c.lon IS NOT NULL \
               AND EXISTS (SELECT 1 FROM document_communes dc WHERE dc.bfs_id = c.bfs_id)",
        )
        .bind(bfs_id)
        .fetch_all(pool)
        .await?;
        let mut ranked: Vec<(f64, CommuneRef)> = rows
            .into_iter()
            .map(|(id, name, canton, lat2, lon2)| {
                (
                    km_between(lat1, lon1, lat2, lon2),
                    CommuneRef {
                        bfs_id: id,
                        name,
                        canton,
                    },
                )
            })
            .collect();
        ranked.sort_by(|a, b| {
            a.0.total_cmp(&b.0)
                .then_with(|| a.1.bfs_id.cmp(&b.1.bfs_id))
        });
        return Ok(ranked.into_iter().take(limit).map(|(_, c)| c).collect());
    }
    sqlx::query_as(
        "SELECT c.bfs_id, c.name, c.canton FROM communes c \
         WHERE c.bfs_id != ? AND c.canton = ? \
           AND EXISTS (SELECT 1 FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) \
         ORDER BY (SELECT count(*) FROM document_communes dc WHERE dc.bfs_id = c.bfs_id) DESC, \
                  c.name ASC \
         LIMIT ?",
    )
    .bind(bfs_id)
    .bind(canton)
    .bind(i64::try_from(limit).unwrap_or(6))
    .fetch_all(pool)
    .await
}

fn km_between(lat1: f64, lon1: f64, lat2: f64, lon2: f64) -> f64 {
    let d_lat = (lat2 - lat1).to_radians();
    let d_lon = (lon2 - lon1).to_radians();
    let a = (d_lat / 2.0).sin().powi(2)
        + lat1.to_radians().cos() * lat2.to_radians().cos() * (d_lon / 2.0).sin().powi(2);
    6371.0 * 2.0 * a.sqrt().atan2((1.0 - a).max(0.0).sqrt())
}
