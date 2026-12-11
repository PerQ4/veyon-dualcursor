//! DXGI Desktop Duplication capture + JPEG encoding.
//!
//! Keeps the existing JPEG wire format, but removes Python/Pillow and `mss`
//! from the hot path. H.264 can be added later on top of the same frame source.

use fast_image_resize::images::Image;
use fast_image_resize::{PixelType, ResizeAlg, ResizeOptions, Resizer};
use jpeg_encoder::{ColorType, Encoder};
use png::{BitDepth, ColorType as PngColorType, Encoder as PngEncoder};
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use windows::Win32::System::Com::{CoInitializeEx, COINIT_MULTITHREADED};
use windows_capture::dxgi_duplication_api::{
    DxgiDuplicationApi, DxgiDuplicationFormat, Error as DxgiError,
};
use windows_capture::monitor::Monitor;

use crate::input::cursor_pos;

type CaptureResult = (Py<PyBytes>, i32, i32, i32, i32, i32, i32);

fn create_duplication(monitor_index: usize) -> PyResult<DxgiDuplicationApi> {
    unsafe {
        let _ = CoInitializeEx(None, COINIT_MULTITHREADED);
    }
    let monitor = if monitor_index == 0 {
        Monitor::primary()
    } else {
        Monitor::from_index(monitor_index)
    }
    .map_err(|e| PyRuntimeError::new_err(format!("Monitor selection failed: {e}")))?;
    DxgiDuplicationApi::new_options(
        monitor,
        &[DxgiDuplicationFormat::Bgra8, DxgiDuplicationFormat::Rgba8],
    )
    .map_err(|e| PyRuntimeError::new_err(format!("DXGI duplication failed: {e}")))
}

fn encode_jpeg(
    raw: &[u8],
    width: u32,
    height: u32,
    color: ColorType,
    quality: u8,
    max_width: u32,
) -> Result<(Vec<u8>, u32, u32), String> {
    if max_width > 0 && width > max_width {
        let new_width = max_width;
        let new_height = ((height as u64 * new_width as u64) / width as u64).max(1) as u32;
        let src = Image::from_vec_u8(width, height, raw.to_vec(), PixelType::U8x4)
            .map_err(|e| e.to_string())?;
        let mut dst = Image::new(new_width, new_height, PixelType::U8x4);
        let options = ResizeOptions::new().resize_alg(ResizeAlg::Convolution(
            fast_image_resize::FilterType::Bilinear,
        ));
        Resizer::new()
            .resize(&src, &mut dst, Some(&options))
            .map_err(|e| e.to_string())?;
        let mut out = Vec::new();
        Encoder::new(&mut out, quality)
            .encode(dst.buffer(), new_width as u16, new_height as u16, color)
            .map_err(|e| e.to_string())?;
        Ok((out, new_width, new_height))
    } else {
        let mut out = Vec::new();
        Encoder::new(&mut out, quality)
            .encode(raw, width as u16, height as u16, color)
            .map_err(|e| e.to_string())?;
        Ok((out, width, height))
    }
}

fn encode_png(raw: &[u8], width: u32, height: u32, color: ColorType) -> Result<Vec<u8>, String> {
    let rgba;
    let data = match color {
        ColorType::Bgra => {
            rgba = raw
                .as_chunks::<4>()
                .0
                .iter()
                .flat_map(|pixel| [pixel[2], pixel[1], pixel[0], pixel[3]])
                .collect::<Vec<u8>>();
            rgba.as_slice()
        }
        ColorType::Rgba => raw,
        _ => return Err("Unsupported color format for PNG".to_string()),
    };
    let mut out = Vec::new();
    {
        let mut encoder = PngEncoder::new(&mut out, width, height);
        encoder.set_color(PngColorType::Rgba);
        encoder.set_depth(BitDepth::Eight);
        let mut writer = encoder.write_header().map_err(|e| e.to_string())?;
        writer.write_image_data(data).map_err(|e| e.to_string())?;
    }
    Ok(out)
}

#[pyclass(unsendable)]
pub struct WindowsScreenCapturer {
    duplication: Option<DxgiDuplicationApi>,
    monitor_index: usize,
    last_jpeg: Option<Vec<u8>>,
    last_size: (u32, u32),
    scratch: Vec<u8>,
}

