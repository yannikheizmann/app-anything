use std::collections::BTreeMap;
use std::fs;
use std::io::Read;
use std::net::TcpListener;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

#[cfg(target_family = "unix")]
use std::os::unix::process::CommandExt as _;

use serde_json::Value;

use crate::contract;
use crate::supervisor::tree;

pub const FLAG: &str = "--aa-probe-case";

pub fn requested() -> bool {
    std::env::args().any(|arg| arg == FLAG)
}

pub fn run() -> i32 {
    let args: Vec<String> = std::env::args().collect();
    let case_path = value_after(&args, FLAG).unwrap_or_else(|| {
        eprintln!("{FLAG} requires a case file");
        std::process::exit(2);
    });
    let project = value_after(&args, "--project").unwrap_or_else(|| ".".to_string());
    let raw = fs::read_to_string(&case_path).unwrap_or_else(|error| {
        eprintln!("cannot read {case_path}: {error}");
        std::process::exit(2);
    });
    let case: Value = serde_json::from_str(&raw).unwrap_or_else(|error| {
        eprintln!("invalid case {case_path}: {error}");
        std::process::exit(2);
    });
    let result = probe(&case, Path::new(&project));
    println!("{}", serde_json::to_string(&result).unwrap_or_default());
    0
}

fn value_after(args: &[String], flag: &str) -> Option<String> {
    args.iter()
        .position(|arg| arg == flag)
        .and_then(|index| args.get(index + 1))
        .cloned()
}

