//! Native shell: tray / menu-bar icon, popover and settings windows, and the
//! tracking server child process. All UI lives in the web pages (app/ui).

mod server;

use server::Server;
use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager, RunEvent, WebviewUrl, WebviewWindow, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_positioner::{Position, WindowExt};

const POPOVER: &str = "popover";
const SETTINGS: &str = "settings";

#[tauri::command]
fn server_port(server: tauri::State<Server>) -> Option<u16> {
    server.port()
}

#[tauri::command]
fn restart_server(server: tauri::State<Server>) {
    server.restart();
}

#[tauri::command]
fn open_settings(app: AppHandle, tab: Option<String>) {
    show_settings(&app, tab.as_deref());
}

#[tauri::command]
fn quit(app: AppHandle) {
    app.exit(0);
}

fn popover(app: &AppHandle) -> WebviewWindow {
    if let Some(w) = app.get_webview_window(POPOVER) {
        return w;
    }
    // macOS / Windows: a frameless popover by the tray icon that closes when
    // the user clicks elsewhere, like a menu. Linux: tray positions and focus
    // behave differently per desktop, so it is a normal window there.
    let popover_style = cfg!(any(target_os = "macos", target_os = "windows"));
    let w = WebviewWindowBuilder::new(app, POPOVER, WebviewUrl::App("popover.html".into()))
        .title("Virtual character camera")
        .inner_size(340.0, 640.0)
        .resizable(false)
        .decorations(!popover_style)
        .always_on_top(popover_style)
        .skip_taskbar(popover_style)
        .visible(false)
        .build()
        .expect("create popover window");
    let me = w.clone();
    w.on_window_event(move |e| match e {
        WindowEvent::Focused(false) if popover_style => {
            let _ = me.hide();
        }
        // Closing only hides it; the app keeps running in the tray.
        WindowEvent::CloseRequested { api, .. } => {
            api.prevent_close();
            let _ = me.hide();
        }
        _ => {}
    });
    w
}

fn toggle_popover(app: &AppHandle) {
    let w = popover(app);
    if w.is_visible().unwrap_or(false) {
        let _ = w.hide();
    } else {
        // Next to the tray icon where the platform tells us where it is.
        if cfg!(any(target_os = "macos", target_os = "windows")) && w.move_window(Position::TrayCenter).is_err() {
            let _ = w.move_window(Position::TopRight);
        }
        let _ = w.show();
        let _ = w.set_focus();
    }
}

fn show_settings(app: &AppHandle, tab: Option<&str>) {
    let url = match tab {
        Some(t) => format!("settings.html#{t}"),
        None => "settings.html".to_string(),
    };
    if let Some(w) = app.get_webview_window(SETTINGS) {
        if let Some(t) = tab {
            let _ = w.eval(&format!("location.hash = {:?}", t));
        }
        let _ = w.show();
        let _ = w.unminimize();
        let _ = w.set_focus();
        return;
    }
    let _ = WebviewWindowBuilder::new(app, SETTINGS, WebviewUrl::App(url.into()))
        .title("Settings")
        .inner_size(760.0, 620.0)
        .min_inner_size(600.0, 480.0)
        .build();
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let server = Server::default();
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            // Opening the app again shows the existing one.
            toggle_popover(app);
        }))
        .plugin(tauri_plugin_positioner::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_opener::init())
        .manage(server.clone())
        .invoke_handler(tauri::generate_handler![server_port, restart_server, open_settings, quit])
        .setup(move |app| {
            #[cfg(target_os = "macos")]
            app.set_activation_policy(tauri::ActivationPolicy::Accessory); // menu-bar app, no Dock icon

            server.set_resource_dir(app.path().resource_dir().ok());
            server.start();

            let open = MenuItem::with_id(app, "open", "Open", true, None::<&str>)?;
            let settings = MenuItem::with_id(app, "settings", "Settings…", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let sep = PredefinedMenuItem::separator(app)?;
            let menu = Menu::with_items(app, &[&open, &settings, &sep, &quit])?;
            let icon = tauri::image::Image::from_bytes(include_bytes!("../icons/tray.png"))?;
            TrayIconBuilder::with_id("main")
                .icon_templated(icon)
                .tooltip("Virtual character camera")
                .menu(&menu)
                // macOS and Windows: left click opens the popover, right click the menu.
                // Linux desktops usually only deliver the menu, which has "Open".
                .show_menu_on_left_click(false)
                .on_menu_event(|app, e| match e.id().as_ref() {
                    "open" => toggle_popover(app),
                    "settings" => show_settings(app, None),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, e| {
                    tauri_plugin_positioner::on_tray_event(tray.app_handle(), &e);
                    if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = e {
                        toggle_popover(tray.app_handle());
                    }
                })
                .build(app)?;

            // First launch: show the popover once so the user sees where it lives.
            toggle_popover(app.handle());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building the app");

    app.run(|app, event| match event {
        // Closing windows keeps the app in the tray.
        RunEvent::ExitRequested { code: None, api, .. } => api.prevent_exit(),
        RunEvent::Exit => app.state::<Server>().stop(),
        _ => {}
    });
}
