use std::io::{Read, Write};
use std::net::TcpStream;
use std::time::{Duration, Instant};

use crate::contract;

const POLL_INTERVAL: Duration = Duration::from_millis(250);

pub fn wait_ready(port: u16, health_path: &str, timeout: f64) -> Result<(), String> {
    let url = contract::health_url(port, health_path);
    let deadline = Instant::now() + Duration::from_secs_f64(timeout);
    let mut polls = 0u32;
    while Instant::now() < deadline {
        polls += 1;
        if let Ok((status, _body)) = http_get(&url) {
            if (200..500).contains(&status) {
                return Ok(());
            }
        }
        std::thread::sleep(POLL_INTERVAL);
    }
    Err(format!("backend not healthy after {polls} polls on {url}"))
}

pub fn http_get(url: &str) -> Result<(u16, String), String> {
    let (host, port, path) = parse_url(url)?;
    let mut stream =
        TcpStream::connect((host.as_str(), port)).map_err(|error| error.to_string())?;
    let request = format!("GET {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n");
    stream
        .write_all(request.as_bytes())
        .map_err(|error| error.to_string())?;
    let mut raw = Vec::new();
    stream
        .read_to_end(&mut raw)
        .map_err(|error| error.to_string())?;
    let text = String::from_utf8_lossy(&raw).to_string();
    let status = text
        .split_whitespace()
        .nth(1)
        .and_then(|code| code.parse::<u16>().ok())
        .unwrap_or(0);
    Ok((status, text))
}

fn parse_url(url: &str) -> Result<(String, u16, String), String> {
    let rest = url
        .strip_prefix("http://")
        .ok_or_else(|| format!("only http URLs are supported: {url}"))?;
    let (authority, path) = rest.split_once('/').unwrap_or((rest, ""));
    let (host, port) = match authority.rsplit_once(':') {
        Some((host, port)) => (host.to_string(), port.parse::<u16>().unwrap_or(80)),
        None => (authority.to_string(), 80),
    };
    Ok((host, port, format!("/{path}")))
}
