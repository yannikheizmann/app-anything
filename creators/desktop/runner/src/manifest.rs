use serde::Deserialize;
use std::path::{Path, PathBuf};

#[derive(Clone, Deserialize)]
pub struct Manifest {
    pub id: String,
    pub name: String,
    pub version: String,
    #[serde(default)]
    pub backend: Option<Backend>,
}

#[derive(Clone, Deserialize)]
pub struct Backend {
    #[serde(default)]
    pub entry: Vec<String>,
    pub health: String,
    #[serde(default = "default_start_timeout")]
    pub start_timeout: f64,
    #[serde(default = "default_stop_timeout")]
    pub stop_timeout: f64,
}

fn default_start_timeout() -> f64 {
    15.0
}

fn default_stop_timeout() -> f64 {
    10.0
}

pub fn resource_dir() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|exe| exe.parent().map(Path::to_path_buf))
        .and_then(|dir| dir.parent().map(Path::to_path_buf))
        .map(|dir| dir.join("resources"))
        .unwrap_or_else(|| PathBuf::from("resources"))
}

pub fn load(resources: &Path) -> Manifest {
    let path = resources.join("manifest.json");
    let document = std::fs::read_to_string(&path)
        .unwrap_or_else(|error| panic!("cannot read {}: {error}", path.display()));
    serde_json::from_str(&document)
        .unwrap_or_else(|error| panic!("invalid manifest {}: {error}", path.display()))
}
