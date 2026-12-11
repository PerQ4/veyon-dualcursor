//! Windows input injection and cursor helpers.
//!
//! Exposes a native replacement for the Python `ctypes` path. Only compiled on
//! Windows; Linux/macOS keep the Python fallback.

use std::mem::size_of;
use std::sync::Mutex;
use std::thread;
use std::time::Duration;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use windows::Win32::Foundation::{E_ACCESSDENIED, HWND};
use windows::Win32::UI::HiDpi::{
    SetProcessDpiAwarenessContext, DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2,
};
use windows::Win32::UI::Input::KeyboardAndMouse::{
    SendInput, INPUT, INPUT_0, INPUT_KEYBOARD, INPUT_MOUSE, KEYBDINPUT, KEYBD_EVENT_FLAGS,
    KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE, MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP, MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP, MOUSEEVENTF_RIGHTDOWN,
    MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_WHEEL, MOUSEINPUT, MOUSE_EVENT_FLAGS, VIRTUAL_KEY,
};
use windows::Win32::UI::WindowsAndMessaging::{
    GetCursorPos, GetForegroundWindow, GetSystemMetrics, SetCursorPos, SetForegroundWindow,
    SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN, SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN,
};

const EXTENDED_VKS: &[u16] = &[
    0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0x6F, 0x90, 0x91,
    0xA3, 0xA5,
];

fn mouse_input(flags: MOUSE_EVENT_FLAGS, data: u32) -> INPUT {
    INPUT {
        r#type: INPUT_MOUSE,
        Anonymous: INPUT_0 {
            mi: MOUSEINPUT {
                dx: 0,
                dy: 0,
                mouseData: data,
                dwFlags: flags,
                time: 0,
                dwExtraInfo: 0,
            },
        },
    }
}

fn key_input(vk: VIRTUAL_KEY, scan: u16, flags: KEYBD_EVENT_FLAGS) -> INPUT {
    INPUT {
        r#type: INPUT_KEYBOARD,
        Anonymous: INPUT_0 {
            ki: KEYBDINPUT {
                wVk: vk,
                wScan: scan,
                dwFlags: flags,
                time: 0,
                dwExtraInfo: 0,
            },
        },
    }
}

fn send(inputs: &[INPUT]) {
    unsafe {
        let _ = SendInput(inputs, size_of::<INPUT>() as i32);
    }
}

fn utf16_units(text: &str) -> Vec<u16> {
    text.encode_utf16().collect()
}

#[pyfunction]
pub fn cursor_pos() -> PyResult<(i32, i32)> {
    let mut point = windows::Win32::Foundation::POINT::default();
    unsafe { GetCursorPos(&mut point) }.map_err(|e| PyValueError::new_err(e.to_string()))?;
    Ok((point.x, point.y))
}

