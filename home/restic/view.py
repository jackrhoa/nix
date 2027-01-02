import difflib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from pathlib import PurePosixPath

from rich.syntax import Syntax
from textual import work
from textual.app import App
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Footer, Header, Static, Tree
from textual.worker import get_current_worker

RESTIC = "restic-r2"
PREVIEW_BYTES = 256 * 1024
COLORS = {"+": "green", "~": "yellow", "-": "red"}
NVIM_FILETYPE = (
    "lua vim.bo.filetype = vim.filetype.match("
    "{ filename = vim.env.R3_VIEW_NAME, buf = 0 }) or ''"
)


def restic(*args):
    result = subprocess.run([RESTIC, "--no-lock", *args], capture_output=True)
    if result.returncode != 0:
        message = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(message or f"restic exited with {result.returncode}")
    return result.stdout


def short_path(path):
    path = PurePosixPath(path)
    home = PurePosixPath(os.path.expanduser("~"))
    if path.is_relative_to(home):
        return str("~" / path.relative_to(home))
    return str(path)


def list_snapshots():
    return json.loads(restic("snapshots", "--json"))[::-1]


def escape(text):
    return text.replace("[", r"\[")


def format_size(size):
    if size < 1000:
        return f"{size} B"
    for unit in ("kB", "MB", "GB"):
        size /= 1000
        if size < 999.95:
            return f"{size:.1f} {unit}"
    return f"{size / 1000:.1f} TB"


def format_resize(old, new):
    if old == new:
        return f"[dim]{format_size(new)}[/]"
    color = "green" if new > old else "red"
    before, after = format_size(old), format_size(new)
    text = after if before == after else f"{before} → {after}"
    return f"[{color}]{text}[/]"


def count_dirs(summary):
    return sum(summary[f"dirs_{kind}"] for kind in ("new", "changed", "unmodified"))


def summarize(snapshots):
    by_id = {snapshot["id"]: snapshot for snapshot in snapshots}
    for snapshot in snapshots:
        summary = snapshot.get("summary")
        previous = by_id.get(snapshot.get("parent"))
        before = previous and previous.get("summary")
        snapshot["previous"] = previous and previous["id"]
        snapshot["unchanged"] = False
        snapshot["counts"] = {}
        snapshot["sizes"] = None
        if not summary:
            continue
        counts = {"+": summary["files_new"], "~": summary["files_changed"], "-": 0}
        if before:
            total = before["total_files_processed"] + summary["files_new"]
            counts["-"] = total - summary["total_files_processed"]
            same_dirs = count_dirs(summary) == count_dirs(before)
            snapshot["unchanged"] = (
                same_dirs and not summary["dirs_new"] and not any(counts.values())
            )
        if before or not snapshot.get("parent"):
            old_size = before["total_bytes_processed"] if before else 0
            snapshot["sizes"] = (old_size, summary["total_bytes_processed"])
        snapshot["counts"] = counts


def list_entries(snapshot):
    lines = restic("ls", "--json", snapshot).splitlines()
    entries = [json.loads(line) for line in lines]
    return [entry for entry in entries if entry.get("type") in ("dir", "file")]


def list_changes(previous, snapshot):
    lines = restic("diff", "--json", previous, snapshot).splitlines()
    messages = [json.loads(line) for line in lines]
    return [item for item in messages if item.get("message_type") == "change"]


def dump_command(snapshot, path):
    return [RESTIC, "--no-lock", "dump", snapshot, path]


