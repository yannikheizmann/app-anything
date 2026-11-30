use std::collections::HashMap;
use std::process::{Child, Command};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use crate::manifest::Backend;
use crate::supervisor::tree::{self, ManagedProcess};

const POLL_INTERVAL: Duration = Duration::from_millis(500);

pub struct SpawnedProcess {
    pid: u32,
    child: Mutex<Option<Child>>,
}

impl ManagedProcess for SpawnedProcess {
    fn pid(&self) -> u32 {
        self.pid
    }

    fn terminate(&self, timeout: f64) {
        tree::terminate_tree(self.pid);
        let deadline = Instant::now() + Duration::from_secs_f64(timeout);
        while Instant::now() < deadline {
            if !tree::alive(self.pid) {
                return;
            }
            std::thread::sleep(POLL_INTERVAL);
        }
        tree::kill_tree(self.pid);
    }

    fn wait(&self) -> Option<i32> {
        if let Ok(mut guard) = self.child.lock() {
            if let Some(mut child) = guard.take() {
                return child.wait().ok().and_then(|status| status.code());
            }
        }
        while tree::alive(self.pid) {
            std::thread::sleep(POLL_INTERVAL);
        }
        None
    }
}

pub fn spawn(backend: &Backend, env: &HashMap<String, String>) -> Result<Box<dyn ManagedProcess>, String> {
    let Some((program, args)) = backend.entry.split_first() else {
        return Err("backend entry is empty".to_string());
    };
    let cwd = std::env::current_dir()
        .map(|dir| dir.join("backend"))
        .unwrap_or_else(|_| "backend".into());
    let mut command = Command::new(program);
    command
        .args(args)
        .envs(env)
        .current_dir(cwd)
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null());
    let child = command.spawn().map_err(|error| format!("{program}: {error}"))?;
    let pid = child.id();
    tree::put_process_in_group(pid);
    Ok(Box::new(SpawnedProcess {
        pid,
        child: Mutex::new(Some(child)),
    }))
}
