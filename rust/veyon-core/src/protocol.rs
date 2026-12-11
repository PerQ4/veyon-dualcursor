use hmac::{Hmac, Mac};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use sha2::Sha256;

pub const MAX_PACKET_SIZE: usize = 64 * 1024 * 1024;
pub const AUTH_MAX_PACKET_SIZE: usize = 1024 * 1024;
pub const PROTOCOL_VERSION: i64 = 1;
pub const FILE_CHUNK_SIZE: usize = 512 * 1024;

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum MsgType {
    AuthChallenge = 1,
    AuthResponse = 2,
    AuthOk = 3,
    AuthFail = 4,
    Ping = 5,
    Pong = 6,

    StatusReq = 10,
    StatusResp = 11,
    FrameReq = 12,
    FrameResp = 13,
    StreamStart = 14,
    StreamStop = 15,

    CursorState = 20,
    CursorClick = 21,
    CursorScroll = 22,
    KeyEvent = 23,

    LockScreen = 30,
    DemoStart = 31,
    DemoFrame = 32,
    DemoStop = 33,
    Message = 34,
    RunCommand = 35,
    PowerAction = 36,

    ScreenshotReq = 40,
    ScreenshotResp = 41,
    FilePushAck = 43,
    FileListReq = 44,
    FileListResp = 45,
    FilePullReq = 46,

    FilePushBegin = 48,
    FilePushChunk = 49,
    FilePushEnd = 50,
    FilePullBegin = 51,
    FilePullChunk = 52,
    FilePullEnd = 53,
    FileCancel = 54,

    Error = 99,
}

impl MsgType {
    pub fn from_u8(value: u8) -> Option<Self> {
        Some(match value {
            1 => Self::AuthChallenge,
            2 => Self::AuthResponse,
            3 => Self::AuthOk,
            4 => Self::AuthFail,
            5 => Self::Ping,
            6 => Self::Pong,
            10 => Self::StatusReq,
            11 => Self::StatusResp,
            12 => Self::FrameReq,
            13 => Self::FrameResp,
            14 => Self::StreamStart,
            15 => Self::StreamStop,
            20 => Self::CursorState,
            21 => Self::CursorClick,
            22 => Self::CursorScroll,
            23 => Self::KeyEvent,
            30 => Self::LockScreen,
            31 => Self::DemoStart,
            32 => Self::DemoFrame,
            33 => Self::DemoStop,
            34 => Self::Message,
            35 => Self::RunCommand,
            36 => Self::PowerAction,
            40 => Self::ScreenshotReq,
            41 => Self::ScreenshotResp,
            43 => Self::FilePushAck,
            44 => Self::FileListReq,
            45 => Self::FileListResp,
            46 => Self::FilePullReq,
            48 => Self::FilePushBegin,
            49 => Self::FilePushChunk,
            50 => Self::FilePushEnd,
            51 => Self::FilePullBegin,
            52 => Self::FilePullChunk,
            53 => Self::FilePullEnd,
            54 => Self::FileCancel,
            99 => Self::Error,
            _ => return None,
        })
    }

    pub fn is_binary(self) -> bool {
        matches!(
            self,
            Self::FrameResp
                | Self::DemoFrame
                | Self::ScreenshotResp
                | Self::FilePushChunk
                | Self::FilePullChunk
        )
    }
}

fn parse_payload(msg_type: u8, payload: &[u8]) -> Result<(String, Vec<u8>), String> {
    let kind =
        MsgType::from_u8(msg_type).ok_or_else(|| format!("Unknown message type: {msg_type}"))?;
    if kind.is_binary() {
        if payload.len() < 4 {
            return Err("Malformed binary packet".to_string());
        }
        let json_len =
            u32::from_be_bytes([payload[0], payload[1], payload[2], payload[3]]) as usize;
        if json_len > payload.len() - 4 {
            return Err("Malformed binary packet header".to_string());
        }
        let header = String::from_utf8(payload[4..4 + json_len].to_vec())
            .map_err(|_| "Packet header is not valid UTF-8".to_string())?;
        Ok((header, payload[4 + json_len..].to_vec()))
    } else {
        let header = String::from_utf8(payload.to_vec())
            .map_err(|_| "Packet header is not valid UTF-8".to_string())?;
        Ok((header, Vec::new()))
    }
}

pub fn encode_packet_bytes(
    msg_type: u8,
    header_json: &str,
    binary: &[u8],
) -> Result<Vec<u8>, String> {
    let kind =
        MsgType::from_u8(msg_type).ok_or_else(|| format!("Unknown message type: {msg_type}"))?;
    let header_bytes = header_json.as_bytes();
    let mut payload = Vec::with_capacity(header_bytes.len() + binary.len() + 8);
    if kind.is_binary() {
        payload.extend_from_slice(&(header_bytes.len() as u32).to_be_bytes());
    }
    payload.extend_from_slice(header_bytes);
    if kind.is_binary() {
        payload.extend_from_slice(binary);
    }
    if payload.len() > MAX_PACKET_SIZE {
        return Err(format!("Packet too large: {}", payload.len()));
    }
    let mut packet = Vec::with_capacity(payload.len() + 5);
    packet.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    packet.push(msg_type);
    packet.extend_from_slice(&payload);
    Ok(packet)
}

