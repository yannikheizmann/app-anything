use std::path::PathBuf;

use crate::supervisor::tree;

pub fn record(app_id: &str, parent_pid: u32, backend_pid: u32) {
    let dir = marker_dir(app_id);
    std::fs::create_dir_all(&dir).ok();
    let _ = std::fs::write(dir.join(backend_pid.to_string()), format!("{parent_pid}\n"));
}

pub fn forget(app_id: &str, backend_pid: u32) {
    let _ = std::fs::remove_file(marker_dir(app_id).join(backend_pid.to_string()));
}

pub fn sweep(app_id: &str) {
    let Ok(entries) = std::fs::read_dir(marker_dir(app_id)) else {
        return;
    };
    for entry in entries.flatten() {
        let Ok(text) = std::fs::read_to_string(entry.path()) else {
            continue;
        };
        let mut lines = text.lines();
        let (Some(parent), Some(backend)) = (lines.next(), lines.next()) else {
            let _ = std::fs::remove_file(entry.path());
            continue;
        };
        let (Ok(parent), Ok(backend)) = (parent.parse::<u32>(), backend.parse::<u32>()) else {
            let _ = std::fs::remove_file(entry.path());
            continue;
        };
        if !tree::alive(backend) || !tree::alive(parent) {
            if tree::alive(backend) {
                tree::kill_tree(backend);
            }
            let _ = std::fs::remove_file(entry.path());
        }
    }
}

fn marker_dir(app_id: &str) -> PathBuf {
    std::env::temp_dir().join(format!("app-anything-{app_id}"))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sweep_ignores_missing_dir() {
        sweep("app.test-nonexistent");
    }
}