#[pymethods]
impl WindowsScreenCapturer {
    #[new]
    fn new() -> Self {
        Self {
            duplication: None,
            monitor_index: usize::MAX,
            last_jpeg: None,
            last_size: (0, 0),
            scratch: Vec::new(),
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn capture_jpeg(
        &mut self,
        py: Python<'_>,
        quality: u8,
        max_width: u32,
        monitor_index: usize,
    ) -> PyResult<CaptureResult> {
        if self.duplication.is_none() || self.monitor_index != monitor_index {
            self.duplication = Some(create_duplication(monitor_index)?);
            self.monitor_index = monitor_index;
            self.last_jpeg = None;
        }

        let mut jpeg = None;
        let mut size = (0u32, 0u32);

        for attempt in 0..2 {
            let frame_result = self
                .duplication
                .as_mut()
                .expect("duplication initialized")
                .acquire_next_frame(33);
            match frame_result {
                Ok(mut frame) => {
                    let buffer = frame.buffer().map_err(|e| {
                        PyRuntimeError::new_err(format!("Frame buffer failed: {e}"))
                    })?;
                    let width = buffer.width();
                    let height = buffer.height();
                    let color = match buffer.format() {
                        DxgiDuplicationFormat::Bgra8 => ColorType::Bgra,
                        DxgiDuplicationFormat::Rgba8 => ColorType::Rgba,
                        DxgiDuplicationFormat::Rgba16F => {
                            return Err(PyRuntimeError::new_err(
                                "DXGI returned Rgba16F; native JPEG path is unavailable",
                            ))
                        }
                    };
                    let raw = buffer.as_nopadding_buffer(&mut self.scratch);
                    let (bytes, _out_w, _out_h) =
                        encode_jpeg(raw, width, height, color, quality, max_width)
                            .map_err(PyRuntimeError::new_err)?;
                    jpeg = Some(bytes);
                    size = (width, height);
                    break;
                }
                Err(DxgiError::Timeout) if attempt == 0 => {
                    if let Some(last) = &self.last_jpeg {
                        jpeg = Some(last.clone());
                        size = self.last_size;
                        break;
                    }
                }
                Err(DxgiError::AccessLost) if attempt == 0 => {
                    self.duplication = Some(create_duplication(monitor_index)?);
                    self.last_jpeg = None;
                }
                Err(error) => {
                    return Err(PyRuntimeError::new_err(format!(
                        "DXGI frame error: {error}"
                    )))
                }
            }
        }

        let jpeg =
            jpeg.ok_or_else(|| PyRuntimeError::new_err("No DXGI frame available yet; try again"))?;
        self.last_jpeg = Some(jpeg.clone());
        self.last_size = size;
        let (cx, cy) = cursor_pos().unwrap_or((0, 0));
        Ok((
            PyBytes::new(py, &jpeg).unbind(),
            0,
            0,
            size.0 as i32,
            size.1 as i32,
            cx,
            cy,
        ))
    }

    fn capture_png(
        &mut self,
        py: Python<'_>,
        monitor_index: usize,
    ) -> PyResult<(Py<PyBytes>, u32, u32)> {
        if self.duplication.is_none() || self.monitor_index != monitor_index {
            self.duplication = Some(create_duplication(monitor_index)?);
            self.monitor_index = monitor_index;
        }
        for attempt in 0..2 {
            let frame_result = self
                .duplication
                .as_mut()
                .expect("duplication initialized")
                .acquire_next_frame(100);
            match frame_result {
                Ok(mut frame) => {
                    let buffer = frame.buffer().map_err(|e| {
                        PyRuntimeError::new_err(format!("Frame buffer failed: {e}"))
                    })?;
                    let width = buffer.width();
                    let height = buffer.height();
                    let color = match buffer.format() {
                        DxgiDuplicationFormat::Bgra8 => ColorType::Bgra,
                        DxgiDuplicationFormat::Rgba8 => ColorType::Rgba,
                        DxgiDuplicationFormat::Rgba16F => {
                            return Err(PyRuntimeError::new_err(
                                "DXGI returned Rgba16F; native PNG path is unavailable",
                            ))
                        }
                    };
                    let raw = buffer.as_nopadding_buffer(&mut self.scratch);
                    let png =
                        encode_png(raw, width, height, color).map_err(PyRuntimeError::new_err)?;
                    return Ok((PyBytes::new(py, &png).unbind(), width, height));
                }
                Err(DxgiError::AccessLost) if attempt == 0 => {
                    self.duplication = Some(create_duplication(monitor_index)?);
                }
                Err(error) => {
                    return Err(PyRuntimeError::new_err(format!(
                        "DXGI frame error: {error}"
                    )))
                }
            }
        }
        Err(PyRuntimeError::new_err("No DXGI frame available"))
    }
}
