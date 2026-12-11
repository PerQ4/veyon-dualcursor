use base64::engine::general_purpose::{URL_SAFE, URL_SAFE_NO_PAD};
use base64::Engine;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};

const KEY_PREFIX: &str = "VYN2";

fn checksum(encoded_payload: &str) -> String {
    let mut hasher = Sha256::new();
    hasher.update(encoded_payload.as_bytes());
    let digest = hasher.finalize();
    let full = hex::encode(digest);
    full[..6].to_uppercase()
}

fn as_port(value: Option<&Value>, default: u16) -> u16 {
    value
        .and_then(|v| v.as_u64())
        .and_then(|v| u16::try_from(v).ok())
        .unwrap_or(default)
}

fn decode_token(token: &str) -> Result<(String, String, u16, u16, u16), String> {
    let token = token.trim();
    if token.is_empty() {
        return Err("Ключ подключения пуст.".to_string());
    }

    if token.starts_with('{') {
        let value: Value =
            serde_json::from_str(token).map_err(|_| "Неверный JSON ключа.".to_string())?;
        if let Some(inner) = value.get("token").and_then(|v| v.as_str()) {
            return decode_token(inner);
        }
        let secret = value
            .get("secret")
            .or_else(|| value.get("k"))
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .trim()
            .to_string();
        if secret.is_empty() {
            return Err("В ключе отсутствует секретный токен.".to_string());
        }
        return Ok((
            secret,
            value
                .get("teacher_host")
                .or_else(|| value.get("h"))
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .trim()
                .to_string(),
            as_port(value.get("reverse_port").or_else(|| value.get("rp")), 11102),
            as_port(value.get("listen_port").or_else(|| value.get("lp")), 11100),
            as_port(
                value.get("discovery_port").or_else(|| value.get("dp")),
                11101,
            ),
        ));
    }

    let parts: Vec<&str> = token.split('.').collect();
    if parts.len() != 3 || parts[0] != KEY_PREFIX {
        return Err("Неверный формат единого ключа подключения.".to_string());
    }
    let encoded = parts[1];
    let expected = checksum(encoded);
    if expected != parts[2].to_uppercase() {
        return Err(
            "Контрольная сумма ключа не совпадает (ключ повреждён или скопирован не полностью)."
                .to_string(),
        );
    }
    let decoded = URL_SAFE_NO_PAD
        .decode(encoded)
        .or_else(|_| URL_SAFE.decode(encoded))
        .map_err(|_| "Ключ содержит некорректный base64.".to_string())?;
    let value: Value =
        serde_json::from_slice(&decoded).map_err(|_| "Неверный JSON внутри ключа.".to_string())?;
    let secret = value
        .get("k")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .trim()
        .to_string();
    if secret.is_empty() {
        return Err("В ключе отсутствует секретный токен.".to_string());
    }
    Ok((
        secret,
        value
            .get("h")
            .and_then(|v| v.as_str())
            .unwrap_or("")
            .trim()
            .to_string(),
        as_port(value.get("rp"), 11102),
        as_port(value.get("lp"), 11100),
        as_port(value.get("dp"), 11101),
    ))
}

#[pyfunction]
pub fn encode_connection_key(
    secret: &str,
    teacher_host: &str,
    reverse_port: u16,
    listen_port: u16,
    discovery_port: u16,
) -> PyResult<String> {
    let payload = json!({
        "k": secret.trim(),
        "h": teacher_host.trim(),
        "rp": reverse_port,
        "lp": listen_port,
        "dp": discovery_port,
    });
    let raw = serde_json::to_vec(&payload).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let encoded = URL_SAFE_NO_PAD.encode(raw);
    let check = checksum(&encoded);
    Ok(format!("{KEY_PREFIX}.{encoded}.{check}"))
}

#[pyfunction]
pub fn decode_connection_key(token: &str) -> PyResult<(String, String, u16, u16, u16)> {
    decode_token(token).map_err(PyValueError::new_err)
}

#[pyfunction]
pub fn checksum_connection_key(encoded_payload: &str) -> String {
    checksum(encoded_payload)
}
