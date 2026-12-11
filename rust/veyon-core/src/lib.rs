//! Native core for Veyon DualCursor.
//!
//! The Python application keeps its PyQt UI, but wire framing, HMAC,
//! connection keys, discovery payloads and the incremental packet decoder
//! live here. The same crate can later own sockets and the student agent.

mod discovery;
mod keys;
mod protocol;
mod transport;

#[cfg(windows)]
mod input;
#[cfg(windows)]
mod video;

use pyo3::prelude::*;

#[pymodule]
fn _veyon_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add("MAX_PACKET_SIZE", protocol::MAX_PACKET_SIZE)?;
    m.add("AUTH_MAX_PACKET_SIZE", protocol::AUTH_MAX_PACKET_SIZE)?;
    m.add("PROTOCOL_VERSION", protocol::PROTOCOL_VERSION)?;
    m.add("FILE_CHUNK_SIZE", protocol::FILE_CHUNK_SIZE)?;

    m.add_function(wrap_pyfunction!(protocol::encode_packet, m)?)?;
    m.add_function(wrap_pyfunction!(protocol::decode_packet, m)?)?;
    m.add_function(wrap_pyfunction!(protocol::decode_payload, m)?)?;
    m.add_function(wrap_pyfunction!(protocol::is_binary_type, m)?)?;
    m.add_function(wrap_pyfunction!(protocol::compute_hmac, m)?)?;
    m.add_function(wrap_pyfunction!(protocol::verify_hmac, m)?)?;
    m.add_function(wrap_pyfunction!(protocol::is_protocol_compatible, m)?)?;
    m.add_class::<protocol::PacketDecoder>()?;
    m.add_class::<transport::PacketSocket>()?;
    m.add_class::<transport::PacketListener>()?;

    #[cfg(windows)]
    {
        m.add_class::<input::NativeInputEngine>()?;
        m.add_class::<video::WindowsScreenCapturer>()?;
        m.add_function(wrap_pyfunction!(input::cursor_pos, m)?)?;
        m.add_function(wrap_pyfunction!(input::set_cursor_pos, m)?)?;
        m.add_function(wrap_pyfunction!(input::virtual_screen_rect, m)?)?;
        m.add_function(wrap_pyfunction!(input::enable_dpi_awareness, m)?)?;
    }

    m.add_function(wrap_pyfunction!(keys::encode_connection_key, m)?)?;
    m.add_function(wrap_pyfunction!(keys::decode_connection_key, m)?)?;
    m.add_function(wrap_pyfunction!(keys::checksum_connection_key, m)?)?;

    m.add("DISCOVERY_MAGIC", discovery::DISCOVERY_MAGIC)?;
    m.add("DISCOVERY_REPLY_MAGIC", discovery::DISCOVERY_REPLY_MAGIC)?;
    m.add_function(wrap_pyfunction!(discovery::discovery_request, m)?)?;
    m.add_function(wrap_pyfunction!(discovery::build_discovery_reply, m)?)?;
    m.add_function(wrap_pyfunction!(discovery::is_discovery_request, m)?)?;
    m.add_function(wrap_pyfunction!(discovery::is_discovery_reply, m)?)?;
    m.add_function(wrap_pyfunction!(discovery::parse_discovery_reply, m)?)?;
    Ok(())
}
