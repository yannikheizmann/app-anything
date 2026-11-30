use std::sync::Arc;

use tauri::State;

use crate::supervisor::Supervisor;

#[tauri::command]
pub fn backend_status(supervisor: State<'_, Arc<Supervisor>>) -> String {
    supervisor.state()
}

#[tauri::command]
pub fn backend_log_tail(
    supervisor: State<'_, Arc<Supervisor>>,
    lines: Option<usize>,
) -> Vec<String> {
    supervisor.log_tail(lines.unwrap_or(50))
}
