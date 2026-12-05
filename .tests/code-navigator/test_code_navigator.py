"""Tests for modules/shell/localbin/files/home/.local/bin/code-navigator with fake glab/gh/fzf.

Run: python3 -m unittest discover -s .tests/code-navigator -v   (from the repo root)
"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

HERE = os.path.dirname(os.path.abspath(__file__))
CN = os.path.join(HERE, "..", "..", "modules", "shell", "localbin", "files", "home", ".local", "bin",
                  "code-navigator")

FAKE_GLAB = """\
import json, os, sys
pages = json.load(open(os.environ["FAKE_GITLAB"]))
if pages == "fail":
    sys.exit("401 Unauthorized")
args = sys.argv[2:]
include = "--include" in args
path = [a for a in args if a != "--include"][0]
page = int(path.rsplit("page=", 1)[1])
if include:
    print("HTTP/2.0 200 OK\\r\\nX-Total-Pages: %d\\r\\n\\r" % len(pages))
print(json.dumps([{"path_with_namespace": p} for p in pages[page - 1]]))
"""
FAKE_GH = """\
import os
print(open(os.environ["FAKE_GITHUB"]).read(), end="")
"""
# Picks the first candidate whose display contains $FAKE_PICK; no $FAKE_PICK = Esc.
FAKE_FZF = """\
import os, sys
want = os.environ.get("FAKE_PICK")
for line in sys.stdin:
    if want and want in line.rstrip("\\n").split("\\t")[3]:
        print(line, end="")
        sys.exit(0)
