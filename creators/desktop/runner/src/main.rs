mod contract;
mod error_view;
mod manifest;
mod probe;
mod smoke;
mod supervisor;
mod window;

use std::sync::Arc;
use tauri::Manager;

use crate::supervisor::Supervisor;

fn main() {
    if probe::requested() {
        let code = probe::run();
        std::process::exit(code);
    }
    let resources = manifest::resource_dir();
    let app_manifest = manifest::load(&resources);
    if smoke::requested() {
        let code = smoke::run(&resources, &app_manifest);
        std::process::exit(code);
    }
    let supervisor = Arc::new(Supervisor::new(app_manifest.clone()));
    let supervisor_for_setup = supervisor.clone();
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _argv, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_window_state::Builder::default().build())
        .invoke_handler(tauri::generate_handler![
            supervisor::commands::backend_status,
            supervisor::commands::backend_log_tail
        ])
        .setup(move |app| {
            let supervisor = supervisor_for_setup.clone();
            app.manage(supervisor.clone());
            if let Some(window) = window::window_of(app) {
                window::restrict_navigation(window.clone(), supervisor.clone());
                window::show_error_when_unhealthy(window, supervisor.clone());
            }
            std::thread::spawn(move || supervisor.start());
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("the aa-runner window failed to start");
}
