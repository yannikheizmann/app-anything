pub fn page(name: &str, version: &str, state: &str) -> String {
    format!(
        "<!doctype html><html><head><meta charset=\"utf-8\"><title>App problem</title>\
<style>body{{font-family:system-ui,sans-serif;display:grid;place-items:center;height:100vh;\
margin:0;background:#f5f5f7;color:#1d1d1f}}\
main{{max-width:32rem;padding:2rem;text-align:center}}\
h1{{font-size:1.25rem}}code{{background:#e8e8ed;padding:0.1rem 0.4rem;border-radius:0.25rem}}</style>\
</head><body><main><h1>{} {} cannot start</h1>\
<p>The local backend process reported the state <code>{}</code>.</p>\
<p>Restart the app; if this keeps happening, the app author can run \
<code>app-anything doctor</code> to diagnose the backend.</p></main></body></html>",
        name, version, state
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn page_mentions_state() {
        assert!(page("Kuma", "1.0.0", "crashed").contains("crashed"));
        assert!(page("Kuma", "1.0.0", "crashed").contains("Kuma 1.0.0"));
    }
}