#[pyfunction]
pub fn set_cursor_pos(x: i32, y: i32) -> PyResult<()> {
    unsafe { SetCursorPos(x, y) }.map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
pub fn virtual_screen_rect() -> (i32, i32, i32, i32) {
    unsafe {
        (
            GetSystemMetrics(SM_XVIRTUALSCREEN),
            GetSystemMetrics(SM_YVIRTUALSCREEN),
            GetSystemMetrics(SM_CXVIRTUALSCREEN).max(1),
            GetSystemMetrics(SM_CYVIRTUALSCREEN).max(1),
        )
    }
}

#[pyfunction]
pub fn enable_dpi_awareness() {
    unsafe {
        if let Err(error) =
            SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
        {
            if error.code() != E_ACCESSDENIED {
                // Already set by the host process or unavailable; nothing to do.
            }
        }
    }
}

struct InputState {
    dragging: bool,
    saved_pos: Option<(i32, i32)>,
    button: String,
}

impl Default for InputState {
    fn default() -> Self {
        Self {
            dragging: false,
            saved_pos: None,
            button: "left".to_string(),
        }
    }
}

#[pyclass]
pub struct NativeInputEngine {
    state: Mutex<InputState>,
}

#[pymethods]
impl NativeInputEngine {
    #[new]
    fn new() -> Self {
        Self {
            state: Mutex::new(InputState::default()),
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn click(
        &self,
        tx: i32,
        ty: i32,
        button: &str,
        action: &str,
        mode: &str,
        restore_focus: bool,
    ) -> PyResult<()> {
        if mode == "win32_msg" {
            return Err(PyValueError::new_err(
                "win32_msg is not implemented in native input; use Python fallback",
            ));
        }
        let down_up = match button {
            "right" => (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
            "middle" => (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
            _ => (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
        };
        let mut state = self
            .state
            .lock()
            .map_err(|_| PyValueError::new_err("Input state lock poisoned"))?;
        let previous_hwnd: Option<HWND> = if restore_focus {
            let hwnd = unsafe { GetForegroundWindow() };
            if hwnd.is_invalid() {
                None
            } else {
                Some(hwnd)
            }
        } else {
            None
        };

        if action == "down" {
            if !state.dragging {
                state.saved_pos = cursor_pos().ok();
                state.dragging = true;
                state.button = button.to_string();
            }
            set_cursor_pos(tx, ty)?;
            send(&[mouse_input(down_up.0, 0)]);
            return Ok(());
        }

        if action == "up" {
            let saved = state.saved_pos.take();
            set_cursor_pos(tx, ty)?;
            send(&[mouse_input(down_up.1, 0)]);
            if let Some((x, y)) = saved {
                let _ = set_cursor_pos(x, y);
            }
            state.dragging = false;
            if let Some(hwnd) = previous_hwnd {
                thread::sleep(Duration::from_millis(5));
                unsafe {
                    let _ = SetForegroundWindow(hwnd);
                }
            }
            return Ok(());
        }

        let saved = cursor_pos()?;
        set_cursor_pos(tx, ty)?;
        if action == "dblclick" {
            send(&[
                mouse_input(down_up.0, 0),
                mouse_input(down_up.1, 0),
                mouse_input(down_up.0, 0),
                mouse_input(down_up.1, 0),
            ]);
        } else {
            send(&[mouse_input(down_up.0, 0), mouse_input(down_up.1, 0)]);
        }
        thread::sleep(Duration::from_millis(1));
        let _ = set_cursor_pos(saved.0, saved.1);
        if let Some(hwnd) = previous_hwnd {
            thread::sleep(Duration::from_millis(5));
            unsafe {
                let _ = SetForegroundWindow(hwnd);
            }
        }
        Ok(())
    }

    fn drag_move(&self, tx: i32, ty: i32) -> PyResult<()> {
        let state = self
            .state
            .lock()
            .map_err(|_| PyValueError::new_err("Input state lock poisoned"))?;
        if state.dragging {
            set_cursor_pos(tx, ty)?;
        }
        Ok(())
    }

    fn scroll(&self, tx: i32, ty: i32, _dx: i32, dy: i32, mode: &str) -> PyResult<()> {
        if mode == "win32_msg" {
            return Err(PyValueError::new_err(
                "win32_msg is not implemented in native input; use Python fallback",
            ));
        }
        if dy == 0 {
            return Ok(());
        }
        let saved = cursor_pos()?;
        set_cursor_pos(tx, ty)?;
        send(&[mouse_input(MOUSEEVENTF_WHEEL, dy as u32)]);
        thread::sleep(Duration::from_millis(1));
        let _ = set_cursor_pos(saved.0, saved.1);
        Ok(())
    }

    fn send_key(&self, vk: u16, action: &str, text: &str) -> PyResult<()> {
        if action == "text" && !text.is_empty() {
            let mut inputs = Vec::new();
            for code in utf16_units(text) {
                inputs.push(key_input(VIRTUAL_KEY(0), code, KEYEVENTF_UNICODE));
                inputs.push(key_input(
                    VIRTUAL_KEY(0),
                    code,
                    KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
                ));
            }
            send(&inputs);
            return Ok(());
        }
        if vk == 0 {
            return Ok(());
        }
        let extended = if EXTENDED_VKS.contains(&vk) {
            KEYEVENTF_EXTENDEDKEY
        } else {
            KEYBD_EVENT_FLAGS(0)
        };
        let mut inputs = Vec::new();
        if action == "down" || action == "press" {
            inputs.push(key_input(VIRTUAL_KEY(vk), 0, extended));
        }
        if action == "up" || action == "press" {
            inputs.push(key_input(VIRTUAL_KEY(vk), 0, extended | KEYEVENTF_KEYUP));
        }
        send(&inputs);
        Ok(())
    }
}
