"""Read a legally obtained local file. Keep the original and publish a checked PDF."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

def checksum(file):
    h = hashlib.sha256()
    with file.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.digest()


def xor_decode(chunk: bytes, key: bytes, offset: int) -> bytes:
    """Fast XOR decoding for KDH payloads using big-int arithmetic."""
    n = len(chunk)
    if not n:
        return b""
    klen = len(key)
    rot = offset % klen
    rotated = key[rot:] + key[:rot]
    mask = (rotated * (n // klen + 1))[:n]
    return (int.from_bytes(chunk, "big") ^ int.from_bytes(mask, "big")).to_bytes(n, "big")


def publish_exclusive(staged: Path, target: Path) -> None:
    """Publish staged PDF to target without ever overwriting an existing file.
    Prefers os.link for atomicity; falls back to exclusive-create ('xb') copy on
    filesystems that disallow hard links (e.g. exFAT/FAT32/OneDrive/network drives).
    """
    try:
        os.link(staged, target)
        return
    except FileExistsError:
        raise
    except OSError:
        pass
    try:
        with staged.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)
    except OSError as exc:
        raise OSError(f"无法无覆盖地发布成品：{exc}") from exc


def convert(source, target):
    from pypdf import PdfReader

    if source.resolve() == target.resolve() or (target.exists() and os.path.samefile(source, target)):
        return {"status": "conversion_failed", "error": "原件与成品是同一个文件。"}
    with source.open("rb") as f:
        prefix = f.read(8)
    if prefix.startswith(b"%PDF-"):
        fmt = "pdf"
    elif prefix.startswith(b"KDH "):
        fmt = "kdh"
    elif prefix.startswith((b"HN", b"CAJ", b"\xc8")):
        return {"status": "unsupported_format", "format": "hn" if prefix.startswith(b"HN") else "native_caj"}
    else:
        return {"status": "invalid_file", "error": "文件头不是支持的论文格式。"}
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".validate-", dir=str(target.parent)) as folder:
        staged = Path(folder) / "pdf"
        if fmt == "pdf":
            shutil.copyfile(source, staged)
        else:
            key = b"FZHMEI"
            with source.open("rb") as raw, staged.open("wb") as pdf:
                raw.seek(254)
                offset = 0
                carry = b""
                eof = 0
                marker = b"%%EOF"
                for chunk in iter(lambda: raw.read(1024 * 1024), b""):
                    decoded = xor_decode(chunk, key, offset)
                    block = carry + decoded
                    idx = block.rfind(marker)
                    if idx >= 0:
                        eof = offset - len(carry) + idx + len(marker)
                    carry = block[-(len(marker)-1):]
                    pdf.write(decoded)
                    offset += len(decoded)
                if not eof:
                    raise ValueError("KDH 解包后没有 PDF 结束标记。")
                pdf.truncate(eof)
        with staged.open("rb") as f:
            if f.read(5) != b"%PDF-":
                raise ValueError("转换结果缺少 PDF 文件头。")
            f.seek(max(0, staged.stat().st_size - 4096))
            if b"%%EOF" not in f.read():
                raise ValueError("转换结果缺少 PDF 结束标记。")
            f.seek(0)
            reader = PdfReader(f, strict=False)
            if reader.is_encrypted:
                raise ValueError("输出 PDF 加密，无法校验页数。")
            count = len(reader.pages)
            if not count:
                raise ValueError("输出 PDF 没有可读页面。")
        if target.exists():
            if not target.is_symlink() and target.is_file() and checksum(target) == checksum(staged):
                return {"status": "ok", "format": fmt, "pages": count}
            raise ValueError("成品路径已有不同文件，已保留两份来源，请另选输出目录。")
        publish_exclusive(staged, target)
    return {"status": "ok", "format": fmt, "pages": count}

def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: convert.py SOURCE TARGET")
    try:
        result = convert(Path(sys.argv[1]), Path(sys.argv[2]))
    except Exception as exc:
        result = {"status": "conversion_failed", "error": str(exc)}
    print(json.dumps(result, ensure_ascii=True))

if __name__ == "__main__":
    main()
