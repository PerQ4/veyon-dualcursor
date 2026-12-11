//! Native TCP transport primitives.
//!
//! The stream/listener live behind a `Mutex` so a GUI thread can call
//! `shutdown`/`close` while a worker thread is blocked in `recv_packet`.

use std::io::{ErrorKind, Read, Write};
use std::net::{TcpListener, TcpStream, ToSocketAddrs};
use std::sync::Mutex;
use std::time::Duration;

use pyo3::exceptions::{PyIOError, PyTimeoutError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use socket2::{Domain, Protocol, SockRef, Socket, TcpKeepalive, Type};

use crate::protocol::{decode_payload_bytes, encode_packet_bytes, MAX_PACKET_SIZE};

fn io_error(err: std::io::Error) -> PyErr {
    match err.kind() {
        ErrorKind::WouldBlock | ErrorKind::TimedOut => {
            PyTimeoutError::new_err("Socket operation timed out")
        }
        _ => PyIOError::new_err(err.to_string()),
    }
}

fn read_exact_or_eof<R: Read>(stream: &mut R, buffer: &mut [u8]) -> Result<bool, PyErr> {
    match stream.read_exact(buffer) {
        Ok(()) => Ok(true),
        Err(err) if err.kind() == ErrorKind::UnexpectedEof => Ok(false),
        Err(err) => Err(io_error(err)),
    }
}

#[pyclass]
pub struct PacketSocket {
    stream: Mutex<Option<TcpStream>>,
}

impl PacketSocket {
    fn clone_stream(&self) -> PyResult<TcpStream> {
        let guard = self
            .stream
            .lock()
            .map_err(|_| PyIOError::new_err("Socket lock poisoned"))?;
        guard
            .as_ref()
            .ok_or_else(|| PyIOError::new_err("Socket is closed"))?
            .try_clone()
            .map_err(io_error)
    }
}

#[pymethods]
impl PacketSocket {
    #[new]
    fn new() -> Self {
        Self {
            stream: Mutex::new(None),
        }
    }

    #[staticmethod]
    fn connect(py: Python<'_>, host: &str, port: u16, timeout_ms: u64) -> PyResult<Self> {
        let address = (host, port)
            .to_socket_addrs()
            .map_err(io_error)?
            .next()
            .ok_or_else(|| PyValueError::new_err(format!("Cannot resolve {host}:{port}")))?;
        let timeout = Duration::from_millis(timeout_ms.max(1));
        let stream = py
            .detach(|| TcpStream::connect_timeout(&address, timeout))
            .map_err(io_error)?;
        Ok(Self {
            stream: Mutex::new(Some(stream)),
        })
    }

    fn set_timeout(&self, timeout_ms: Option<u64>) -> PyResult<()> {
        let stream = self.clone_stream()?;
        let duration = timeout_ms.map(Duration::from_millis);
        stream.set_read_timeout(duration).map_err(io_error)?;
        stream.set_write_timeout(duration).map_err(io_error)?;
        Ok(())
    }

    fn set_nodelay(&self, enabled: bool) -> PyResult<()> {
        self.clone_stream()?.set_nodelay(enabled).map_err(io_error)
    }

    fn set_keepalive(&self, enabled: bool) -> PyResult<()> {
        let stream = self.clone_stream()?;
        let socket = SockRef::from(&stream);
        if enabled {
            let keepalive = TcpKeepalive::new()
                .with_time(Duration::from_secs(10))
                .with_interval(Duration::from_secs(3));
            socket.set_tcp_keepalive(&keepalive).map_err(io_error)
        } else {
            socket.set_keepalive(false).map_err(io_error)
        }
    }

    fn send_packet(
        &self,
        py: Python<'_>,
        msg_type: u8,
        header_json: &str,
        binary: &[u8],
    ) -> PyResult<()> {
        let packet =
            encode_packet_bytes(msg_type, header_json, binary).map_err(PyValueError::new_err)?;
        let stream = self.clone_stream()?;
        py.detach(|| {
            let mut stream = stream;
            stream.write_all(&packet).map_err(io_error)
        })
    }

    fn recv_packet(
        &self,
        py: Python<'_>,
        max_payload: usize,
    ) -> PyResult<Option<(u8, String, Py<PyBytes>)>> {
        let stream = self.clone_stream()?;
        let limit = max_payload.min(MAX_PACKET_SIZE);
        let result = py.detach(|| -> Result<Option<(u8, Vec<u8>)>, PyErr> {
            let mut stream = stream;
            let mut header = [0u8; 5];
            if !read_exact_or_eof(&mut stream, &mut header)? {
                return Ok(None);
            }
            let payload_len =
                u32::from_be_bytes([header[0], header[1], header[2], header[3]]) as usize;
            if payload_len > limit {
                return Err(PyValueError::new_err(format!(
                    "Packet too large: {payload_len}"
                )));
            }
            let mut payload = vec![0u8; payload_len];
            if payload_len > 0 && !read_exact_or_eof(&mut stream, &mut payload)? {
                return Ok(None);
            }
            Ok(Some((header[4], payload)))
        })?;

        match result {
            None => Ok(None),
            Some((msg_type, payload)) => {
                let (header, binary) =
                    decode_payload_bytes(msg_type, &payload).map_err(PyValueError::new_err)?;
                Ok(Some((msg_type, header, PyBytes::new(py, &binary).unbind())))
            }
        }
    }

    fn shutdown(&self) -> PyResult<()> {
        let guard = self
            .stream
            .lock()
            .map_err(|_| PyIOError::new_err("Socket lock poisoned"))?;
        let stream = guard
            .as_ref()
            .ok_or_else(|| PyIOError::new_err("Socket is closed"))?;
        stream.shutdown(std::net::Shutdown::Both).map_err(io_error)
    }

    fn close(&self) {
        if let Ok(mut guard) = self.stream.lock() {
            guard.take();
        }
    }

    fn is_open(&self) -> bool {
        self.stream
            .lock()
            .map(|guard| guard.is_some())
            .unwrap_or(false)
    }

    fn peer_addr(&self) -> PyResult<Option<String>> {
        let guard = self
            .stream
            .lock()
            .map_err(|_| PyIOError::new_err("Socket lock poisoned"))?;
        Ok(guard
            .as_ref()
            .and_then(|stream| stream.peer_addr().ok())
            .map(|address| address.to_string()))
    }
}

#[pyclass]
pub struct PacketListener {
    listener: Mutex<Option<TcpListener>>,
}

impl PacketListener {
    fn clone_listener(&self) -> PyResult<TcpListener> {
        let guard = self
            .listener
            .lock()
            .map_err(|_| PyIOError::new_err("Listener lock poisoned"))?;
        guard
            .as_ref()
            .ok_or_else(|| PyIOError::new_err("Listener is closed"))?
            .try_clone()
            .map_err(io_error)
    }
}

#[pymethods]
impl PacketListener {
    #[new]
    fn bind(host: &str, port: u16) -> PyResult<Self> {
        let address = (host, port)
            .to_socket_addrs()
            .map_err(io_error)?
            .next()
            .ok_or_else(|| PyValueError::new_err(format!("Cannot resolve {host}:{port}")))?;
        let domain = if address.is_ipv6() {
            Domain::IPV6
        } else {
            Domain::IPV4
        };
        let socket = Socket::new(domain, Type::STREAM, Some(Protocol::TCP)).map_err(io_error)?;
        socket.set_reuse_address(true).map_err(io_error)?;
        socket.bind(&address.into()).map_err(io_error)?;
        socket.listen(128).map_err(io_error)?;
        Ok(Self {
            listener: Mutex::new(Some(socket.into())),
        })
    }

    fn accept(&self, py: Python<'_>) -> PyResult<PacketSocket> {
        let listener = self.clone_listener()?;
        listener.set_nonblocking(false).map_err(io_error)?;
        let (stream, _) = py.detach(|| listener.accept()).map_err(io_error)?;
        stream.set_nonblocking(false).map_err(io_error)?;
        Ok(PacketSocket {
            stream: Mutex::new(Some(stream)),
        })
    }

    fn accept_nowait(&self, py: Python<'_>) -> PyResult<Option<PacketSocket>> {
        let listener = self.clone_listener()?;
        listener.set_nonblocking(true).map_err(io_error)?;
        match py.detach(|| listener.accept()) {
            Ok((stream, _)) => {
                stream.set_nonblocking(false).map_err(io_error)?;
                Ok(Some(PacketSocket {
                    stream: Mutex::new(Some(stream)),
                }))
            }
            Err(err) if err.kind() == ErrorKind::WouldBlock => Ok(None),
            Err(err) => Err(io_error(err)),
        }
    }

    fn set_nonblocking(&self, enabled: bool) -> PyResult<()> {
        let guard = self
            .listener
            .lock()
            .map_err(|_| PyIOError::new_err("Listener lock poisoned"))?;
        guard
            .as_ref()
            .ok_or_else(|| PyIOError::new_err("Listener is closed"))?
            .set_nonblocking(enabled)
            .map_err(io_error)
    }

    fn local_addr(&self) -> PyResult<String> {
        let guard = self
            .listener
            .lock()
            .map_err(|_| PyIOError::new_err("Listener lock poisoned"))?;
        Ok(guard
            .as_ref()
            .ok_or_else(|| PyIOError::new_err("Listener is closed"))?
            .local_addr()
            .map_err(io_error)?
            .to_string())
    }

    fn close(&self) {
        if let Ok(mut guard) = self.listener.lock() {
            guard.take();
        }
    }
}