pub fn decode_payload_bytes(msg_type: u8, payload: &[u8]) -> Result<(String, Vec<u8>), String> {
    if payload.len() > MAX_PACKET_SIZE {
        return Err(format!("Packet too large: {}", payload.len()));
    }
    parse_payload(msg_type, payload)
}

#[pyfunction]
pub fn encode_packet(
    py: Python<'_>,
    msg_type: u8,
    header_json: &str,
    binary: &[u8],
) -> PyResult<Py<PyBytes>> {
    let packet =
        encode_packet_bytes(msg_type, header_json, binary).map_err(PyValueError::new_err)?;
    Ok(PyBytes::new(py, &packet).unbind())
}

#[pyfunction]
pub fn decode_payload(
    py: Python<'_>,
    msg_type: u8,
    payload: &[u8],
) -> PyResult<(String, Py<PyBytes>)> {
    let (header, binary) =
        decode_payload_bytes(msg_type, payload).map_err(PyValueError::new_err)?;
    Ok((header, PyBytes::new(py, &binary).unbind()))
}

#[pyfunction]
pub fn decode_packet(py: Python<'_>, data: &[u8]) -> PyResult<(u8, String, Py<PyBytes>)> {
    if data.len() < 5 {
        return Err(PyValueError::new_err("Packet is too short"));
    }
    let payload_len = u32::from_be_bytes([data[0], data[1], data[2], data[3]]) as usize;
    if payload_len > MAX_PACKET_SIZE {
        return Err(PyValueError::new_err(format!(
            "Packet too large: {payload_len}"
        )));
    }
    if data.len() < 5 + payload_len {
        return Err(PyValueError::new_err("Incomplete packet"));
    }
    let msg_type = data[4];
    let (header, binary) =
        decode_payload_bytes(msg_type, &data[5..5 + payload_len]).map_err(PyValueError::new_err)?;
    Ok((msg_type, header, PyBytes::new(py, &binary).unbind()))
}

#[pyfunction]
pub fn is_binary_type(msg_type: u8) -> bool {
    MsgType::from_u8(msg_type)
        .map(|kind| kind.is_binary())
        .unwrap_or(false)
}

#[pyfunction]
pub fn compute_hmac(auth_key: &str, nonce_hex: &str) -> PyResult<String> {
    let mut mac = Hmac::<Sha256>::new_from_slice(auth_key.as_bytes())
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    mac.update(nonce_hex.as_bytes());
    Ok(hex::encode(mac.finalize().into_bytes()))
}

#[pyfunction]
pub fn verify_hmac(auth_key: &str, nonce_hex: &str, signature_hex: &str) -> bool {
    let Ok(signature) = hex::decode(signature_hex) else {
        return false;
    };
    let Ok(mut mac) = Hmac::<Sha256>::new_from_slice(auth_key.as_bytes()) else {
        return false;
    };
    mac.update(nonce_hex.as_bytes());
    mac.verify_slice(&signature).is_ok()
}

#[pyfunction]
pub fn is_protocol_compatible(header_json: &str) -> bool {
    let Ok(value) = serde_json::from_str::<serde_json::Value>(header_json) else {
        return false;
    };
    let version = value.get("proto").and_then(|v| v.as_i64()).unwrap_or(0);
    version == 0 || version == PROTOCOL_VERSION
}

#[pyclass]
pub struct PacketDecoder {
    buffer: Vec<u8>,
}

#[pymethods]
impl PacketDecoder {
    #[new]
    fn new() -> Self {
        Self { buffer: Vec::new() }
    }

    fn feed(&mut self, data: &[u8]) {
        self.buffer.extend_from_slice(data);
    }

    fn buffered(&self) -> usize {
        self.buffer.len()
    }

    fn next_packet(&mut self, py: Python<'_>) -> PyResult<Option<(u8, String, Py<PyBytes>)>> {
        if self.buffer.len() < 5 {
            return Ok(None);
        }
        let payload_len = u32::from_be_bytes([
            self.buffer[0],
            self.buffer[1],
            self.buffer[2],
            self.buffer[3],
        ]) as usize;
        if payload_len > MAX_PACKET_SIZE {
            return Err(PyValueError::new_err(format!(
                "Packet too large: {payload_len}"
            )));
        }
        let total = 5 + payload_len;
        if self.buffer.len() < total {
            return Ok(None);
        }
        let msg_type = self.buffer[4];
        let (header, binary) = decode_payload_bytes(msg_type, &self.buffer[5..total])
            .map_err(PyValueError::new_err)?;
        self.buffer.drain(..total);
        Ok(Some((msg_type, header, PyBytes::new(py, &binary).unbind())))
    }
}
