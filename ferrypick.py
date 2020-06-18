#!/usr/bin/python3
import os.path
import re
import subprocess
import sys
import urllib.request

COMMIT_RE = re.compile(r"^https://src\.fedoraproject\.org/\S+/([^/\s]+)/c/([0-9a-f]+)")
PR_RE = re.compile(r"^https://src\.fedoraproject\.org/\S+/([^/\s]+)/pull-request/\d+")
# filename without extension: 'python3.6'
FILENAME_RE = r'[a-zA-Z0-9_.]+'
SUFFIXES = "spec", "rpmlintrc"
# This is what git does: "a" in "a/python37.spec"
PREFIXES = ("a", "b")
# Always assume UTF-8
ENCODING = "utf-8"


def parse_link(link):
    """
    For a given pagure link, return package name and the patch link.
    Raise ValueError if not recognized.
    """
    for regex in COMMIT_RE, PR_RE:
        if match := regex.match(link):
            return match.group(1), match.group(0) + ".patch"
    raise ValueError("Unrecognized link")


def rename(content, original_name, current_name):
    """
    On a given bytes line, naïvely replace original package name with current package name.
    Works on pkgname.spec and pkgname.rpmlintrc only (as defined in SUFFIXES).
    """
    if original_name is not None and original_name == current_name:
        return content

    def replace(regs):
        prefix = regs.group('prefix')
        suffix = regs.group('suffix')
        return f"{prefix}/{current_name}.{suffix}"

    if original_name is not None:
        name = re.escape(original_name)
    else:
        name = FILENAME_RE
    original = (r"(?P<prefix>%s)/%s\.(?P<suffix>%s)"
                % ('|'.join(PREFIXES),
                   name,
                   '|'.join(SUFFIXES)))
    content = re.sub(original, replace, content)
    return content


def download(link):
    print(f"Downloading {link}")
    with urllib.request.urlopen(link) as response:
        conte = response.read()
    content = content.decode(ENCODING)
    return content


def stdout(cmd):
    return subprocess.check_output(cmd, shell=True, text=True).rstrip()


def execute(cmd):
    proc = subprocess.run(cmd, shell=True, text=True)
    return proc.returncode


def main():
    # TODO?: Add more sophisticated argument parsing
    if len(sys.argv) < 2:
        for arg in ("COMMIT", "PR_LINK", "FILENAME"):
            print(f"Usage: {sys.argv[0]} {arg} [CURRENT_PKGNAME]")
        sys.exit(1)

    link = sys.argv[1]
    try:
        current_name = sys.argv[2]
    except IndexError:
        current_name = stdout("git rev-parse --show-toplevel")
        current_name = os.path.basename(current_name)

    if os.path.exists(link):
        with open(link, encoding=ENCODING) as fp:
            content = fp.read()
        original_name = None
    else:
        original_name, patch_link = parse_link(link)
        content = download(patch_link)

    content = rename(content, original_name, current_name)

    filename = 'ferrypick.patch'
    with open(filename, 'w', encoding=ENCODING) as  fp:
        fp.write(content)
        fp.flush()

    cmd = f"git am --reject {filename}"
    print(f"$ {cmd}")
    exitcode = execute(cmd)
    if exitcode:
        print()
        print(f"{cmd} failed with exit code {exitcode}")
        print(f"Patch stored as: {filename}")
        sys.exit(exitcode)

    os.unlink(filename)


if __name__ == "__main__":
    main()
