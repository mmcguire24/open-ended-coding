"""Fetch the ANES open-ended text files from the Hobbs & Green replication capsule.

Source: Harvard Dataverse doi:10.7910/DVN/FSK6NZ, datafile 10639044 (capsule zip, 12.9 GB, CC0 per its
data/LICENSE). The text is ANES's public open-ended release; the ANES terms of use also apply.
Only the few small files below are read, with HTTP range requests (curl), so the zip is never downloaded.
Also fetches the 2020 cumulative-file extract and the 2016-2020 panel id map (closed items; never committed).
Output: data/raw/anes_hg/ (gitignored). Usage: python analysis/fetch_anes_text.py
"""
import os, struct, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "anes_hg")
URL = "https://dataverse.harvard.edu/api/access/datafile/10639044"
WANT = ("data/LICENSE", "data/likes_dislikes_text_formatted_v2_with_08.csv", "data/mips_text_formatted_v2.csv",
        "data/anes_1984_to_2004_like_dislike_codes.R", "data/anes_1988_on_mip_codes.R",
        "data/anes_key_demographic_variables.RData", "data/anes_16to20_panel_ids.RData")
TAIL = 4 * 1024 * 1024


def _signed_url():
    return subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{redirect_url}", URL],
                          check=True, capture_output=True, text=True).stdout.strip()


def _range(url, a, b):
    r = subprocess.run(["curl", "-s", "--retry", "3", "-r", f"{a}-{b}", url], check=True, capture_output=True)
    return r.stdout


def _size(url):
    h = subprocess.run(["curl", "-s", "-r", "0-0", "-D", "-", "-o", "/dev/null", url],
                       check=True, capture_output=True, text=True).stdout
    return int([l for l in h.splitlines() if l.lower().startswith("content-range")][0].split("/")[1])


def central_directory(buf):
    """Entries (name, compressed size, uncompressed size, local header offset, method); zip64-aware."""
    out, i = [], 0
    while (i := buf.find(b"PK\x01\x02", i)) >= 0:
        method = struct.unpack("<H", buf[i + 10:i + 12])[0]
        csize, usize = struct.unpack("<II", buf[i + 20:i + 28])
        n, m = struct.unpack("<HH", buf[i + 28:i + 32])
        off = struct.unpack("<I", buf[i + 42:i + 46])[0]
        name = buf[i + 46:i + 46 + n].decode("utf-8", "replace")
        extra, j = buf[i + 46 + n:i + 46 + n + m], 0
        while j + 4 <= len(extra):
            hid, hl = struct.unpack("<HH", extra[j:j + 4])
            if hid == 1:
                vals, q = struct.unpack("<" + "Q" * (hl // 8), extra[j + 4:j + 4 + hl // 8 * 8]), 0
                if usize == 0xFFFFFFFF: usize, q = vals[q], q + 1
                if csize == 0xFFFFFFFF: csize, q = vals[q], q + 1
                if off == 0xFFFFFFFF: off = vals[q]
            j += 4 + hl
        out.append((name, csize, usize, off, method))
        i += 4
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    url = _signed_url()
    size = _size(url)
    entries = {e[0]: e for e in central_directory(_range(url, size - TAIL, size - 1))}
    for name in WANT:
        _, csize, usize, off, method = entries[name]
        if method != 0:
            sys.exit(f"{name}: compressed entries are not handled (method {method})")
        head = _range(url, off, off + 29)
        n, m = struct.unpack("<HH", head[26:30])
        data = _range(url, off + 30 + n + m, off + 30 + n + m + csize - 1)
        assert len(data) == usize, name
        open(os.path.join(OUT, os.path.basename(name)), "wb").write(data)
        print(f"{name}: {usize} bytes")


if __name__ == "__main__":
    main()
