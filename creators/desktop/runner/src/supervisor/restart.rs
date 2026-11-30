use std::time::Duration;

const MAX_ATTEMPTS: u32 = 5;
const BASE_DELAY: Duration = Duration::from_millis(250);

pub fn schedule() -> std::ops::Range<u32> {
    0..MAX_ATTEMPTS
}

pub fn should_retry(attempt: u32) -> bool {
    attempt + 1 < MAX_ATTEMPTS
}

pub fn delay(attempt: u32) -> Duration {
    BASE_DELAY * (1 << attempt.min(6))
}
