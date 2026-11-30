use serde::Deserialize;
use std::path::{Path, PathBuf};

#[derive(Clone, Deserialize)]
pub struct Manifest {
    pub id: String,
    pub name: String,
    pub version: String,
    #[serde(default)]
    pub backend: Option<Backend>,
    #[serde(default)]
    pub window: WindowConfig,
}

#[derive(Clone, Default, Deserialize)]
pub struct WindowConfig {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub width: Option<f64>,
    #[serde(default)]
    pub height: Option<f64>,
    #[serde(default)]
    pub min_width: Option<f64>,
    #[serde(default)]
    pub min_height: Option<f64>,
    #[serde(default)]
    pub resizable: Option<bool>,
}

#[derive(Clone, Deserialize)]
pub struct Backend {
    #[serde(default)]
    pub entry: Vec<String>,
    #[serde(default = "default_health")]
    pub health: String,
    #[serde(default = "default_start_timeout")]
    pub start_timeout: f64,
    #[serde(default = "default_stop_timeout")]
    pub stop_timeout: f64,
}

// why: the pack format's canonical json omits fields equal to their spec
// defaults, so the runner must apply the same defaults as the format spec
// (https://github.com/app-anything/app-anything/blob/main/src/app_anything/spec/manifest.py)
fn default_health() -> String {
    "/healthz".to_string()
}

fn default_start_timeout() -> f64 {
    30.0
}

fn default_stop_timeout() -> f64 {
    5.0
}

pub fn resource_dir() -> PathBuf {
    if let Some(dir) = std::env::var_os("AA_RESOURCES_DIR") {
        if !dir.is_empty() {
            return PathBuf::from(dir);
        }
    }
    let exe = std::env::current_exe().unwrap_or_else(|_| PathBuf::from("aa-runner"));
    let Some(exe_dir) = exe.parent().map(Path::to_path_buf) else {
        return PathBuf::from("resources");
    };
    let mut candidates: Vec<PathBuf> = Vec::new();
    // Tauri maps `../resources/**` into `_up_/resources` inside the bundle
    // (https://v2.tauri.app/reference/config/#bundleconfig).
    if let Some(parent) = exe_dir.parent() {
        candidates.push(parent.join("Resources").join("_up_").join("resources"));
    }
    candidates.push(exe_dir.join("_up_").join("resources"));
    // deb/AppImage: binary in usr/bin, resources under usr/lib/<product>.
    let lib = exe_dir.parent().map(|parent| parent.join("lib"));
    if let Some(lib) = lib {
        if lib.is_dir() {
            if let Ok(entries) = std::fs::read_dir(&lib) {
                for entry in entries.flatten() {
                    candidates.push(entry.path().join("_up_").join("resources"));
                }
            }
        }
    }
    // Development builds: resources sits next to the crate.
    candidates.push(
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("..")
            .join("resources"),
    );
    candidates
        .into_iter()
        .find(|dir| dir.join("manifest.json").is_file())
        .unwrap_or_else(|| exe_dir.join("_up_").join("resources"))
}

pub fn load(resources: &Path) -> Manifest {
    let path = resources.join("manifest.json");
    let document = std::fs::read_to_string(&path)
        .unwrap_or_else(|error| panic!("cannot read {}: {error}", path.display()));
    serde_json::from_str(&document)
        .unwrap_or_else(|error| panic!("invalid manifest {}: {error}", path.display()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backend_defaults_match_the_format_spec() {
        // why: the pack format omits fields equal to their spec defaults, so a
        // minimal backend must deserialize with the spec's defaults applied
        let manifest: Manifest = serde_json::from_str(
            r#"{"id": "a.b", "name": "A", "version": "1.0", "backend": {"entry": ["true"]}}"#,
        )
        .expect("minimal backend manifest must parse");
        let backend = manifest.backend.expect("backend present");
        assert_eq!(backend.health, "/healthz");
        assert_eq!(backend.start_timeout, 30.0);
        assert_eq!(backend.stop_timeout, 5.0);
    }
}
