pub mod commands;
pub(crate) mod health;
mod logs;
mod orphans;
mod restart;
mod spawn;
pub(crate) mod tree;

use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

use crate::contract;
use crate::manifest::{Backend, Manifest};

pub struct Supervisor {
    manifest: Manifest,
    resources: PathBuf,
    running: AtomicBool,
    pub port: u16,
    pub token: String,
    state: Mutex<String>,
    logs: logs::RotatingLog,
}

impl Supervisor {
    pub fn new(manifest: Manifest, resources: PathBuf) -> Self {
        let port = free_port();
        Self {
            manifest,
            resources,
            running: AtomicBool::new(false),
            port,
            token: new_token(),
            state: Mutex::new("starting".to_string()),
            logs: logs::RotatingLog::new(),
        }
    }

    pub fn start(&self) {
        let backend = match self.manifest.backend.clone() {
            Some(backend) if !backend.entry.is_empty() => backend,
            _ => {
                self.set_state("static");
                return;
            }
        };
        orphans::sweep(&self.manifest.id);
        self.run_backend(&backend);
    }

    fn run_backend(&self, backend: &Backend) {
        let data_dir = data_dir(&self.manifest.id);
        std::fs::create_dir_all(&data_dir).ok();
        let env = contract::environment(self.port, &self.token, &data_dir, std::process::id());
        for attempt in restart::schedule() {
            match spawn::spawn(backend, &env, &self.resources.join("backend")) {
                Ok(handle) => {
                    orphans::record(&self.manifest.id, std::process::id(), handle.pid());
                    self.set_state("starting");
                    match health::wait_ready(self.port, &backend.health, backend.start_timeout) {
                        Ok(()) => {
                            self.set_state("ready");
                            self.running.store(true, Ordering::SeqCst);
                            match handle.wait() {
                                Some(0) => self.set_state("exited"),
                                Some(code) => {
                                    self.push_log(&format!("backend exited with code {code}"));
                                    self.set_state("crashed");
                                }
                                None => self.set_state("gone"),
                            }
                            self.running.store(false, Ordering::SeqCst);
                            orphans::forget(&self.manifest.id, handle.pid());
                        }
                        Err(error) => {
                            handle.terminate(backend.stop_timeout);
                            orphans::forget(&self.manifest.id, handle.pid());
                            self.push_log(&format!("health check failed: {error}"));
                            self.set_state("unhealthy");
                        }
                    }
                }
                Err(error) => {
                    self.push_log(&format!("spawn failed: {error}"));
                    self.set_state("spawn-failed");
                }
            }
            if !restart::should_retry(attempt) {
                break;
            }
            std::thread::sleep(restart::delay(attempt));
        }
    }

    pub fn serves_backend(&self) -> bool {
        matches!(self.manifest.backend.as_ref(), Some(backend) if !backend.entry.is_empty())
    }

    pub fn name(&self) -> String {
        self.manifest.name.clone()
    }

    pub fn version(&self) -> String {
        self.manifest.version.clone()
    }

    pub fn state(&self) -> String {
        self.state
            .lock()
            .map(|state| state.clone())
            .unwrap_or_default()
    }

    pub fn log_tail(&self, lines: usize) -> Vec<String> {
        self.logs.tail(lines)
    }

    fn set_state(&self, value: &str) {
        if let Ok(mut state) = self.state.lock() {
            *state = value.to_string();
        }
    }

    fn push_log(&self, line: &str) {
        self.logs.push(line);
    }
}

pub fn free_port() -> u16 {
    std::net::TcpListener::bind(("127.0.0.1", 0))
        .expect("no free port available")
        .local_addr()
        .expect("bound socket has a local address")
        .port()
}

pub fn new_token() -> String {
    let mut bytes = [0u8; 32];
    getrandom(&mut bytes);
    hex(&bytes)
}

pub fn data_dir(app_id: &str) -> PathBuf {
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
    let base = if cfg!(target_os = "macos") {
        format!("{home}/Library/Application Support")
    } else if cfg!(target_os = "windows") {
        std::env::var("LOCALAPPDATA").unwrap_or(home)
    } else {
        format!("{home}/.local/share")
    };
    PathBuf::from(base).join(app_id)
}

fn getrandom(buffer: &mut [u8; 32]) {
    getrandom::getrandom(buffer).expect("the OS random source failed");
}

fn hex(bytes: &[u8]) -> String {
    let mut text = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        text.push_str(&format!("{byte:02x}"));
    }
    text
}
