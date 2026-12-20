//! The tracking server (Python, `vtrack run --app`) as a child process.
//!
//! The child prints one JSON line `{"ready":true,"port":N}` when its local
//! server is up; the windows ask for that port. Its stdin stays open while the
//! app runs: when the app exits (even by crashing) stdin closes and the child
//! stops by itself. If it dies unexpectedly it is restarted, with back-off.

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

#[derive(Default)]
struct Inner {
    resource_dir: Option<PathBuf>,
    child: Option<Child>,
    stdin: Option<ChildStdin>,
    port: Option<u16>,
    generation: u64,
    stopping: bool,
}

#[derive(Clone, Default)]
pub struct Server(Arc<Mutex<Inner>>);

/// How to start the tracker: the bundled binary in a release, `uv run` in dev.
/// VTRACK_EXTRA_ARGS adds options, e.g. `--source clip.mp4` for a demo.
fn command(resource_dir: Option<&Path>) -> Command {
    let mut c = base_command(resource_dir);
    if let Ok(extra) = std::env::var("VTRACK_EXTRA_ARGS") {
        c.args(extra.split_whitespace());
    }
    c
}

fn base_command(resource_dir: Option<&Path>) -> Command {
    let args = ["run", "--app", "--port", "0"];
    // 1. Release: the frozen tracker bundled as a resource
    //    (macOS: Contents/Resources/vtrack-server/vtrack-server), or next to our executable.
    let exe_dir = std::env::current_exe().ok().and_then(|e| e.parent().map(Path::to_path_buf));
    let dirs = [resource_dir.map(|d| d.join("vtrack-server")), exe_dir];
    for dir in dirs.into_iter().flatten() {
        for name in ["vtrack-server", "vtrack-server.exe"] {
            let p = dir.join(name);
            if p.is_file() {
                let mut c = Command::new(p);
                c.args(args);
                return c;
            }
        }
    }
    // 2. Development: the Python project in ../../core (or VTRACK_CORE_DIR).
    let core = std::env::var_os("VTRACK_CORE_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(concat!(env!("CARGO_MANIFEST_DIR"), "/../../core")));
    let mut c = Command::new("uv");
    c.arg("run").arg("--project").arg(core).arg("vtrack").args(args);
    c
}

impl Server {
    /// Where the app's bundled resources live (set once at start-up).
    pub fn set_resource_dir(&self, dir: Option<PathBuf>) {
        self.0.lock().unwrap().resource_dir = dir;
    }

    pub fn port(&self) -> Option<u16> {
        self.0.lock().unwrap().port
    }

    pub fn start(&self) {
        let (generation, resource_dir) = {
            let mut s = self.0.lock().unwrap();
            if s.child.is_some() || s.stopping {
                return;
            }
            s.generation += 1;
            (s.generation, s.resource_dir.clone())
        };
        let mut cmd = command(resource_dir.as_deref());
        cmd.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::inherit());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            cmd.creation_flags(CREATE_NO_WINDOW);
        }
        #[cfg(unix)]
        {
            use std::os::unix::process::CommandExt;
            cmd.process_group(0); // so `uv` and its Python child stop together
        }
        let mut child = match cmd.spawn() {
            Ok(c) => c,
            Err(e) => {
                eprintln!("vcc: cannot start the tracking server: {e}");
                return;
            }
        };
        let stdout = child.stdout.take();
        let stdin = child.stdin.take();
        {
            let mut s = self.0.lock().unwrap();
            s.child = Some(child);
            s.stdin = stdin;
            s.port = None;
        }
        let me = self.clone();
        let started = Instant::now();
        thread::spawn(move || {
            if let Some(out) = stdout {
                for line in BufReader::new(out).lines().map_while(Result::ok) {
                    if let Ok(v) = serde_json::from_str::<serde_json::Value>(&line) {
                        if v["ready"] == true {
                            if let Some(p) = v["port"].as_u64() {
                                me.0.lock().unwrap().port = Some(p as u16);
                            }
                        }
                    }
                }
            }
            // stdout closed: the child exited.
            let restart = {
                let mut s = me.0.lock().unwrap();
                if s.generation != generation {
                    false
                } else {
                    if let Some(mut c) = s.child.take() {
                        let _ = c.wait();
                    }
                    s.stdin = None;
                    s.port = None;
                    !s.stopping
                }
            };
            if restart {
                // Crashed: retry, but not in a tight loop.
                let wait = if started.elapsed() < Duration::from_secs(10) { 5 } else { 1 };
                thread::sleep(Duration::from_secs(wait));
                me.start();
            }
        });
    }

    pub fn stop(&self) {
        let child = {
            let mut s = self.0.lock().unwrap();
            s.stopping = true;
            s.stdin = None; // closing stdin asks the child to exit
            s.port = None;
            s.child.take()
        };
        if let Some(mut c) = child {
            let deadline = Instant::now() + Duration::from_secs(3);
            while Instant::now() < deadline {
                if let Ok(Some(_)) = c.try_wait() {
                    return;
                }
                thread::sleep(Duration::from_millis(50));
            }
            kill_tree(&mut c);
        }
    }

    pub fn restart(&self) {
        self.stop();
        self.0.lock().unwrap().stopping = false;
        self.start();
    }
}

fn kill_tree(c: &mut Child) {
    #[cfg(unix)]
    {
        let _ = Command::new("kill").args(["-TERM", &format!("-{}", c.id())]).status();
        thread::sleep(Duration::from_millis(300));
    }
    #[cfg(windows)]
    {
        let _ = Command::new("taskkill").args(["/T", "/F", "/PID", &c.id().to_string()]).status();
    }
    let _ = c.kill();
    let _ = c.wait();
}
