use std::io::{self, Read, Write};
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::Value;

const RESET: &str = "\x1b[0m";
const BOLD: &str = "\x1b[1m";
const RED: &str = "\x1b[31m";
const GREEN: &str = "\x1b[32m";
const YELLOW: &str = "\x1b[33m";
const BLUE: &str = "\x1b[34m";
const MAGENTA: &str = "\x1b[35m";
const CYAN: &str = "\x1b[36m";
const GRAY: &str = "\x1b[90m";

const NEAREST: &str = "latest(heads(::@ & bookmarks()))";

fn jj(dir: &str, revset: &str, template: &str) -> Option<Child> {
    Command::new(option_env!("JJ_BIN").unwrap_or("jj"))
        .args(["log", "--ignore-working-copy", "--no-graph", "--color", "never"])
        .args(["-r", revset, "-T", template])
        .current_dir(dir)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .ok()
}

fn git_branch(dir: &str) -> Option<Child> {
    Command::new(option_env!("GIT_BIN").unwrap_or("git"))
        .args(["--no-optional-locks", "branch", "--show-current"])
        .current_dir(dir)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()
}

fn finish(child: Option<Child>, show_errors: bool) -> Option<String> {
    let output = child?.wait_with_output().ok()?;
    if show_errors {
        let _ = io::stderr().write_all(&output.stderr);
    }
    let text = String::from_utf8_lossy(&output.stdout).trim().to_string();
    (output.status.success() && !text.is_empty()).then_some(text)
}

fn location(dir: &str) -> Option<String> {
    let git = git_branch(dir);
    let change = jj(dir, "@", "change_id.shortest()");
    let bookmark = jj(dir, NEAREST, r#"local_bookmarks.map(|b| b.name()).join(",")"#);
    let ahead = jj(dir, &format!("coalesce({NEAREST}, @)..@"), r#""x""#);

    let branch = finish(git, false);
    let change = finish(change, false);
    let bookmark = finish(bookmark, change.is_some());
    let ahead = finish(ahead, change.is_some());

    let Some(change) = change else {
        return branch.map(|branch| format!("{CYAN}{branch}{RESET}"));
    };
    let change = format!("{MAGENTA}{change}{RESET}");
    let Some(bookmark) = bookmark else {
        return Some(change);
    };
    let distance = ahead.map_or(String::new(), |marks| format!("+{}", marks.len()));
    Some(format!("{change} {GRAY}·{RESET} {CYAN}{bookmark}{distance}{RESET}"))
}

fn usage(label: &str, percent: f64) -> String {
    let rounded = percent.round_ties_even();
    let color = if rounded >= 90.0 {
        RED
    } else if rounded >= 70.0 {
        YELLOW
    } else {
        GREEN
    };
    format!("{color}{label}:{rounded:.0}%{RESET}")
}

fn time_left(seconds: u64) -> String {
    let hours = seconds / 3600;
    let minutes = seconds % 3600 / 60;
    if hours > 0 {
        format!("{hours}h{minutes:02}m")
    } else {
        format!("{minutes}m")
    }
}

fn limits(input: &Value, now: f64) -> Vec<String> {
    let number = |path: &str| input.pointer(path).and_then(Value::as_f64);
    let mut parts = Vec::new();
    if let Some(percent) = number("/rate_limits/five_hour/used_percentage") {
        let mut part = usage("5h", percent);
        let left = number("/rate_limits/five_hour/resets_at").map(|at| at - now);
        if let Some(left) = left.filter(|left| *left > 0.0) {
            part.push_str(&format!("({})", time_left(left as u64)));
        }
        parts.push(part);
    }
    if let Some(percent) = number("/rate_limits/seven_day/used_percentage") {
        parts.push(usage("7d", percent));
    }
    parts
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut raw = String::new();
    io::stdin().read_to_string(&mut raw)?;
    let input: Value = serde_json::from_str(&raw)?;
    let text = |path: &str| input.pointer(path).and_then(Value::as_str);

    let dir = text("/workspace/current_dir").unwrap_or(".");
    let name = Path::new(dir)
        .file_name()
        .map_or(dir.into(), |name| name.to_string_lossy());
    let model = text("/model/display_name").unwrap_or("unknown");
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs_f64();

    let mut sections = vec![format!("{BLUE}{name}{RESET}")];
    sections.extend(location(dir));
    sections.push(format!("{BOLD}{model}{RESET}"));
    let limits = limits(&input, now);
    if !limits.is_empty() {
        sections.push(limits.join(" "));
    }
    let line = sections.join(&format!(" {GRAY}│{RESET} "));

    io::stdout().write_all(line.as_bytes())?;
    Ok(())
}
