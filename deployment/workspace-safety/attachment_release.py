"""Build the pinned, non-executable transport bundle. Verify a staged copy by independent digest."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parent
SCRIPTS = ("run_scope.py", "attachment_scope.py", "attachment_smoke.py", "attachment_pair.py",
           "attachment_checks.py", "test_attachment_checks.py", "test_run_scope.py", "test_attachment_scope.py")
CONFIG = ("binding.json", "test-pair.json")
EXTRA = ("public_evidence.py", "test_public_evidence.py", "audio_evidence.py", "test_audio_evidence.py")


def build(site=None, evidence=None):
    """No live identities in the default bundle. Site is supplied only by the host maintainer."""
    files = {name: (ROOT / name).read_bytes() for name in SCRIPTS}
    for name in CONFIG:
        obj = json.loads((site / ("attachment-"+name)).read_bytes()) if site else {}
        files[name] = json.dumps(obj, sort_keys=True).encode()
    if evidence is not None:
        if not site or site.resolve().is_relative_to(evidence.resolve()):
            raise ValueError("independent site binding required")
        cfg = json.loads((site / "evidence.json").read_bytes())
        if (cfg["schema"] != 1 or set(cfg["files"]) != set(EXTRA)
                or cfg["project"] != json.loads(files["test-pair.json"])["project"]
                or not isinstance(cfg["profile"], str) or not cfg["profile"]
                or type(cfg["items"]) is not int or cfg["items"] <= 0):
            raise ValueError("invalid evidence binding")
        for name in EXTRA:
            path = evidence.resolve(strict=True) / name
            raw = path.read_bytes()
            if path.resolve() != path.absolute() or hashlib.sha256(raw).hexdigest() != cfg["files"][name]:
                raise ValueError("unverified evidence module")
            files[name] = raw
        files["evidence.json"] = json.dumps(cfg,sort_keys=True).encode()
    return json.dumps({k: base64.b64encode(v).decode() for k, v in files.items()}, sort_keys=True).encode()


def stage(data, expected, root):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("wrong release digest")
    blobs = json.loads(data)
    if set(blobs) not in (set(SCRIPTS + CONFIG), set(SCRIPTS + CONFIG + EXTRA + ("evidence.json",))):
        raise ValueError("unexpected files")
    files = {k: base64.b64decode(v,validate=True) for k,v in blobs.items()}
    folder = root / ("attachment-" + expected[:16])
    for d in (root.parent,root):
        if (not d.is_absolute() or d.resolve(strict=True)!=d
                or getattr(d.lstat(),"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("unsafe installation root")
    if not folder.exists():
        folder.mkdir()  # Inherit the reviewed integration directory's program read access.
        for name, raw in files.items():
            with (folder/name).open("xb") as f:
                f.write(raw)
    if folder.resolve(strict=True) != folder or set(x.name for x in folder.iterdir()) != set(files):
        raise ValueError("unexpected release folder")
    for name, raw in files.items():
        f=folder/name
        if (f.is_symlink() or f.stat().st_nlink != 1 or not f.is_file() or
                getattr(f.lstat(),"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or
                f.read_bytes() != raw):
            raise ValueError("release file mismatch")
    return folder


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle",type=Path)
    parser.add_argument("--site", type=Path)
    parser.add_argument("--evidence-dir", type=Path)
    parser.add_argument("--stage",metavar="EXPECTED_SHA256")
    args=parser.parse_args()
    if args.stage is None:
        raw=build(args.site, args.evidence_dir)
        with args.bundle.open("xb") as f:
            f.write(raw)
        print(hashlib.sha256(raw).hexdigest())
    else:
        print(stage(args.bundle.read_bytes(),args.stage,Path.home()/".multica/integrations"))
