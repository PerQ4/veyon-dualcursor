use pyo3::prelude::*;
use serde_json::{json, Value};

pub const DISCOVERY_MAGIC: &str = "VEYON_DUAL_DISCOVER_V1";
pub const DISCOVERY_REPLY_MAGIC: &str = "VEYON_DUAL_HERE_V1";

#[pyfunction]
pub fn discovery_request() -> String {
    DISCOVERY_MAGIC.to_string()
}

#[pyfunction]
pub fn build_discovery_reply(
    hostname: &str,
    username: &str,
    tcp_port: u16,
    mac: &str,
    os: &str,
) -> String {
    json!({
        "magic": DISCOVERY_REPLY_MAGIC,
        "hostname": hostname,
        "username": username,
        "tcp_port": tcp_port,
        "mac": mac,
        "os": os,
    })
    .to_string()
}

#[pyfunction]
pub fn is_discovery_request(text: &str) -> bool {
    text.trim() == DISCOVERY_MAGIC
}

#[pyfunction]
pub fn is_discovery_reply(text: &str) -> bool {
    parse_discovery_reply(text).is_some()
}

#[pyfunction]
pub fn parse_discovery_reply(text: &str) -> Option<(String, String, u16, String, String)> {
    let value: Value = serde_json::from_str(text.trim()).ok()?;
    if value.get("magic").and_then(|v| v.as_str()) != Some(DISCOVERY_REPLY_MAGIC) {
        return None;
    }
    Some((
        value
            .get("hostname")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_string(),
        value
            .get("username")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_string(),
        value
            .get("tcp_port")
            .and_then(|v| v.as_u64())
            .and_then(|v| u16::try_from(v).ok())
            .unwrap_or(11100),
        value
            .get("mac")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_string(),
        value
            .get("os")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .to_string(),
    ))
}