sys.exit(130)
"""


def load_module():
    sys.dont_write_bytecode = True  # the script has no .py suffix; keep __pycache__ out of the module
    loader = SourceFileLoader("code_navigator", CN)
    mod = module_from_spec(spec_from_loader("code_navigator", loader))
    loader.exec_module(mod)
    return mod


def git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class CodeNavigatorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.home = os.path.join(self.tmp, "home")
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.home)
        os.makedirs(self.bin)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        self.env.update(HOME=self.home, GIT_TERMINAL_PROMPT="0")
        for name, body in (("glab", FAKE_GLAB), ("gh", FAKE_GH), ("fzf", FAKE_FZF)):
            path = os.path.join(self.bin, name)
            with open(path, "w") as f:
                f.write(f"#!{sys.executable}\n{body}")
            os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
            self.env[f"CODE_NAVIGATOR_{name.upper()}"] = path
        self.set_remote(gitlab=[["g/a", "g/b"]], github="me/x\nme/y\n")
        self.cache = os.path.join(self.home, ".cache", "code-navigator")

    def set_remote(self, gitlab, github):
        with open(os.path.join(self.tmp, "gitlab.json"), "w") as f:
            json.dump(gitlab, f)
        with open(os.path.join(self.tmp, "github.txt"), "w") as f:
            f.write(github)
        self.env.update(FAKE_GITLAB=os.path.join(self.tmp, "gitlab.json"),
                        FAKE_GITHUB=os.path.join(self.tmp, "github.txt"))

    def repo(self, rel, origin):
        path = os.path.join(self.home, rel)
        os.makedirs(path)
        git("init", "-q", path)
        git("remote", "add", "origin", origin, cwd=path)
        return path

    def run_cn(self, *argv, **env):
        return subprocess.run([sys.executable, CN, *argv], capture_output=True, text=True,
                              env=dict(self.env, **env), cwd=self.home, timeout=60)

    def listing(self):
        proc = self.run_cn("--list")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [line.split("\t") for line in proc.stdout.splitlines()]

    def test_normalize_remote(self):
        norm = load_module().normalize_remote
        self.assertEqual(norm("https://oauth2:tok@GitLab.com/G/P.git"), "gitlab.com/g/p")
        self.assertEqual(norm("git@github.com:Me/Repo.git"), "github.com/me/repo")
        self.assertEqual(norm("https://github.com/me/repo/"), "github.com/me/repo")
        self.assertIsNone(norm("/srv/git/repo"))

    def test_refresh_pages_and_lists_only_uncloned_remotes(self):
        self.set_remote(gitlab=[["g/s/a"], ["g/s/b"]], github="me/x\nme/y\n")
        self.repo("gitlab-src/g/s/a", "https://gitlab.com/g/s/a.git")
        # Cloned elsewhere under another name: dedup goes by origin, not by path.
        self.repo("dev/old-name", "git@github.com:Me/X.git")
        self.repo("dotfiles", "https://github.com/me/dotfiles")
        self.assertEqual(self.run_cn("--refresh").returncode, 0)

        rows = self.listing()
        local = [r[3] for r in rows if r[0] == "L"]
        remote = {r[1]: r[2] for r in rows if r[0] == "R"}
        self.assertEqual(sorted(local), ["● ~/dev/old-name", "● ~/dotfiles", "● ~/gitlab-src/g/s/a"])
        self.assertEqual(remote, {
            "gitlab.com/g/s/b": os.path.join(self.home, "gitlab-src", "g", "s", "b"),
            "github.com/me/y": os.path.join(self.home, "github-src", "me", "y"),
        })

    def test_default_view_lists_only_groups_with_a_clone(self):
        self.set_remote(gitlab=[["acme/rd/new", "acme/rd/sub/deep", "acme/sales/crm", "acme/rd/x-deletion_scheduled-9"]],
                        github="me/y\n")
        self.repo("gitlab-src/acme/rd/svc", "https://gitlab.com/acme/rd/svc.git")
        self.run_cn("--refresh")
        remote = lambda *a: sorted(r[1] for r in (l.split("\t") for l in self.run_cn("--list", *a).stdout.splitlines())
                                   if r[0] == "R")
        self.assertEqual(remote(), ["github.com/me/y", "gitlab.com/acme/rd/new", "gitlab.com/acme/rd/sub/deep"])
        self.assertEqual(remote("--all"),
                         ["github.com/me/y", "gitlab.com/acme/rd/new", "gitlab.com/acme/rd/sub/deep",
                          "gitlab.com/acme/sales/crm"])

    def test_without_any_clone_every_project_is_listed(self):
        self.run_cn("--refresh")
        self.assertEqual(sorted(r[1] for r in self.listing() if r[0] == "R"),
                         ["github.com/me/x", "github.com/me/y", "gitlab.com/g/a", "gitlab.com/g/b"])

    def test_failed_refresh_keeps_the_previous_cache(self):
        self.run_cn("--refresh")
        self.set_remote(gitlab="fail", github="me/x\n")
        proc = self.run_cn("--refresh")
        self.assertIn("gitlab.com refresh failed", proc.stderr)
        with open(os.path.join(self.cache, "gitlab.com.txt")) as f:
            self.assertEqual(f.read(), "g/a\ng/b\n")

    def test_frequent_repos_come_first(self):
        self.repo("gitlab-src/g/a", "https://gitlab.com/g/a.git")
        b = self.repo("gitlab-src/g/b", "https://gitlab.com/g/b.git")
        os.makedirs(os.path.join(self.home, ".local", "state", "code-navigator"))
        with open(os.path.join(self.home, ".local", "state", "code-navigator", "history.tsv"), "w") as f:
            f.write(f"{int(time.time())}\t{b}\n")
        self.assertEqual([r[3] for r in self.listing()][:2], ["● ~/gitlab-src/g/b", "● ~/gitlab-src/g/a"])

    def test_picking_a_remote_clones_it_and_prints_only_its_path(self):
        bare = os.path.join(self.tmp, "remotes", "g", "b.git")
        os.makedirs(bare)
        git("init", "-q", "--bare", bare)
        self.run_cn("--refresh")
        proc = self.run_cn(
            "--strict", FAKE_PICK="gitlab-src/g/b",
            GIT_CONFIG_COUNT="1",
            GIT_CONFIG_KEY_0=f"url.file://{self.tmp}/remotes/.insteadOf", GIT_CONFIG_VALUE_0="https://gitlab.com/",
        )
        target = os.path.join(self.home, "gitlab-src", "g", "b")
        self.assertEqual((proc.returncode, proc.stdout), (0, target + "\n"), proc.stderr)
        self.assertTrue(os.path.isdir(os.path.join(target, ".git")))
        self.assertEqual([r[0] for r in self.listing() if r[2] == target], ["L"])

    def test_failed_clone_leaves_nothing_behind(self):
        self.run_cn("--refresh")
        proc = self.run_cn("--strict", FAKE_PICK="gitlab-src/g/b",
                           GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.file://{self.tmp}/none/.insteadOf",
                           GIT_CONFIG_VALUE_0="https://gitlab.com/")
        self.assertEqual((proc.returncode, proc.stdout), (2, ""))
        self.assertEqual(os.listdir(os.path.join(self.home, "gitlab-src", "g")), [])

    def test_cancel_prints_cwd_unless_strict(self):
        self.assertEqual(self.run_cn().stdout, self.home + "\n")
        strict = self.run_cn("--strict")
        self.assertEqual((strict.returncode, strict.stdout), (1, ""))


if __name__ == "__main__":
    unittest.main()
