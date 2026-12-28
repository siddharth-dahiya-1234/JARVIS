#[tauri::command]
fn app_version() -> &'static str {
    env!("CARGO_PKG_VERSION")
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
            Err(error) if error.kind() == keyring::ErrorKind::NoEntry => Ok(None),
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
            Err(error) if error.kind() == keyring::ErrorKind::NoEntry => Ok(()),
            Err(_) => Err("Could not remove the saved token from Windows Credential Manager.".into()),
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
        .invoke_handler(tauri::generate_handler![
            app_version,
            store_local_session_token,
            load_local_session_token,
            forget_local_session_token
        ])
        .run(tauri::generate_context!())
        .expect("error while running JARVIS desktop application");
}
