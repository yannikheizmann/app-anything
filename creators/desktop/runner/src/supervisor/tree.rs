pub trait ManagedProcess: Send + Sync {
    fn pid(&self) -> u32;
    fn terminate(&self, timeout: f64);
    fn wait(&self) -> Option<i32>;
}

pub fn put_process_in_group(pid: u32) {
    #[cfg(target_family = "unix")]
    {
        unsafe {
            let _ = setpgid(pid as i32, pid as i32);
        }
    }
    #[cfg(not(target_family = "unix"))]
    {
        let _ = pid;
    }
}

pub fn terminate_tree(pid: u32) {
    #[cfg(target_family = "unix")]
    {
        unsafe {
            let _ = kill(-(pid as i32), SIGTERM);
        }
    }
    #[cfg(not(target_family = "unix"))]
    {
        let _ = run_taskkill(&["/T", "/PID", &pid.to_string()]);
    }
}

pub fn kill_tree(pid: u32) {
    #[cfg(target_family = "unix")]
    {
        unsafe {
            let _ = kill(-(pid as i32), SIGKILL);
        }
    }
    #[cfg(not(target_family = "unix"))]
    {
        let _ = run_taskkill(&["/T", "/F", "/PID", &pid.to_string()]);
    }
}

pub fn alive(pid: u32) -> bool {
    #[cfg(target_family = "unix")]
    {
        unsafe { kill(pid as i32, 0) == 0 }
    }
    #[cfg(not(target_family = "unix"))]
    {
        let output = run_tasklist(&["/FI", &format!("PID eq {pid}")]);
        match output {
            Ok(stdout) => stdout.contains(&pid.to_string()),
            Err(_) => false,
        }
    }
}

pub fn alive_group(pid: u32) -> bool {
    #[cfg(target_family = "unix")]
    {
        unsafe { kill(-(pid as i32), 0) == 0 }
    }
    #[cfg(not(target_family = "unix"))]
    {
        alive(pid)
    }
}

#[cfg(not(target_family = "unix"))]
fn run_taskkill(args: &[&str]) -> Result<std::process::Output, std::io::Error> {
    std::process::Command::new("taskkill").args(args).output()
}

#[cfg(not(target_family = "unix"))]
fn run_tasklist(args: &[&str]) -> Result<String, std::io::Error> {
    std::process::Command::new("tasklist")
        .args(args)
        .output()
        .map(|output| String::from_utf8_lossy(&output.stdout).to_string())
}

#[cfg(target_family = "unix")]
const SIGTERM: i32 = 15;

#[cfg(target_family = "unix")]
const SIGKILL: i32 = 9;

#[cfg(target_family = "unix")]
extern "C" {
    fn setpgid(pid: i32, pgid: i32) -> i32;
    fn kill(pgid: i32, signal: i32) -> i32;
}