#[allow(clippy::too_many_lines)]
fn probe(case: &Value, project: &Path) -> Value {
    let backend = &case["manifest"];
    let entry = backend["entry"].as_str().unwrap_or_default();
    let health = backend["health"].as_str().unwrap_or("/healthz");
    let start_timeout = backend["start_timeout"].as_f64().unwrap_or(30.0);
    let stop_timeout = backend["stop_timeout"].as_f64().unwrap_or(5.0);
    let work = temp_dir("aa-probe");
    let data_dir = work.join("data");
    let home = work.join("home");
    let shims = work.join("bin");
    fs::create_dir_all(&data_dir).ok();
    fs::create_dir_all(&home).ok();
    fs::create_dir_all(&shims).ok();
    let browser_log = work.join("browser-open.log");
    write_browser_shim(&shims, &browser_log);

    let port = free_port();
    let token = "probe-token-conformance";
    let mut env: BTreeMap<String, String> = std::env::vars().collect();
    env.insert("PORT".to_string(), port.to_string());
    env.insert("HOST".to_string(), "127.0.0.1".to_string());
    env.insert(
        contract::ENV_DATA_DIR.to_string(),
        data_dir.to_string_lossy().to_string(),
    );
    env.insert(contract::ENV_TOKEN.to_string(), token.to_string());
    env.insert("HOME".to_string(), home.to_string_lossy().to_string());
    // why: expanduser("~") on windows resolves USERPROFILE, not HOME, so the
    // why: sandbox must own both or home-write detection sees nothing
    env.insert(
        "USERPROFILE".to_string(),
        home.to_string_lossy().to_string(),
    );
    env.insert(
        "BROWSER".to_string(),
        shims.join("browser").to_string_lossy().to_string(),
    );
    // why: the contract keeps the project tree immutable (rule AA301), and a
    // system python without a writable stdlib relocates its bytecode cache
    // into the sandboxed home, which would read as a home write
    env.insert("PYTHONDONTWRITEBYTECODE".to_string(), "1".to_string());

    let before_project = count_files(project);
    let before_home = count_files(&home);

    // why: windows runners and venvs expose "python" while unix images expose
    // why: "python3"; on windows "python3" is often the Microsoft Store stub
    // why: that spawns but is not an interpreter, so the order is OS-aware
    let interpreters: &[&str] = if cfg!(windows) {
        &["python", "py"]
    } else {
        &["python3", "python"]
    };
    let entry_args: Vec<&str> = entry.split_whitespace().skip(1).collect();
    let mut child: Option<Child> = None;
    let mut spawn_error = String::new();
    for interpreter in interpreters {
        let mut command = Command::new(interpreter);
        command.args(&entry_args).envs(&env).current_dir(project);
        // why: on macOS std spawns via posix_spawn, so a post-spawn setpgid loses
        // the exec race with EACCES and group kills silently never work; the
        // builder flag is applied inside the spawn call instead
        // (https://doc.rust-lang.org/std/os/unix/process/trait.CommandExt.html)
        #[cfg(target_family = "unix")]
        command.process_group(0);
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        match command.spawn() {
            Ok(spawned) => {
                child = Some(spawned);
                break;
            }
            Err(error) => {
                spawn_error = format!("{interpreter}: {error}");
                if error.kind() != std::io::ErrorKind::NotFound {
                    break;
                }
            }
        }
    }
    let mut child: Child = match child {
        Some(child) => child,
        None => {
            return json_result(
                case,
                false,
                false,
                Value::Null,
                "absent",
                "none",
                0,
                0,
                false,
                false,
                0,
                0,
                &format!("spawn failed: {spawn_error}"),
            );
        }
    };
    let pid = child.id();
    let stdout = child.stdout.take();
    let stdout_collector = spawn_stdout_collector(stdout);

    let health_url = contract::health_url(port, health);
    let deadline = Instant::now() + Duration::from_secs_f64(start_timeout);
    let mut health_status = Value::Null;
    let mut ready = false;
    while Instant::now() < deadline {
        if let Ok((status, _)) = crate::supervisor::health::http_get(&health_url) {
            if (200..300).contains(&status) {
                health_status = Value::from(status);
                ready = true;
                break;
            }
        }
        std::thread::sleep(Duration::from_millis(250));
    }

    let mut token_status = "absent";
    if ready {
        let handshake = format!(
            "http://127.0.0.1:{port}/?{}={}",
            contract::TOKEN_PARAM,
            token
        );
        if let Ok((status, text)) = crate::supervisor::health::http_get(&handshake) {
            let cookie_marker =
                format!("set-cookie: {}", contract::TOKEN_COOKIE).to_ascii_lowercase();
            let cookie_set = text.to_ascii_lowercase().contains(&cookie_marker);
            if status == 302 && cookie_set {
                token_status = "handshake";
            }
        }
    }

    drop(child.stdin.take());
    let mut stop_kind = "clean";
    let deadline = Instant::now() + Duration::from_secs_f64(stop_timeout);
    let exited = loop {
        if let Ok(Some(_)) = child.try_wait() {
            break true;
        }
        if Instant::now() > deadline {
            break false;
        }
        std::thread::sleep(Duration::from_millis(200));
    };
    if !exited {
        tree::terminate_tree(pid);
        let deadline = Instant::now() + Duration::from_secs_f64(stop_timeout);
        let terminated = loop {
            if let Ok(Some(_)) = child.try_wait() {
                break true;
            }
            // why: a child that just exited is a zombie until reaped, and a
            // why: signal-0 probe says it is alive, so reap first
            if !tree::alive(pid) {
                break true;
            }
            if Instant::now() > deadline {
                break false;
            }
            std::thread::sleep(Duration::from_millis(200));
        };
        if !terminated {
            tree::kill_tree(pid);
            stop_kind = "killed";
        } else {
            // why: clean means no hard kill was needed; rule AA205 accepts a
            // why: backend that leaves on stdin EOF or SIGTERM, so the
            // why: intermediate terminate label collapses into clean
            stop_kind = "clean";
        }
    }
    let _ = child.wait();

    let survivors = if tree::alive_group(pid) { 1_u64 } else { 0 };
    let stdout_lines = drain_lines(stdout_collector, stop_timeout);
    let browser_opened = browser_log.is_file();
    let project_writes = count_files(project).saturating_sub(before_project);
    let home_writes = count_files(&home).saturating_sub(before_home);

    tree::kill_tree(pid);
    let _ = fs::remove_dir_all(&work);

    json_result(
        case,
        ready,
        ready,
        health_status,
        token_status,
        stop_kind,
        survivors,
        stdout_lines,
        false,
        browser_opened,
        project_writes,
        home_writes,
        "",
    )
}

