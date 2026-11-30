use std::sync::Arc;
use std::time::Duration;

use tauri::{App, Url, WebviewWindow, WebviewWindowBuilder};

use crate::error_view;
use crate::manifest::Manifest;
use crate::supervisor::Supervisor;

const POLL_INTERVAL: Duration = Duration::from_millis(500);
const ERROR_STATES: [&str; 3] = ["crashed", "unhealthy", "spawn-failed"];

pub fn build(app: &App, manifest: &Manifest) -> Result<WebviewWindow, tauri::Error> {
    let window = &manifest.window;
    WebviewWindowBuilder::new(app, "main", tauri::WebviewUrl::App("index.html".into()))
        .title(
            window
                .title
                .clone()
                .unwrap_or_else(|| manifest.name.clone()),
        )
        .inner_size(
            window.width.unwrap_or(1200.0),
            window.height.unwrap_or(800.0),
        )
        .min_inner_size(
            window.min_width.unwrap_or(480.0),
            window.min_height.unwrap_or(320.0),
        )
        .resizable(window.resizable.unwrap_or(true))
        .on_navigation(allowed)
        .build()
}

fn allowed(url: &Url) -> bool {
    let scheme = url.scheme();
    if scheme != "tauri" && scheme != "http" && scheme != "https" && scheme != "data" {
        return false;
    }
    let host = url.host_str().unwrap_or_default();
    host == "127.0.0.1" || host == "localhost" || host.ends_with(".localhost") || host.is_empty()
}

pub fn wire_backend(window: WebviewWindow, supervisor: Arc<Supervisor>) {
    if !supervisor.serves_backend() {
        return;
    }
    let backend_url = format!(
        "http://127.0.0.1:{}/?app_token={}",
        supervisor.port, supervisor.token
    );
    std::thread::spawn(move || {
        let mut navigated = false;
        loop {
            let state = supervisor.state();
            if ERROR_STATES.contains(&state.as_str()) {
                let page = error_view::page(&supervisor.name(), &supervisor.version(), &state);
                if let Ok(script) = serde_json::to_string(&page) {
                    let _ = window.eval(format!(
                        "document.open();document.write({script});document.close();"
                    ));
                }
                return;
            }
            if !navigated && state == "ready" {
                navigated = true;
                if let Ok(parsed) = backend_url.parse::<Url>() {
                    let _ = window.navigate(parsed);
                }
            }
            if navigated && state == "exited" {
                let page = error_view::page(&supervisor.name(), &supervisor.version(), &state);
                if let Ok(script) = serde_json::to_string(&page) {
                    let _ = window.eval(format!(
                        "document.open();document.write({script});document.close();"
                    ));
                }
                return;
            }
            std::thread::sleep(POLL_INTERVAL);
        }
    });
}
