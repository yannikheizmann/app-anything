use std::collections::HashMap;
use std::path::Path;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

#[cfg(target_family = "unix")]
use std::os::unix::process::CommandExt;

use crate::manifest::Backend;
use crate::supervisor::tree::{self, ManagedProcess};

const POLL_INTERVAL: Duration = Duration::from_millis(500);

pub struct SpawnedProcess {
    pid: u32,
    child: Mutex<Option<Child>>,
    stdin: Mutex<Option<ChildStdin>>,
}

impl ManagedProcess for SpawnedProcess {
    fn pid(&self) -> u32 {
        self.pid
    }

    fn terminate(&self, timeout: f64) {
        // why: the contract's graceful stop closes the backend's stdin first
        // (rule AA205), so stdin-driven shutdowns get a chance before signals
        // escalate from TERM to KILL
        if let Ok(mut guard) = self.stdin.lock() {
            guard.take();
        }
        if !self.await_exit(timeout) {
            tree::terminate_tree(self.pid);
            if !self.await_exit(timeout) {
                tree::kill_tree(self.pid);
            }
        }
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

impl SpawnedProcess {
    fn await_exit(&self, timeout: f64) -> bool {
        let deadline = Instant::now() + Duration::from_secs_f64(timeout);
        while Instant::now() < deadline {
            if !tree::alive(self.pid) {
                return true;
            }
            std::thread::sleep(POLL_INTERVAL);
        }
        tree::alive(self.pid)
    }
}

pub fn spawn(
    backend: &Backend,
    env: &HashMap<String, String>,
    cwd: &Path,
) -> Result<Box<dyn ManagedProcess>, String> {
    let Some((program, args)) = backend.entry.split_first() else {
        return Err("backend entry is empty".to_string());
    };
    let mut command = Command::new(program);
    command.args(args).envs(env).current_dir(cwd);
    // why: on macOS std spawns via posix_spawn, so a post-spawn setpgid loses
    // the exec race with EACCES and group kills silently never work; the
    // builder flag is applied inside the spawn call instead
    // (https://doc.rust-lang.org/std/os/unix/process/trait.CommandExt.html)
    #[cfg(target_family = "unix")]
    command.process_group(0);
    // why: a gui app's inherited stdin is at eof, which contract-obeying
    // backends read as a shutdown signal (rule AA205), so the supervisor owns
    // a pipe that stays open until the stop sequence closes it
    command
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    let mut child = command
        .spawn()
        .map_err(|error| format!("{program}: {error}"))?;
    let pid = child.id();
    let stdin = child.stdin.take();
    Ok(Box::new(SpawnedProcess {
        pid,
        child: Mutex::new(Some(child)),
        stdin: Mutex::new(stdin),
    }))
}
