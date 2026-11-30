use std::collections::VecDeque;
use std::sync::Mutex;

const MAX_LINES: usize = 500;

#[derive(Default)]
pub struct RotatingLog {
    lines: Mutex<VecDeque<String>>,
}

impl RotatingLog {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn push(&self, line: &str) {
        if let Ok(mut lines) = self.lines.lock() {
            if lines.len() == MAX_LINES {
                lines.pop_front();
            }
            lines.push_back(line.to_string());
        }
    }

    pub fn tail(&self, count: usize) -> Vec<String> {
        self.lines
            .lock()
            .map(|lines| lines.iter().rev().take(count).rev().cloned().collect())
            .unwrap_or_default()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tail_returns_most_recent_lines() {
        let log = RotatingLog::new();
        for index in 0..40 {
            log.push(&format!("line-{index}"));
        }
        assert_eq!(log.tail(2), vec!["line-38", "line-39"]);
    }
}
