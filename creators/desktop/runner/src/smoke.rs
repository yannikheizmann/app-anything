use std::path::Path;

use crate::manifest::Manifest;

pub const FLAG: &str = "--aa-smoke";

pub fn requested() -> bool {
    std::env::args().any(|arg| arg == FLAG)
}

pub fn run(resources: &Path, manifest: &Manifest) -> i32 {
    let frontend = resources.join("frontend").join("index.html");
    if !frontend.is_file() {
        println!("{{\"ok\":false,\"problem\":\"missing frontend/index.html\"}}");
        return 1;
    }
    match &manifest.backend {
        Some(backend) if !backend.entry.is_empty() => {
            let entry = backend.entry.join(" ");
            println!("{{\"ok\":true,\"backend\":\"{entry}\"}}");
            0
        }
        _ => {
            println!("{{\"ok\":true,\"backend\":null}}");
            0
        }
    }
}
