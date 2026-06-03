# tools/file_cache.py
"""文件路径缓存：记住用户找过的文件和软件路径，下次优先命中"""
import json
import os
import sys
import time

_cache = None
if getattr(sys, 'frozen', False):
    _cache_path = os.path.join(os.path.dirname(sys.executable), "file_cache.json")
else:
    _cache_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "file_cache.json")


def _load():
    global _cache
    if _cache is None:
        try:
            with open(_cache_path, "r", encoding="utf-8") as f:
                _cache = json.load(f)
        except Exception:
            _cache = {"files": {}, "software": {}}
    return _cache


def _save():
    global _cache
    if _cache is None:
        return
    try:
        with open(_cache_path, "w", encoding="utf-8") as f:
            json.dump(_cache, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def lookup_file(filename: str) -> str | None:
    """查找缓存的文件路径，验证文件仍存在"""
    c = _load()
    key = filename.lower()
    if key in c["files"]:
        entry = c["files"][key]
        path = entry["path"]
        if os.path.exists(path):
            entry["count"] = entry.get("count", 0) + 1
            entry["last_hit"] = time.time()
            _save()
            return path
        else:
            del c["files"][key]
            _save()
    return None


def cache_file(filename: str, filepath: str):
    """缓存文件路径"""
    c = _load()
    c["files"][filename.lower()] = {
        "path": filepath,
        "count": 1,
        "first_seen": time.time(),
        "last_hit": time.time(),
    }
    # 最多保留 500 条
    if len(c["files"]) > 500:
        sorted_items = sorted(c["files"].items(), key=lambda x: x[1].get("count", 0))
        c["files"] = dict(sorted_items[-400:])
    _save()


def lookup_software(name: str) -> str | None:
    """查找缓存的软件路径"""
    c = _load()
    key = name.lower()
    if key in c["software"]:
        path = c["software"][key]
        if os.path.exists(path):
            return path
        else:
            del c["software"][key]
            _save()
    return None


def cache_software(name: str, exe_path: str):
    """缓存软件路径"""
    c = _load()
    c["software"][name.lower()] = exe_path
    _save()