use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

fn conformance_dir(kind: &str) -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join(format!("../../../conformance/host/{kind}"))
}

struct Case {
    name: String,
    backend_script: String,
    expect: serde_json::Value,
}

fn load_cases() -> Vec<Case> {
    let mut cases = Vec::new();
    let entries = fs::read_dir(conformance_dir("cases"))
        .expect("conformance/host/cases must exist next to the repo");
    let mut paths: Vec<PathBuf> = entries.flatten().map(|entry| entry.path()).collect();
    paths.sort();
    for path in paths {
        let raw = fs::read_to_string(&path).expect("read case");
        let document: serde_json::Value = serde_json::from_str(&raw).expect("parse case");
        let name = path.file_stem().unwrap().to_string_lossy().to_string();
        let manifest = document["manifest"].clone();
        let backend_script = manifest["sources"][0]
            .as_str()
            .expect("case manifest lists its source")
            .to_string();
        cases.push(Case {
            name,
            backend_script,
            expect: patched_expectations(&document),
        });
    }
    assert!(!cases.is_empty(), "no conformance cases found");
    cases
}

// why: some contract semantics are OS primitives — windows has no SIGTERM,
// why: its tree-kill reaches the grandchild, and the POSIX browser shim
// cannot exec — so cases may patch expectations per OS. A patched key
// replaces the base key and its `_min`/`_max` variants.
fn patched_expectations(document: &serde_json::Value) -> serde_json::Value {
    let mut expect = document["expect"].clone();
    let Some(patch) = document
        .get("expect_by_os")
        .and_then(|value| value.get(std::env::consts::OS))
        .and_then(|value| value.as_object())
    else {
        return expect;
    };
    let mut map = expect.as_object().expect("case expectations").clone();
    for (key, value) in patch {
        map.remove(&format!("{key}_min"));
        map.remove(&format!("{key}_max"));
        map.insert(key.clone(), value.clone());
    }
    expect = serde_json::Value::Object(map);
    expect
}

fn build_project(case: &Case) -> PathBuf {
    let root = std::env::temp_dir().join(format!(
        "aa-runner-conformance-{}-{}",
        case.name,
        std::process::id()
    ));
    let _ = fs::remove_dir_all(&root);
    fs::create_dir_all(&root).expect("create project dir");
    fs::copy(
        Path::new(&conformance_dir("backends")).join(&case.backend_script),
        root.join(&case.backend_script),
    )
    .expect("copy backend script");
    fs::write(root.join("requirements.txt"), "").expect("write lock file");
    root
}

fn run_case(case: &Case) -> serde_json::Value {
    let project = build_project(case);
    let case_path = conformance_dir("cases").join(format!("{}.json", case.name));
    let output = Command::new(env!("CARGO_BIN_EXE_aa-runner"))
        .arg("--aa-probe-case")
        .arg(&case_path)
        .arg("--project")
        .arg(&project)
        .output()
        .expect("run aa-runner probe");
    assert!(
        output.status.success(),
        "probe failed for {}: {}",
        case.name,
        String::from_utf8_lossy(&output.stderr)
    );
    let stdout = String::from_utf8_lossy(&output.stdout);
    let line = stdout.lines().last().unwrap_or_default();
    serde_json::from_str(line)
        .unwrap_or_else(|error| panic!("invalid probe report for {}: {error}\n{stdout}", case.name))
}

fn assert_expectation(case: &Case, result: &serde_json::Value) {
    for (key, expected) in case.expect.as_object().expect("case expectations") {
        if let Some(name) = key.strip_suffix("_min") {
            let actual = result[name].as_u64().unwrap_or(0);
            assert!(
                actual >= expected.as_u64().unwrap_or(0),
                "{}: {} = {actual}, expected at least {}",
                case.name,
                name,
                expected
            );
        } else if let Some(name) = key.strip_suffix("_max") {
            let actual = result[name].as_u64().unwrap_or(0);
            assert!(
                actual <= expected.as_u64().unwrap_or(0),
                "{}: {} = {actual}, expected at most {}",
                case.name,
                name,
                expected
            );
        } else if expected.is_null() {
            assert!(
                result[key].is_null(),
                "{}: {key} should be null, got {}",
                case.name,
                result[key]
            );
        } else if let Some(accepted) = expected.as_array() {
            // why: some semantics legitimately differ between conforming hosts
            // on an OS (windows has no signals), so a case may accept a set
            // of outcomes
            assert!(
                accepted.contains(&result[key]),
                "{}: {key} = {}, expected one of {expected}",
                case.name,
                result[key]
            );
        } else {
            assert_eq!(
                &result[key], expected,
                "{}: {key} = {}, expected {expected}",
                case.name, result[key]
            );
        }
    }
}

#[test]
fn runner_passes_every_conformance_case() {
    for case in load_cases() {
        let result = run_case(&case);
        assert_expectation(&case, &result);
        let _ = fs::remove_dir_all(std::env::temp_dir().join(format!(
            "aa-runner-conformance-{}-{}",
            case.name,
            std::process::id()
        )));
    }
}

#[test]
fn every_case_names_an_existing_backend() {
    for case in load_cases() {
        let path = conformance_dir("backends").join(&case.backend_script);
        assert!(
            path.is_file(),
            "{}: missing backend {}",
            case.name,
            path.display()
        );
        assert!(
            case.expect.as_object().is_some(),
            "{}: expectations must be an object",
            case.name
        );
    }
}
