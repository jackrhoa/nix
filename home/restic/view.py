import json
import os
import subprocess
from pathlib import PurePosixPath

from rich.syntax import Syntax
from textual import work
from textual.app import App
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Footer, Header, Static, Tree
from textual.worker import get_current_worker

RESTIC = "restic-r2"
PREVIEW_BYTES = 256 * 1024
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


def list_entries(snapshot):
    lines = restic("ls", "--json", snapshot).splitlines()
    entries = [json.loads(line) for line in lines]
    return [entry for entry in entries if entry.get("type") in ("dir", "file")]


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


class ResticView(App):
    TITLE = "Restic backups"
    ENABLE_COMMAND_PALETTE = False
    CSS = """
    Tree { width: 2fr; }
    VerticalScroll { width: 3fr; border-left: solid $primary; padding: 0 1; }
    """
    BINDINGS = [("o", "open", "Open in nvim"), ("q", "quit", "Quit")]

    def __init__(self):
        super().__init__()
        self.current = None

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
        root = self.query_one(Tree).root
        root.remove_children()
        for snapshot in snapshots:
            time = snapshot["time"][:16].replace("T", " ")
            label = f"{time}  {', '.join(map(short_path, snapshot['paths']))}"
            root.add(label.replace("[", r"\["), data=("snapshot", snapshot))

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
            entries = list_entries(snapshot["id"])
        except (OSError, RuntimeError) as error:
            self.call_from_thread(self.reset_snapshot, node, snapshot)
            self.call_from_thread(self.fail, error)
            return
        self.call_from_thread(self.add_entries, node, snapshot, entries)

    def reset_snapshot(self, node, snapshot):
        node.remove_children()
        node.collapse()
        node.data = ("snapshot", snapshot)

    def add_entries(self, node, snapshot, entries):
        node.remove_children()
        roots = {PurePosixPath(path) for path in snapshot["paths"]}
        folders = {path: node for path in roots if path == PurePosixPath("/")}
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
            label = label.replace("[", r"\[")
            if is_folder:
                folders[path] = parent.add(label, data=("dir",))
            else:
                parent.add_leaf(label, data=("file", snapshot["id"], entry["path"]))
        if not node.children:
            node.add_leaf("No files")
        while len(node.children) == 1 and node.children[0].allow_expand:
            node = node.children[0]
            node.expand()

    def on_tree_node_selected(self, event):
        data = event.node.data
        if data and data[0] == "file":
            self.current = None
            self.show("Loading...")
            self.load_file(data[1], data[2])

    @work(thread=True, exclusive=True, group="preview")
    def load_file(self, snapshot, path):
        worker = get_current_worker()
        try:
            content, cut = read_preview(snapshot, path)
        except (OSError, RuntimeError) as error:
            if not worker.is_cancelled:
                self.call_from_thread(self.show, "")
                self.call_from_thread(self.fail, error)
            return
        if not worker.is_cancelled:
            self.call_from_thread(self.show_file, snapshot, path, content, cut)

    def show_file(self, snapshot, path, content, cut):
        self.query_one(VerticalScroll).scroll_home(animate=False)
        if b"\0" in content[:8192]:
            self.show("Binary file, no preview")
            return
        self.current = (snapshot, path)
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
