use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;

use tauri::{Manager, State};

#[derive(Default)]
struct BackendProcess(Mutex<Option<Child>>);

impl Drop for BackendProcess {
    fn drop(&mut self) {
        if let Ok(slot) = self.0.get_mut() {
            if let Some(child) = slot.as_mut() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

fn locate_backend_dir() -> Option<std::path::PathBuf> {
    if let Some(configured) = std::env::var_os("JARVIS_BACKEND_DIR") {
        let path = std::path::PathBuf::from(configured);
        return path.join("jarvis").join("app.py").is_file().then_some(path);
    }

    let mut current = std::env::current_dir().ok()?;
    for _ in 0..7 {
        if current.join("jarvis").join("app.py").is_file() {
            return Some(current);
        }
        let candidate = current.join("apps").join("backend");
        if candidate.join("jarvis").join("app.py").is_file() {
            return Some(candidate);
        }
        if !current.pop() {
            break;
        }
    }
    None
}

fn backend_port_is_open() -> bool {
    TcpStream::connect_timeout(
        &"127.0.0.1:8765".parse().expect("valid loopback socket"),
        Duration::from_millis(250),
    )
    .is_ok()
}

#[tauri::command]
fn app_version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[tauri::command]
fn start_backend(app: tauri::AppHandle, state: State<'_, BackendProcess>) -> Result<String, String> {
    let mut slot = state
        .0
        .lock()
        .map_err(|_| "Backend process state is unavailable.".to_string())?;

    if let Some(child) = slot.as_mut() {
        match child.try_wait() {
            Ok(None) => return Ok("JARVIS backend is already running.".into()),
            Ok(Some(_)) => *slot = None,
            Err(_) => return Err("Could not inspect the existing JARVIS backend process.".into()),
        }
    }

    if backend_port_is_open() {
        return Ok("A service is already listening on the JARVIS API port.".into());
    }

    let packaged_backend = app
        .path()
        .resource_dir()
        .ok()
        .map(|directory| directory.join("backend").join("JARVISBackend.exe"))
        .filter(|path| path.is_file());

    let mut command = if let Some(executable) = std::env::var_os("JARVIS_BACKEND_EXE") {
        Command::new(executable)
    } else if let Some(executable) = packaged_backend {
        Command::new(executable)
    } else {
        let backend_dir = locate_backend_dir().ok_or_else(|| {
            "JARVIS backend source was not found. Set JARVIS_BACKEND_DIR or build the packaged backend."
                .to_string()
        })?;
        let python = std::env::var_os("JARVIS_PYTHON_EXECUTABLE")
            .unwrap_or_else(|| "python".into());
        let mut process = Command::new(python);
        process.args(["-m", "uvicorn", "jarvis.app:app", "--host", "127.0.0.1", "--port", "8765"])
            .current_dir(backend_dir);
        process
    };

    if let Ok(data_dir) = app.path().app_data_dir() {
        std::fs::create_dir_all(&data_dir)
            .map_err(|_| "Could not create the JARVIS application data directory.".to_string())?;
        command.env("JARVIS_DATA_DIR", data_dir.join("data"));
    }

    let log_dir = std::env::var_os("JARVIS_LOG_DIR")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| {
            std::env::current_dir()
                .unwrap_or_default()
                .join("data")
                .join("logs")
        });
    std::fs::create_dir_all(&log_dir)
        .map_err(|_| "Could not create the JARVIS backend log directory.".to_string())?;
    let log_file = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(log_dir.join("backend.log"))
        .map_err(|_| "Could not open the JARVIS backend log file.".to_string())?;
    let stderr_log = log_file
        .try_clone()
        .map_err(|_| "Could not prepare the JARVIS backend log stream.".to_string())?;

    let child = command
        .env("PYTHONUNBUFFERED", "1")
        .stdin(Stdio::null())
        .stdout(Stdio::from(log_file))
        .stderr(Stdio::from(stderr_log))
        .spawn()
        .map_err(|_| {
            "Could not start the JARVIS backend. Check Python/packaged backend configuration."
                .to_string()
        })?;

    *slot = Some(child);
    Ok("JARVIS backend process started.".into())
}

#[tauri::command]
fn stop_backend(state: State<'_, BackendProcess>) -> Result<String, String> {
    let mut slot = state
        .0
        .lock()
        .map_err(|_| "Backend process state is unavailable.".to_string())?;
    if let Some(mut child) = slot.take() {
        child
            .kill()
            .map_err(|_| "Could not stop the JARVIS backend process.".to_string())?;
        child
            .wait()
            .map_err(|_| "Could not confirm backend process shutdown.".to_string())?;
        Ok("JARVIS backend stopped.".into())
    } else {
        Ok("No backend process is managed by this desktop session.".into())
    }
}

#[tauri::command]
fn backend_status(state: State<'_, BackendProcess>) -> Result<bool, String> {
    let mut slot = state
        .0
        .lock()
        .map_err(|_| "Backend process state is unavailable.".to_string())?;
    if let Some(child) = slot.as_mut() {
        match child.try_wait() {
            Ok(None) => return Ok(true),
            Ok(Some(_)) => *slot = None,
            Err(_) => return Err("Could not inspect the JARVIS backend process.".into()),
        }
    }
    Ok(backend_port_is_open())
}

#[tauri::command]
fn store_local_session_token(token: String) -> Result<(), String> {
    let token = token.trim();
    if token.len() < 32 {
        return Err("The local session token must contain at least 32 characters.".into());
    }

    #[cfg(target_os = "windows")]
    {
        let entry = keyring::Entry::new("JARVIS", "local-session")
            .map_err(|_| "Windows Credential Manager is unavailable.".to_string())?;
        entry
            .set_password(token)
            .map_err(|_| "Could not store the token in Windows Credential Manager.".to_string())
    }

    #[cfg(not(target_os = "windows"))]
    {
        Err("Secure local-session storage is currently supported on Windows only.".into())
    }
}

#[tauri::command]
fn load_local_session_token() -> Result<Option<String>, String> {
    #[cfg(target_os = "windows")]
    {
        let entry = keyring::Entry::new("JARVIS", "local-session")
            .map_err(|_| "Windows Credential Manager is unavailable.".to_string())?;
        match entry.get_password() {
            Ok(token) => Ok(Some(token)),
            Err(keyring::Error::NoEntry) => Ok(None),
            Err(_) => Err("Could not read the saved token from Windows Credential Manager.".into()),
        }
    }

    #[cfg(not(target_os = "windows"))]
    {
        Ok(None)
    }
}

#[tauri::command]
fn forget_local_session_token() -> Result<(), String> {
    #[cfg(target_os = "windows")]
    {
        let entry = keyring::Entry::new("JARVIS", "local-session")
            .map_err(|_| "Windows Credential Manager is unavailable.".to_string())?;
        match entry.delete_credential() {
            Ok(()) => Ok(()),
            Err(keyring::Error::NoEntry) => Ok(()),
            Err(_) => Err("Could not remove the saved token from Windows Credential Manager.".to_string()),
        }
    }

    #[cfg(not(target_os = "windows"))]
    {
        Err("Secure local-session storage is currently supported on Windows only.".into())
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(BackendProcess::default())
        .invoke_handler(tauri::generate_handler![
            app_version,
            start_backend,
            stop_backend,
            backend_status,
            store_local_session_token,
            load_local_session_token,
            forget_local_session_token
        ])
        .run(tauri::generate_context!())
        .expect("error while running JARVIS desktop application");
}
