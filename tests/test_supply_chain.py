"""What gets installed and built is fixed and checked: every Python package
is pinned with a checksum, every GitHub action is named by its commit, the
container's base image and the Python installer by their checksums. Before,
`pip install` took whatever was newest that day, and a moved action tag or a
swapped download would have been built into the app unnoticed."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def entries(lock: str) -> dict[str, list[str]]:
    """{package: [its lines]} for each pinned requirement in a lock file."""
    out: dict[str, list[str]] = {}
    for block in re.split(r"\n(?=[A-Za-z0-9])", "\n" + lock):
        lines = [ln for ln in block.strip().splitlines() if not ln.lstrip().startswith("#")]
        if lines:
            out.setdefault(re.split(r"[=<>!~ ;\[]", lines[0])[0].lower().replace("_", "-"), []).extend(lines)
    return out


def names(infile: str) -> set[str]:
    return {re.split(r"[=<>!~ ;\[]", ln.strip())[0].lower().replace("_", "-")
            for ln in infile.splitlines() if ln.strip() and not ln.lstrip().startswith(("#", "-"))}


class PinnedPackagesTest(unittest.TestCase):
    def check_lock(self, lock_name: str, in_names: set[str]):
        lock = entries(read(lock_name))
        self.assertGreater(len(lock), 20)
        for name, lines in lock.items():
            heads = [ln for ln in lines if not ln.startswith(" ")]
            for head in heads:
                self.assertRegex(head, rf"^[A-Za-z0-9_.-]+==[^ ;]+( ; .+)? \\$", f"{lock_name}: {name} is not pinned to one version")
            self.assertTrue(any("--hash=sha256:" in ln for ln in lines), f"{lock_name}: {name} has no checksum")
        self.assertEqual(in_names - set(lock), set(), f"{lock_name} was not made again after its .in file changed")

    def test_every_package_is_pinned_with_a_checksum(self):
        self.check_lock("requirements.txt", names(read("requirements.in")))

    def test_the_desktop_build_too_and_in_the_same_versions(self):
        self.check_lock("desktop/requirements.txt", names(read("requirements.in")) | names(read("desktop/requirements.in")))
        app, desk = entries(read("requirements.txt")), entries(read("desktop/requirements.txt"))
        pins = lambda lines: {ln.split(" ")[0] for ln in lines if not ln.startswith(" ")}
        for name in set(app) & set(desk):
            self.assertLessEqual(pins(desk[name]), pins(app[name]), name)

    def test_the_lock_covers_every_system(self):
        lock = read("requirements.txt")
        self.assertIn("sys_platform == 'win32'", lock)             # e.g. colorama, pywin32
        self.assertIn("python_full_version < '3.11'", lock)         # Python 3.10 gets versions that still run on it
        self.assertIn("uvloop==", lock)                             # Mac and Linux only

    def test_every_install_checks_the_checksums(self):
        for name in ("run.sh", "run.bat", "Dockerfile", ".github/workflows/ci.yml", ".github/workflows/desktop.yml"):
            installs = [ln for ln in read(name).splitlines() if "pip install" in ln and "requirements" in ln
                        and not ln.lstrip().startswith(("#", "rem", "echo"))]
            self.assertTrue(installs, name)
            for ln in installs:
                self.assertIn("--require-hashes", ln, f"{name}: {ln.strip()}")
                self.assertNotIn(".in", ln.split("-r", 1)[1], name)


class WorkflowsTest(unittest.TestCase):
    def test_actions_are_named_by_their_commit(self):
        seen = 0
        for wf in WORKFLOWS:
            for ln in wf.read_text(encoding="utf-8").splitlines():
                m = re.match(r"\s*-?\s*uses:\s*(\S+)", ln)
                if m:
                    seen += 1
                    self.assertRegex(m.group(1), r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$", f"{wf.name}: {ln.strip()}")
                    self.assertRegex(ln, r"# v\d+", f"{wf.name}: say which version the commit is")
        self.assertGreaterEqual(seen, 5)

    def test_jobs_get_no_more_rights_than_they_need(self):
        import yaml
        for wf in WORKFLOWS:
            doc = yaml.safe_load(wf.read_text(encoding="utf-8"))
            top = doc.get("permissions")
            self.assertIsNotNone(top, f"{wf.name}: no permissions set")
            self.assertIn(top, ({}, {"contents": "read"}), wf.name)
            for job, spec in doc["jobs"].items():
                extra = spec.get("permissions")
                if extra:
                    # only the job that attaches the finished files to a release may write
                    self.assertEqual((wf.name, job, extra), ("desktop.yml", "publish", {"contents": "write"}))
                    self.assertNotIn("pip install", str(spec))
                    self.assertNotIn("checkout", str(spec))

    def test_the_tests_run_on_every_push_and_pull_request(self):
        import yaml
        doc = yaml.safe_load(read(".github/workflows/ci.yml"))
        self.assertLessEqual({"push", "pull_request"}, set(doc[True]))      # yaml reads "on" as True
        self.assertNotIn("pull_request_target", doc[True])
        matrix = doc["jobs"]["tests"]["strategy"]["matrix"]
        self.assertEqual(matrix["python"], ["3.10", "3.11", "3.12", "3.13"])
        self.assertEqual({i["os"].split("-")[0] for i in matrix["include"]}, {"macos", "windows"})
        self.assertNotIn("secrets.", read(".github/workflows/ci.yml"))

    def test_downloads_in_the_build_are_checked(self):
        wf = read(".github/workflows/desktop.yml")
        self.assertRegex(wf, r"PYTHON_PKG_SHA256: [0-9a-f]{64}")
        self.assertIn("shasum -a 256 -c", wf)
        self.assertLess(wf.index("shasum -a 256 -c"), wf.index("sudo installer -pkg"))
        self.assertIn("SHA256SUMS.txt", wf)                         # published with the release
        self.assertRegex(read("Dockerfile"), r"(?m)^FROM python:[\w.-]+@sha256:[0-9a-f]{64}$")

    def test_dependabot_watches_actions_packages_and_the_image(self):
        import yaml
        doc = yaml.safe_load(read(".github/dependabot.yml"))
        self.assertEqual({u["package-ecosystem"] for u in doc["updates"]}, {"github-actions", "pip", "docker"})


class ContainerTest(unittest.TestCase):
    def test_the_app_does_not_run_as_root(self):
        docker, entry = read("Dockerfile"), read("docker-entrypoint.sh")
        self.assertIn('ENTRYPOINT ["docker-entrypoint.sh"]', docker)
        self.assertIn("HEALTHCHECK", docker)
        self.assertIn("exec setpriv --reuid=", entry)
        compose = read("docker-compose.yml")
        self.assertIn("read_only: true", compose)
        self.assertIn("no-new-privileges:true", compose)

    def test_the_entrypoint_runs_the_command_when_not_root(self):
        import os
        import shutil
        import subprocess
        if os.name != "posix" or not shutil.which("sh") or os.getuid() == 0:
            self.skipTest("needs sh and an ordinary user")
        run = subprocess.run(["sh", str(ROOT / "docker-entrypoint.sh"), "echo", "started"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((run.returncode, run.stdout.strip()), (0, "started"))


class LocalOnlyTest(unittest.TestCase):
    """Started the plain way, the app answers this computer only. Reaching it
    from other devices is something the user switches on (HOST=0.0.0.0, or
    the port line in docker-compose.yml), never the starting point."""

    def test_the_start_scripts_listen_on_this_computer_only(self):
        sh, bat = read("run.sh"), read("run.bat")
        self.assertIn('HOST="${HOST:-127.0.0.1}"', sh)
        self.assertIn('--host "$HOST" --port "$PORT"', sh)
        self.assertIn("--host 127.0.0.1 --port 8000", bat)
        self.assertNotIn("0.0.0.0", bat)

    def test_a_port_that_is_not_a_number_is_refused_before_anything_starts(self):
        sh = read("run.sh")
        check = sh.index("*[!0-9]*) echo \"PORT must be a number")
        self.assertLess(sh.index('PORT="${PORT:-8000}"'), check)
        for later in (".venv", "$((PORT", "git "):
            self.assertLess(check, sh.index(later), later)

    def test_docker_publishes_the_port_on_this_computer_only(self):
        ports = [ln.split("#")[0].strip() for ln in read("docker-compose.yml").splitlines()
                 if re.match(r"\s*-\s*\"?[\d.:]+:\d+\"?", ln)]
        self.assertEqual(ports, ['- "127.0.0.1:8000:8000"'])

    def test_the_app_download_listens_on_this_computer_only(self):
        app = read("desktop/fiop_app.py")
        self.assertIn('HOST = "127.0.0.1"', app)
        self.assertIn("uvicorn.Config(\n                app, host=HOST, port=self.port", app)
        self.assertNotIn("0.0.0.0", app)


class NoticesTest(unittest.TestCase):
    """Other projects' licences travel with their files. Before, the Inter
    font was shipped without the licence text its licence asks for."""

    def test_the_vendored_files_come_with_their_licence_texts(self):
        vendor = ROOT / "frontend" / "vendor"
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", (vendor / "LICENSE-inter.txt").read_text(encoding="utf-8"))
        self.assertIn("The Inter Project Authors", (vendor / "LICENSE-inter.txt").read_text(encoding="utf-8"))
        chart = (vendor / "LICENSE-chartjs.txt").read_text(encoding="utf-8")
        self.assertIn("The MIT License", chart)
        self.assertIn("Chart.js Contributors", chart)
        notes = (vendor / "LICENSES.md").read_text(encoding="utf-8")
        self.assertIn("LICENSE-inter.txt", notes)
        self.assertIn("LICENSE-chartjs.txt", notes)
        version = re.search(r"Chart\.js v([\d.]+)", (vendor / "chart.umd.min.js").read_text(encoding="utf-8")[:200]).group(1)
        self.assertIn(f"Chart.js](https://www.chartjs.org) {version}", notes)
        self.assertIn(f'("Chart.js", "{version}"', read("desktop/notices.py"))

    def test_every_pinned_package_of_the_app_is_in_the_notices(self):
        notices = read("THIRD_PARTY_NOTICES.md").lower().replace("_", "-")
        missing = [name for name, lines in entries(read("desktop/requirements.txt")).items()
                   if f"| [{name}](" not in notices.replace(".", "-") and f"| [{name}](" not in notices
                   and "emscripten" not in lines[0] and name not in ("setuptools",)]
        self.assertEqual(missing, [], "run desktop/notices.py again (MAINTAINING.md)")

    def test_the_app_download_carries_the_full_texts(self):
        self.assertIn("THIRD_PARTY_NOTICES.txt", read("desktop/fiop.spec"))
        self.assertIn("notices.py", read("desktop/build.py"))


if __name__ == "__main__":
    unittest.main()
