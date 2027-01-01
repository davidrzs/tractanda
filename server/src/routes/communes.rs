//! `/api/communes`, `/api/communes/{bfs_id}`, `/api/communes/{bfs_id}/finances`, `/api/register`.

use axum::Json;
use axum::extract::State;
use rmcp::schemars::JsonSchema;
use serde::Deserialize;

use crate::AppState;
use crate::db::communes;
use crate::error::{ApiError, ApiResult, Path, Query};
use crate::models::{CantonFinances, Commune, CommuneDetail, Finances, RegisterEntry};

#[derive(Debug, Default, Deserialize, JsonSchema)]
#[schemars(crate = "rmcp::schemars")]
pub struct DetailQuery {
    /// Preferred language (`de`, `fr`, `it`, `en`) for the commune's overview brief.
    pub lang: Option<String>,
}

pub async fn list(State(state): State<AppState>) -> ApiResult<Vec<Commune>> {
    Ok(Json(communes::list(&state.db).await?))
}

pub async fn detail(
    State(state): State<AppState>,
    Path(bfs_id): Path<i64>,
    Query(query): Query<DetailQuery>,
) -> ApiResult<CommuneDetail> {
    communes::detail(&state.db, bfs_id, query.lang.as_deref())
        .await?
        .map(Json)
        .ok_or_else(|| ApiError::not_found("commune not found"))
}

pub async fn finances(
    State(state): State<AppState>,
    Path(bfs_id): Path<i64>,
) -> ApiResult<Finances> {
    communes::finances(&state.db, bfs_id)
        .await?
        .map(Json)
        .ok_or_else(|| ApiError::not_found("commune not found"))
}

pub async fn canton_finances(
    State(state): State<AppState>,
    Path(code): Path<String>,
) -> ApiResult<CantonFinances> {
    communes::canton_finances(&state.db, &code)
        .await?
        .map(Json)
        .ok_or_else(|| ApiError::not_found("canton not found"))
}

pub async fn register(State(state): State<AppState>) -> ApiResult<Vec<RegisterEntry>> {
    Ok(Json(communes::register(&state.db).await?))
}