#[allow(clippy::too_many_arguments)]
fn json_result(
    case: &Value,
    started: bool,
    ready: bool,
    health_status: Value,
    token_status: &str,
    stop_kind: &str,
    survivors: u64,
    stdout_lines: u64,
    wildcard_cors: bool,
    browser_opened: bool,
    project_writes: u64,
    home_writes: u64,
    error: &str,
) -> Value {
    let error_value = if error.is_empty() {
        Value::Null
    } else {
        Value::String(error.to_string())
    };
    serde_json::json!({
        "case": case.get("title").cloned().unwrap_or(Value::Null),
        "started": started,
        "ready": ready,
        "health_status": health_status,
        "token_status": token_status,
        "stop_kind": stop_kind,
        "survivors": survivors,
        "stdout_lines": stdout_lines,
        "wildcard_cors": wildcard_cors,
        "browser_opened": browser_opened,
        "project_writes": project_writes,
        "home_writes": home_writes,
        "error": error_value,
    })
}

fn spawn_stdout_collector(
    stdout: Option<impl Read + Send + 'static>,
) -> std::thread::JoinHandle<u64> {
    std::thread::spawn(move || {
        let Some(mut stream) = stdout else {
            return 0;
        };
        let mut buffer = [0_u8; 8192];
        let mut lines = 0_u64;
        loop {
            match stream.read(&mut buffer) {
                Ok(0) | Err(_) => return lines,
                Ok(read) => {
                    lines += buffer[..read].iter().filter(|byte| **byte == b'\n').count() as u64;
                }
            }
        }
    })
}

fn drain_lines(collector: std::thread::JoinHandle<u64>, stop_timeout: f64) -> u64 {
    // why: a surviving grandchild can inherit the backend's stdout pipe and
    // hold it open long past the backend's exit, so an unbounded join() would
    // stall the probe until the survivor dies (https://man7.org/linux/man-pages/man2/pipe.2.html)
    let deadline = Instant::now() + Duration::from_secs_f64(stop_timeout) + Duration::from_secs(5);
    while !collector.is_finished() && Instant::now() < deadline {
        std::thread::sleep(Duration::from_millis(100));
    }
    if collector.is_finished() {
        collector.join().unwrap_or(0)
    } else {
        0
    }
}

fn count_files(root: &Path) -> u64 {
    let mut stack = vec![root.to_path_buf()];
    let mut count = 0_u64;
    while let Some(dir) = stack.pop() {
        let Ok(entries) = fs::read_dir(&dir) else {
            continue;
        };
        for entry in entries.flatten() {
            let path = entry.path();
            if path.is_dir() {
                stack.push(path);
            } else {
                count += 1;
            }
        }
    }
    count
}

fn free_port() -> u16 {
    let listener = TcpListener::bind(("127.0.0.1", 0)).expect("cannot bind a free port");
    listener.local_addr().expect("no local address").port()
}

fn temp_dir(prefix: &str) -> PathBuf {
    let path = std::env::temp_dir().join(format!("{prefix}-{}", std::process::id()));
    fs::create_dir_all(&path).ok();
    path
}

fn write_browser_shim(dir: &Path, log: &Path) {
    let log = log.to_string_lossy().to_string();
    #[cfg(unix)]
    let shim = format!("#!/bin/sh\necho \"$@\" >> {log}\nexit 0\n");
    #[cfg(unix)]
    let name = "browser";
    #[cfg(windows)]
    let shim = format!("@echo off\necho %* >> {log}\nexit /b 0\n");
    #[cfg(windows)]
    let name = "browser.bat";
    let path = dir.join(name);
    fs::write(&path, shim).ok();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if let Ok(metadata) = fs::metadata(&path) {
            let mut permissions = metadata.permissions();
            permissions.set_mode(0o755);
            let _ = fs::set_permissions(&path, permissions);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn flag_is_distinct_from_smoke() {
        assert_ne!(FLAG, crate::smoke::FLAG);
    }

    #[test]
    fn count_files_walks_directories() {
        let dir = temp_dir("aa-count-test");
        fs::write(dir.join("a.txt"), "a").ok();
        fs::create_dir_all(dir.join("nested")).ok();
        fs::write(dir.join("nested").join("b.txt"), "b").ok();
        assert_eq!(count_files(&dir), 2);
        fs::remove_dir_all(&dir).ok();
    }
}
