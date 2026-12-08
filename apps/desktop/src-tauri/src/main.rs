#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::Mutex;
use std::time::{Duration, Instant};

const GOOGLE_TOKEN_ENDPOINT: &str = "https://oauth2.googleapis.com/token";
const GOOGLE_REVOKE_ENDPOINT: &str = "https://oauth2.googleapis.com/revoke";

// Refresh token lives in Windows Credential Manager (keyring); the webview never persists it.
const SERVICE: &str = "app.pis.desktop";
const ACCOUNT: &str = "refresh-token";
const WAIT: Duration = Duration::from_secs(180);

#[derive(Default)]
struct Loopback(Mutex<Option<(TcpListener, String)>>);

fn entry() -> Result<keyring::Entry, String> {
    keyring::Entry::new(SERVICE, ACCOUNT).map_err(|_| "credential store unavailable".to_string())
}

#[tauri::command]
fn token_save(token: String) -> Result<(), String> {
    entry()?
        .set_password(&token)
        .map_err(|_| "could not save session".to_string())
}

#[tauri::command]
fn token_load() -> Result<Option<String>, String> {
    match entry()?.get_password() {
        Ok(t) => Ok(Some(t)),
        Err(keyring::Error::NoEntry) => Ok(None),
        Err(_) => Err("could not read session".to_string()),
    }
}

#[tauri::command]
fn token_clear() -> Result<(), String> {
    match entry()?.delete_credential() {
        Ok(()) | Err(keyring::Error::NoEntry) => Ok(()),
        Err(_) => Err("could not clear session".to_string()),
    }
}

#[derive(serde::Serialize)]
struct OidcHttpResponse {
    status: u16,
    body: String,
}

/// Keeps Google token exchange and revocation out of WebView CORS and fixes the
/// destinations so renderer input cannot make the native process contact arbitrary hosts.
#[tauri::command]
async fn google_oidc_post(
    operation: String,
    form: HashMap<String, String>,
) -> Result<OidcHttpResponse, String> {
    let (endpoint, allowed_fields) = match operation.as_str() {
        "token" => (
            GOOGLE_TOKEN_ENDPOINT,
            [
                "client_id",
                "grant_type",
                "code",
                "code_verifier",
                "redirect_uri",
                "refresh_token",
            ]
            .as_slice(),
        ),
        "revoke" => (
            GOOGLE_REVOKE_ENDPOINT,
            ["client_id", "token", "token_type_hint"].as_slice(),
        ),
        _ => return Err("unsupported identity operation".into()),
    };
    if form.is_empty()
        || form.len() > allowed_fields.len()
        || form
            .keys()
            .any(|key| !allowed_fields.contains(&key.as_str()))
        || form.contains_key("client_secret")
    {
        return Err("invalid sign-in request".into());
    }
    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(15))
        .redirect(reqwest::redirect::Policy::none())
        .build()
        .map_err(|_| "identity service unavailable".to_string())?;
    let response = client
        .post(endpoint)
        .form(&form)
        .send()
        .await
        .map_err(|_| "identity service unavailable".to_string())?;
    if response.content_length().is_some_and(|n| n > 65_536) {
        return Err("identity service response was too large".into());
    }
    let status = response.status().as_u16();
    let body = response
        .text()
        .await
        .map_err(|_| "identity service response was invalid".to_string())?;
    if body.len() > 65_536 {
        return Err("identity service response was too large".into());
    }
    Ok(OidcHttpResponse { status, body })
}

/// RFC 8252 loopback redirect: bind 127.0.0.1 on a random port (replaces any earlier pending listener).
#[tauri::command]
fn auth_listen(state: tauri::State<Loopback>, expected_state: String) -> Result<u16, String> {
    let l =
        TcpListener::bind("127.0.0.1:0").map_err(|_| "cannot open sign-in listener".to_string())?;
    l.set_nonblocking(true).map_err(|e| e.to_string())?;
    let port = l.local_addr().map_err(|e| e.to_string())?.port();
    *state.0.lock().unwrap() = Some((l, expected_state));
    Ok(port)
}