def read_preview(snapshot, path):
    with subprocess.Popen(
        dump_command(snapshot, path), stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as process:
        content = process.stdout.read(PREVIEW_BYTES + 1)
        if len(content) > PREVIEW_BYTES:
            process.kill()
            return content[:PREVIEW_BYTES], True
        message = process.stderr.read().decode(errors="replace").strip()
    if process.returncode != 0:
        raise RuntimeError(message or f"restic exited with {process.returncode}")
    return content, False


def diff_text(old, new):
    lines = difflib.unified_diff(
        old.decode(errors="replace").splitlines(),
        new.decode(errors="replace").splitlines(),
        "before",
        "after",
        lineterm="",
    )
    return "\n".join(lines)


class ResticView(App):
    TITLE = "Restic backups"
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    Tree { width: 2fr; }
    VerticalScroll { width: 3fr; border-left: solid $primary; padding: 0 1; }
    """
    BINDINGS = [
        ("o", "open", "Open in nvim"),
        ("u", "toggle_unchanged", "Group/list unchanged"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self):
        super().__init__()
        self.current = None
        self.snapshots = []
        self.hide_unchanged = True

    def compose(self):
        yield Header()
        with Horizontal():
            yield Tree("Snapshots")
            with VerticalScroll():
                yield Static("Select a file to preview it.", id="preview")
        yield Footer()

    def on_mount(self):
        tree = self.query_one(Tree)
        tree.root.add_leaf("Loading snapshots...")
        tree.root.expand()
        tree.focus()
        self.load_snapshots()

    def show(self, content):
        self.query_one("#preview", Static).update(content)

    def fail(self, error):
        self.notify(str(error), title="Restic failed", severity="error", markup=False)

    @work(thread=True)
    def load_snapshots(self):
        try:
            snapshots = list_snapshots()
        except (OSError, RuntimeError) as error:
            self.call_from_thread(self.replace_children, "Could not load snapshots")
            self.call_from_thread(self.fail, error)
            return
        self.call_from_thread(self.add_snapshots, snapshots)

    def replace_children(self, message):
        root = self.query_one(Tree).root
        root.remove_children()
        root.add_leaf(message)

    def add_snapshots(self, snapshots):
        if not snapshots:
            self.replace_children("No snapshots yet")
            return
        self.snapshots = snapshots
        summarize(snapshots)
        self.query_one(Tree).root.remove_children()
        self.update_snapshots()

    def snapshot_label(self, snapshot):
        time = snapshot["time"][:16].replace("T", " ")
        paths = escape(", ".join(map(short_path, snapshot["paths"])))
        if snapshot["unchanged"]:
            return f"[dim]{time}  no changes  {paths}[/dim]"
        parts = [
            f"[{COLORS[sign]}]{sign}{count}[/]"
            for sign, count in snapshot["counts"].items()
            if count
        ]
        if snapshot["sizes"] and snapshot["sizes"][0] != snapshot["sizes"][1]:
            parts.append(format_resize(*snapshot["sizes"]))
        return f"{time}  {' '.join(parts) or 'folders changed'}  [dim]{paths}[/dim]"

    def add_snapshot(self, parent, snapshot, before=None):
        parent.add(
            self.snapshot_label(snapshot), data=("snapshot", snapshot), before=before
        )

    def add_group(self, parent, snapshots, before):
        newest, oldest = (
            snapshot["time"][5:16].replace("T", " ")
            for snapshot in (snapshots[0], snapshots[-1])
        )
        times = newest if len(snapshots) == 1 else f"{oldest} to {newest}"
        group = parent.add(
            f"[dim]··· {len(snapshots)} unchanged ···  {times}[/dim]",
            data=("group",),
            before=before,
        )
        for snapshot in snapshots:
            self.add_snapshot(group, snapshot)

    def update_snapshots(self):
        root = self.query_one(Tree).root
        kept = set()
        for node in list(root.children):
            if node.data[0] == "group" or node.data[1]["unchanged"]:
                node.remove()
            else:
                kept.add(node.data[1]["id"])
        index = 0
        for unchanged, run in groupby(self.snapshots, lambda item: item["unchanged"]):
            run = list(run)
            if unchanged and self.hide_unchanged:
                before = index if index < len(root.children) else None
                self.add_group(root, run, before)
                index += 1
                continue
            for snapshot in run:
                if snapshot["id"] not in kept:
                    before = index if index < len(root.children) else None
                    self.add_snapshot(root, snapshot, before)
                index += 1
        hidden = sum(item["unchanged"] for item in self.snapshots)
        root.set_label(f"Snapshots ({len(self.snapshots)}, {hidden} unchanged)")

    def action_toggle_unchanged(self):
        if not self.snapshots:
            return
        self.hide_unchanged = not self.hide_unchanged
        self.update_snapshots()

    def on_tree_node_expanded(self, event):
        node = event.node
        if node.data and node.data[0] == "snapshot":
            snapshot = node.data[1]
            node.data = ("loaded", snapshot)
            node.add_leaf("Loading files...")
            self.load_entries(node, snapshot)

    @work(thread=True)
    def load_entries(self, node, snapshot):
        try:
            old_entries, changes = [], None
            with ThreadPoolExecutor() as pool:
                current = pool.submit(list_entries, snapshot["id"])
                if snapshot["previous"] and not snapshot["unchanged"]:
                    old = pool.submit(list_entries, snapshot["previous"])
                    diff = pool.submit(list_changes, snapshot["previous"], snapshot["id"])
                    old_entries, changes = old.result(), diff.result()
                entries = current.result()
        except (OSError, RuntimeError) as error:
            self.call_from_thread(self.reset_snapshot, node, snapshot)
            self.call_from_thread(self.fail, error)
            return
        self.call_from_thread(self.add_contents, node, snapshot, entries, old_entries, changes)

    def reset_snapshot(self, node, snapshot):
        node.remove_children()
        node.collapse()
        node.data = ("snapshot", snapshot)

    def add_contents(self, node, snapshot, entries, old_entries, changes):
        node.remove_children()
        old = {item["path"]: item for item in old_entries}
        signs = {}
        for change in changes or []:
            sign = change["modifier"][0]
            signs[change["path"].rstrip("/")] = sign if sign in "+-" else "~"
        current = {item["path"] for item in entries}
        deleted = [
            item
            for path, item in old.items()
            if path not in current and signs.get(path) == "-"
        ]
        merged = sorted(
            [*entries, *deleted], key=lambda item: PurePosixPath(item["path"]).parts
        )
        if changes is not None and not signs:
            node.add_leaf("[dim]Only timestamps, permissions or folders changed[/]")
        self.add_entries(node, snapshot, merged, old, signs)

    def file_details(self, snapshot, entry, old, sign):
        path, size = entry["path"], entry.get("size", 0)
        before = old.get(path)
        if sign == "-":
            return f"[red]{format_size(size)}[/]", ("file", snapshot["previous"], path)
        if sign == "+":
            return f"[green]{format_size(size)}[/]", ("file", snapshot["id"], path)
        if sign == "~" and before and before["type"] == "file":
            data = ("change", snapshot["id"], path, snapshot["previous"])
            return format_resize(before.get("size", 0), size), data
        return f"[dim]{format_size(size)}[/]", ("file", snapshot["id"], path)

    def add_entries(self, node, snapshot, entries, old, signs):
        roots = {PurePosixPath(path) for path in snapshot["paths"]}
        folders = {path: node for path in roots if path == PurePosixPath("/")}
        changed = {parent for path in signs for parent in PurePosixPath(path).parents}
        empty = True
        for entry in entries:
            path = PurePosixPath(entry["path"])
            is_folder = entry["type"] == "dir"
            if path.parent in folders:
                parent, label = folders[path.parent], path.name
            elif path in roots and is_folder and len(roots) == 1:
                folders[path] = node
                continue
            elif path in roots:
                parent, label = node, short_path(path)
            else:
                continue
            empty = False
            sign = signs.get(entry["path"])
            label = escape(label)
            if sign:
                label = f"[{COLORS[sign]}]{sign} {label}[/]"
            if is_folder:
                folders[path] = parent.add(
                    label, data=("dir",), expand=path in changed
                )
            else:
                size, data = self.file_details(snapshot, entry, old, sign)
                parent.add_leaf(f"{label}  {size}", data=data)
        if empty:
            node.add_leaf("No files")
        while len(node.children) == 1 and node.children[0].allow_expand:
            node = node.children[0]
            node.expand()

    def on_tree_node_selected(self, event):
        data = event.node.data
        if data and data[0] in ("file", "change"):
            self.current = None
            self.show("Loading...")
            self.load_file(*data[1:])

    @work(thread=True, exclusive=True, group="preview")
    def load_file(self, snapshot, path, previous=None):
        worker = get_current_worker()
        try:
            content, cut = read_preview(snapshot, path)
            diff = None
            if previous and not cut and b"\0" not in content[:8192]:
                old, old_cut = read_preview(previous, path)
                if not old_cut and b"\0" not in old[:8192]:
                    diff = diff_text(old, content)
        except (OSError, RuntimeError) as error:
            if not worker.is_cancelled:
                self.call_from_thread(self.show, "")
                self.call_from_thread(self.fail, error)
            return
        if not worker.is_cancelled:
            self.call_from_thread(self.show_file, snapshot, path, content, cut, diff)

    def show_file(self, snapshot, path, content, cut, diff):
        self.query_one(VerticalScroll).scroll_home(animate=False)
        if b"\0" in content[:8192]:
            self.show("Binary file, no preview")
            return
        self.current = (snapshot, path)
        if diff:
            self.show(Syntax(diff, "diff", theme="ansi_dark", word_wrap=True))
            return
        text = content.decode(errors="replace")
        lexer = Syntax.guess_lexer(path, text)
        self.show(Syntax(text, lexer, theme="ansi_dark", word_wrap=True))
        if cut:
            self.notify("Preview is cut short. Press o to see the whole file.")

    def action_open(self):
        if self.current is None:
            self.notify("Select a text file first.")
            return
        snapshot, path = self.current
        with self.suspend(), subprocess.Popen(
            dump_command(snapshot, path), stdout=subprocess.PIPE
        ) as dump:
            subprocess.run(
                ["nvim", "-n", "-i", "NONE", "-R", "-c", NVIM_FILETYPE, "-"],
                stdin=dump.stdout,
                env={**os.environ, "R3_VIEW_NAME": PurePosixPath(path).name},
            )
            dump.stdout.close()


if __name__ == "__main__":
    ResticView().run()
