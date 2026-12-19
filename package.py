#!/usr/bin/env python3
"""Build the Project Blenz download and the landing page site.

Run: python package.py
Output (next to this file):
  dist/site/index.html                 the landing page
  dist/site/favicon.svg                the browser tab icon
  dist/site/project-blenz.zip          the installer download
  dist/claude-app/<skill>.skill        one file per skill for the Claude app's skill upload
"""
import hashlib
import os
import shutil
import stat
import zipfile
from datetime import date
from pathlib import Path

SKILLS = [
    "project-blenz",
    "blenz-game-baseline",
    "blenz-game-ui",
    "blenz-game-audio",
    "blenz-game-assets",
    "blenz-game-playtesting",
    "blenz-game-performance",
    "blenz-game-narrative",
    "blenz-game-release",
    "blenz-game-devlog",
    "blenz-project-management",
]
HERE = Path(__file__).resolve().parent
SRC = HERE / "skills"
DIST = HERE / "dist"
SKIP_NAMES = {"__pycache__", "MARKETING.md"}  # build leftovers and the owner's sales copy


def skill_files(skill):
    root = SRC / skill
    if not (root / "SKILL.md").is_file():
        raise SystemExit("missing skill: %s" % root)
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if f.is_file() and not SKIP_NAMES & set(rel.parts) and f.suffix != ".pyc":
            yield f, rel


def add(z, path, arcname, executable=False):
    info = zipfile.ZipInfo(arcname, date_time=(*date.today().timetuple()[:3], 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    mode = 0o755 if executable else 0o644
    info.external_attr = (stat.S_IFREG | mode) << 16
    data = path.read_bytes() if isinstance(path, Path) else path.encode("utf-8")
    z.writestr(info, data)


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "site").mkdir(parents=True)
    (DIST / "claude-app").mkdir()
    version = os.environ.get("BLENZ_VERSION") or date.today().isoformat()

    # One .skill file per skill: a zip with the skill folder at its root.
    for skill in SKILLS:
        with zipfile.ZipFile(DIST / "claude-app" / (skill + ".skill"), "w") as z:
            for f, rel in skill_files(skill):
                add(z, f, "%s/%s" % (skill, rel.as_posix()))

    # The installer download.
    top = "project-blenz"
    with zipfile.ZipFile(DIST / "site" / (top + ".zip"), "w") as z:
        for name in ("install.cmd", "install.ps1", "README.txt"):
            add(z, HERE / "installer" / name, "%s/%s" % (top, name))
        for f in sorted((HERE / "installer" / "snippets").glob("*.md")):
            add(z, f, "%s/snippets/%s" % (top, f.name))
        add(z, HERE / "installer" / "install.sh", "%s/install.sh" % top, executable=True)
        add(z, "Project Blenz, built %s\n" % version, "%s/VERSION.txt" % top)
        for skill in SKILLS:
            for f, rel in skill_files(skill):
                add(z, f, "%s/skills/%s/%s" % (top, skill, rel.as_posix()))
        for skill in SKILLS:
            add(z, DIST / "claude-app" / (skill + ".skill"), "%s/claude-app/%s.skill" % (top, skill))

    scripts = SRC / "project-blenz" / "scripts"
    shutil.copyfile(scripts / "landing.html", DIST / "site" / "index.html")
    shutil.copyfile(scripts / "favicon.svg", DIST / "site" / "favicon.svg")
    if (scripts / "pages").is_dir():
        shutil.copytree(scripts / "pages", DIST / "site" / "pages")

    # Check the result: every skill has its SKILL.md, nothing private or stray slipped in.
    with zipfile.ZipFile(DIST / "site" / (top + ".zip")) as z:
        names = z.namelist()
        assert f"{top}/skills/project-blenz/scripts/favicon.svg" in names
    for skill in SKILLS:
        assert "%s/skills/%s/SKILL.md" % (top, skill) in names, skill
        assert "%s/snippets/%s.md" % (top, skill) in names, skill
    assert not [n for n in names if "__pycache__" in n or n.endswith("MARKETING.md")]
    size = (DIST / "site" / (top + ".zip")).stat().st_size
    digest = hashlib.sha256((DIST / "site" / (top + ".zip")).read_bytes()).hexdigest()
    (DIST / "site" / (top + ".zip.sha256")).write_text("%s  %s.zip\n" % (digest, top))
    print("Built %s: %d files, %d KB" % (DIST / "site" / (top + ".zip"), len(names), size // 1024))
    print("Site folder to upload: %s" % (DIST / "site"))


if __name__ == "__main__":
    main()