/// Waits for the single redirect request and returns its raw query string (never logged).
#[tauri::command]
async fn auth_wait(state: tauri::State<'_, Loopback>) -> Result<String, String> {
    let (l, expected_state) = state
        .0
        .lock()
        .unwrap()
        .take()
        .ok_or("no sign-in in progress")?;
    let deadline = Instant::now() + WAIT;
    while Instant::now() < deadline {
        match l.accept() {
            Ok((s, _)) => {
                // Stray requests (favicon, probes) are answered and ignored; only an OAuth redirect ends the wait.
                if let Some(q) = read_callback(s, &expected_state) {
                    return Ok(q);
                }
            }
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => {
                pause().await;
            }
            Err(_) => return Err("sign-in listener failed".into()),
        }
    }
    Err("sign-in timed out".into())
}

async fn pause() {
    tauri::async_runtime::spawn_blocking(|| std::thread::sleep(Duration::from_millis(100)))
        .await
        .ok();
}

fn read_callback(mut stream: TcpStream, expected_state: &str) -> Option<String> {
    stream.set_nonblocking(false).ok()?;
    stream.set_read_timeout(Some(Duration::from_secs(2))).ok()?;
    stream
        .set_write_timeout(Some(Duration::from_secs(2)))
        .ok()?;
    let mut line = String::new();
    BufReader::new(&stream)
        .take(8192)
        .read_line(&mut line)
        .ok()?;
    let query = callback_query(&line, expected_state);
    let (status, body) = if query.is_some() {
        ("200 OK", "Return to NexGauge to finish signing in.")
    } else {
        (
            "400 Bad Request",
            "This request does not match the pending NexGauge sign-in.",
        )
    };
    let _ = write!(
        stream,
        "HTTP/1.1 {status}\r\nContent-Type: text/plain; charset=utf-8\r\nCache-Control: no-store\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    );
    query
}

fn callback_query(line: &str, expected_state: &str) -> Option<String> {
    if !line.ends_with('\n') {
        return None;
    }
    let mut parts = line.split_whitespace();
    if parts.next()? != "GET" {
        return None;
    }
    let target = parts.next()?;
    let (path, query) = target.split_once('?')?;
    if !matches!(path, "/" | "/callback") {
        return None;
    }
    let url = tauri::Url::parse(&format!("http://127.0.0.1{target}")).ok()?;
    let mut fields = url.query_pairs();
    let states: Vec<_> = fields.clone().filter(|(key, _)| key == "state").collect();
    if states.len() != 1
        || states[0].1 != expected_state
        || !fields.any(|(key, value)| matches!(key.as_ref(), "code" | "error") && !value.is_empty())
    {
        return None;
    }
    Some(query.to_string())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .manage(Loopback::default())
        .invoke_handler(tauri::generate_handler![
            token_save,
            token_load,
            token_clear,
            auth_listen,
            auth_wait,
            google_oidc_post
        ])
        .run(tauri::generate_context!())
        .expect("error while running NexGauge desktop");
}

#[cfg(test)]
mod tests {
    use super::read_callback;
    use std::io::Write;
    use std::net::{TcpListener, TcpStream};
    use std::thread;

    fn callback_query(path: &str) -> Option<String> {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let path = path.to_string();
        let client = thread::spawn(move || {
            let mut stream = TcpStream::connect(address).unwrap();
            write!(stream, "GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n").unwrap();
        });
        let (stream, _) = listener.accept().unwrap();
        let query = read_callback(stream, "s");
        client.join().unwrap();
        query
    }

    #[test]
    fn accepts_google_root_loopback_redirect_and_legacy_callback_path() {
        assert_eq!(
            callback_query("/?code=google-code&state=s"),
            Some("code=google-code&state=s".into())
        );
        assert_eq!(
            callback_query("/callback?code=old-code&state=s"),
            Some("code=old-code&state=s".into())
        );
        assert_eq!(callback_query("/favicon.ico"), None);
        assert_eq!(callback_query("/"), None);
        assert_eq!(callback_query("/?code=unrelated&state=wrong"), None);
        assert_eq!(
            callback_query("/?error=access_denied&state=s"),
            Some("error=access_denied&state=s".into())
        );
        assert_eq!(callback_query("/?code=unrelated&state=s&state=s"), None);
    }
}
