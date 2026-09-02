import sys
import traceback
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from .config import SiteConfig
from .site import build_site, report_build
from .watcher import InotifyWatcher


class DevelopmentHandler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "credentialless")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


def develop(
    config: SiteConfig,
    *,
    config_path: Path,
    host: str = "localhost",
    port: int = 1313,
    interval: float = 0.25,
) -> None:
    """Build, serve, and rebuild the site when source files change."""
    print("Initial build...", flush=True)
    report_build(
        build_site(
            config,
            development=True,
            progress=lambda message: print(message, flush=True),
        )
    )

    def handler(*args: object, **kwargs: object) -> DevelopmentHandler:
        return DevelopmentHandler(*args, directory=str(config.output), **kwargs)

    server = ThreadingHTTPServer((host, port), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Serving {config.output} at http://{host}:{port}", flush=True)
    print("Watching for changes. Press Ctrl+C to stop.", flush=True)

    watched = (
        config.content,
        config.schemas,
        config.templates,
        config.assets,
        config.data,
        *((config.frontend.source,) if config.frontend else ()),
        *(config.root / name.split(".", 1)[0] for name in config.plugins),
    )
    frontend_files = tuple(config.frontend.watch) if config.frontend else ()
    watcher = InotifyWatcher(watched, (config_path, *frontend_files))
    print("Watch roots:", flush=True)
    for root in (*watched, config_path, *frontend_files):
        state = "present" if root.exists() else "missing"
        print(f"  {root.resolve()} ({state})", flush=True)
    print(
        f"Watching {watcher.directory_count} directories with inotify.",
        flush=True,
    )
    try:
        while True:
            changed = watcher.wait(debounce=interval)
            _report_changes(changed)
            print("Rebuilding...", flush=True)
            try:
                result = build_site(
                    config,
                    development=True,
                    progress=lambda message: print(message, flush=True),
                )
            except Exception:
                traceback.print_exc(file=sys.stderr)
                print(
                    "Build failed; continuing to watch.",
                    file=sys.stderr,
                    flush=True,
                )
            else:
                report_build(result)
    except KeyboardInterrupt:
        print("\nStopping development server.", flush=True)
    finally:
        watcher.close()
        server.shutdown()
        server.server_close()
        thread.join()


def _report_changes(changed: set[Path]) -> None:
    for path in sorted(changed):
        status = "Changed" if path.exists() else "Removed"
        try:
            display = path.relative_to(Path.cwd().resolve())
        except ValueError:
            display = path
        print(f"{status} {display}", flush=True)
