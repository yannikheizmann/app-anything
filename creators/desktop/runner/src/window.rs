use std::sync::Arc;
use std::time::Duration;

use tauri::{App, Manager, WebviewWindow};

use crate::error_view;
use crate::supervisor::Supervisor;

const POLL_INTERVAL: Duration = Duration::from_millis(1000);
const ERROR_STATES: [&str; 3] = ["crashed", "unhealthy", "spawn-failed"];

pub fn restrict_navigation(window: WebviewWindow, supervisor: Arc<Supervisor>) {
    window.on_navigation(move |url| {
        let scheme = url.scheme();
        if scheme == "tauri" || scheme == "http" || scheme == "https" {
            let host = url.host_str().unwrap_or_default();
            return host == "127.0.0.1" || host == "localhost" || host.ends_with(".localhost");
        }
        false
    });
    let _ = supervisor;
}

pub fn show_error_when_unhealthy(window: WebviewWindow, supervisor: Arc<Supervisor>) {
    std::thread::spawn(move || {
        loop {
            std::thread::sleep(POLL_INTERVAL);
            let state = supervisor.state();
            if ERROR_STATES.contains(&state.as_str()) {
                let page = error_view::page(&state);
                if let Ok(script) = serde_json::to_string(&page) {
                    let _ = window.eval(&format!("document.open();document.write({script});document.close();"));
                }
                return;
            }
        }
    });
}

pub fn window_of(app: &App) -> Option<WebviewWindow> {
    app.get_webview_window("main")
}
