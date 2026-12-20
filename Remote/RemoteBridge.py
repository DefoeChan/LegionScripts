# ============================================================================
# Remote/RemoteBridge.py -- read-only remote bridge for the TazUO Legion API
# ----------------------------------------------------------------------------
# Runs as its own Legion script inside a TazUO client (can run alongside
# Automation.py). It listens on 127.0.0.1 and speaks newline-delimited JSON,
# so external tools (e.g. TazUO-MCP/mcp_server.py) can inspect the game:
# status, skills, journal, nearby mobs, running scripts, the autobot log tail.
#
# Wire protocol (one JSON object per line, request -> response):
#   request : {"id": <int>, "cmd": "<name>", ...params}
#   response: {"id": <int>, "ok": true, "data": ...}
#           or: {"id": <int>, "ok": false, "error": "<message>"}
#
# Commands: ping, status, skills, journal, mobs, scripts, window, log
# All read-only. Unknown commands are rejected.
#
# While running, the bridge refreshes a registry file next to itself:
#   Remote/registry/bridge_<pid>_<character>.json
# (pid + character + port + title + position + timestamp). External tools
# discover clients by scanning that folder for fresh entries (<30 s old).
# The file is removed when the script stops; stale files (client crash) are
# filtered out by freshness on the reader side.
#
# Start it from the Script Manager (or a hotkey) like any other script, or
# let Automation.py auto-start it. It never blocks the game: the loop polls
# sockets non-blockingly and yields via API.Pause() every tick.
# ============================================================================
import socket
import select
import json
import time
import os
import traceback

# NOTE: the line below must stay EXACTLY 'import API' (no trailing comment):
# the TazUO engine strips that exact line before running the script and injects
# the real game API object. Kept only for IDE autocomplete.
import API

BRIDGE_VERSION = "1.0"
BASE_PORT = 7810          # first port tried; each client takes the next free one
PORT_SCAN = 80            # try BASE_PORT .. BASE_PORT+PORT_SCAN-1
REG_INTERVAL = 2.0        # seconds between registry-file refreshes
POLL_PAUSE = 0.02         # API.Pause() per loop tick (keeps the client responsive)
MAX_CONNS = 4             # concurrent bridge connections
MAX_LINE = 65536          # cap on a single request line (bytes)

REG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registry")
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Logs")

FACET_NAMES = {0: "Felucca", 1: "Trammel", 2: "Ilshenar", 3: "Malas",
               4: "Tokuno", 5: "TerMur"}

# Canonical skill name -> aliases the client may know it under.
SKILL_ALIASES = [
    ("Blacksmithing", ["Blacksmith", "Blacksmithy"]),
    ("Tailoring", ["Tailoring"]),
    ("Mining", ["Mining"]),
    ("Lumberjacking", ["Lumberjacking"]),
    ("Fishing", ["Fishing"]),
    ("Animal Taming", ["Animal Taming"]),
    ("Animal Lore", ["Animal Lore"]),
    ("Veterinary", ["Veterinary"]),
    ("Magery", ["Magery"]),
    ("Meditation", ["Meditation"]),
    ("Resisting Spells", ["Resisting Spells"]),
    ("Evaluating Intelligence", ["Eval Intel", "Evaluating Intelligence"]),
    ("Archery", ["Archery"]),
    ("Swordsmanship", ["Swordsmanship"]),
    ("Fencing", ["Fencing"]),
    ("Mace Fighting", ["Mace Fighting"]),
    ("Parrying", ["Parry", "Parrying"]),
    ("Tactics", ["Tactics"]),
    ("Hiding", ["Hiding"]),
    ("Stealing", ["Stealing"]),
    ("Seeking", ["Seeking"]),
    ("Inspite", ["Inspite"]),
    ("Chivalry", ["Chivalry"]),
    ("Bushido", ["Bushido"]),
    ("Ninjitsu", ["Ninjitsu"]),
    ("Necromancy", ["Necromancy"]),
    ("Discordance", ["Discordance"]),
    ("Peacemaking", ["Peacemaking"]),
    ("Spirit Speak", ["Spirit Speak"]),
    ("Mysticism", ["Mysticism"]),
    ("Spellweaving", ["Spellweaving"]),
    ("Musicianship", ["Musicianship"]),
    ("Inscription", ["Inscription"]),
    ("Tinkering", ["Tinkering"]),
    ("Carpentry", ["Carpentry"]),
    ("Bowcraft", ["Bowcraft", "Bowyer"]),
    ("Fletching", ["Fletching"]),
    ("Cooking", ["Cooking", "Cook"]),
    ("Camping", ["Camping"]),
    ("Provisioning", ["Provisioning"]),
    ("Tracking", ["Tracking"]),
    ("Detecting Hidden", ["Detecting Hidden"]),
    ("Evocation", ["Evocation"]),
]

_start_ts = 0.0
_port = 0
_serv = None
_reg_file = ""
_last_reg = 0.0


# ---------------------------------------------------------------- helpers ----
def _char_name():
    try:
        p = getattr(API, "Player", None)
        if p is not None:
            return str(getattr(p, "Name", "") or "")
    except Exception:
        pass
    return ""


def _safe_char():
    c = _char_name()
    safe = "".join(ch for ch in c if ch.isalnum() or ch in "-_")[:32]
    return safe or ("pid%d" % os.getpid())


def _get_skill(name):
    """Return (value, lock) for a skill name, or (0.0, None) when unknown.

    lock: Skill.Lock sheet state (0 = Up, 1 = Down, 2 = Locked) when available.
    """
    for alias in name[1]:
        try:
            sk = API.GetSkill(alias)
        except Exception:
            sk = None
        if sk is not None:
            try:
                val = float(getattr(sk, "Value", 0.0) or 0.0)
            except Exception:
                val = 0.0
            lock = getattr(sk, "Lock", None)
            return val, lock
    return 0.0, None


def _skills_snapshot():
    out = {}
    for entry in SKILL_ALIASES:
        val, lock = _get_skill(entry)
        out[entry[0]] = {"value": val, "lock": lock}
    return out


def _player_snapshot():
    p = getattr(API, "Player", None)
    if p is None:
        return {"present": False}
    d = {"present": True}
    for attr in ("Name", "X", "Y", "Z", "Hits", "HitsMax", "Mana", "ManaMax",
                 "Stamina", "StaminaMax", "Weight", "WeightMax", "Gold",
                 "InWarMode", "IsDead", "IsPoisoned", "IsParalyzed"):
        try:
            d[attr] = getattr(p, attr, None)
        except Exception:
            d[attr] = None
    try:
        d["map"] = API.GetMap()
        d["facet"] = FACET_NAMES.get(d["map"], str(d["map"]))
    except Exception:
        pass
    return d


def _journal_snapshot(seconds, limit, matching):
    secs = float(seconds) if seconds else 60.0
    if secs > 3600.0:
        secs = 3600.0
    entries = API.GetJournalEntries(secs, matching or "")
    out = []
    n = int(limit) if limit else 50
    for e in (entries or [])[-n:]:
        try:
            t = getattr(e, "Time", None)
            ts = t.strftime("%H:%M:%S") if t is not None else ""
        except Exception:
            ts = ""
        out.append({
            "time": ts,
            "text": str(getattr(e, "Text", "") or ""),
            "hue": getattr(e, "Hue", None),
            "name": str(getattr(e, "Name", "") or ""),
        })
    return out


def _mobs_snapshot(distance, limit):
    dist = int(distance) if distance else 12
    if dist > 30:
        dist = 30
    mobs = API.GetAllMobiles(distance=dist, sortby="Distance") or []
    out = []
    n = int(limit) if limit else 40
    for m in mobs[:n]:
        try:
            noto = str(getattr(m, "Notoriety", "") or "")
        except Exception:
            noto = ""
        out.append({
            "serial": getattr(m, "Serial", None),
            "name": str(getattr(m, "Name", "") or "?"),
            "x": getattr(m, "X", None),
            "y": getattr(m, "Y", None),
            "z": getattr(m, "Z", None),
            "dist": getattr(m, "Distance", None),
            "hits": getattr(m, "Hits", None),
            "hits_max": getattr(m, "HitsMax", None),
            "dead": bool(getattr(m, "IsDead", False)),
            "poisoned": bool(getattr(m, "IsPoisoned", False)),
            "notoriety": noto,
        })
    return out


def _scripts_snapshot():
    try:
        return list(API.ListRunningScripts() or [])
    except Exception:
        return []


def _window_snapshot():
    d = {}
    try:
        d["title"] = API.GetWindowTitle()
    except Exception:
        d["title"] = ""
    try:
        vp = API.GetViewportBounds()
        d["viewport"] = {"x": vp.X, "y": vp.Y, "width": vp.Width, "height": vp.Height}
    except Exception:
        pass
    return d


def _log_snapshot(lines):
    """Tail of this character's autobot log (what Automation.py is doing)."""
    try:
        if not os.path.isdir(LOG_DIR):
            return {"file": None, "lines": []}
        day = time.strftime("%Y%m%d")
        fn = "autobot_%s_%s.log" % (_safe_char(), day)
        path = os.path.join(LOG_DIR, fn)
        if not os.path.isfile(path):
            # Fall back to the most recent autobot log for this character.
            cands = [f for f in os.listdir(LOG_DIR)
                     if f.startswith("autobot_%s_" % _safe_char()) and f.endswith(".log")]
            if not cands:
                return {"file": None, "lines": []}
            cands.sort(key=lambda f: os.path.getmtime(os.path.join(LOG_DIR, f)))
            fn = cands[-1]
            path = os.path.join(LOG_DIR, fn)
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.readlines()
        n = int(lines) if lines else 40
        return {"file": fn, "lines": [ln.rstrip("\n") for ln in content[-n:]]}
    except Exception:
        return {"file": None, "lines": []}


# ------------------------------------------------------------- commands -----
def cmd_ping(params):
    return {"pong": True, "uptime": round(time.time() - _start_ts, 1),
            "version": BRIDGE_VERSION}


def cmd_status(params):
    return {
        "character": _char_name(),
        "pid": os.getpid(),
        "port": _port,
        "player": _player_snapshot(),
        "skills": _skills_snapshot(),
        "scripts": _scripts_snapshot(),
        "window": _window_snapshot(),
    }


def cmd_skills(params):
    return _skills_snapshot()


def cmd_journal(params):
    return _journal_snapshot(params.get("seconds"), params.get("limit"),
                            params.get("matching"))


def cmd_mobs(params):
    return _mobs_snapshot(params.get("distance"), params.get("limit"))


def cmd_scripts(params):
    return _scripts_snapshot()


def cmd_window(params):
    return _window_snapshot()


def cmd_log(params):
    return _log_snapshot(params.get("lines"))


COMMANDS = {
    "ping": cmd_ping,
    "status": cmd_status,
    "skills": cmd_skills,
    "journal": cmd_journal,
    "mobs": cmd_mobs,
    "scripts": cmd_scripts,
    "window": cmd_window,
    "log": cmd_log,
}


def handle_request(req):
    rid = req.get("id")
    cmd = req.get("cmd")
    handler = COMMANDS.get(cmd)
    if handler is None:
        return {"id": rid, "ok": False,
                "error": "unknown command: %r (have: %s)" % (cmd, ", ".join(sorted(COMMANDS)))}
    try:
        data = handler(req if isinstance(req, dict) else {})
        return {"id": rid, "ok": True, "data": data}
    except Exception as e:
        return {"id": rid, "ok": False, "error": "%s: %s" % (type(e).__name__, e),
                "trace": traceback.format_exc()}


# ------------------------------------------------------------ networking ----
def _bind_listener():
    last_err = None
    for port in range(BASE_PORT, BASE_PORT + PORT_SCAN):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", port))
            s.listen(MAX_CONNS + 2)
            s.setblocking(False)
            return s, port
        except Exception as e:
            last_err = e
            try:
                s.close()
            except Exception:
                pass
    raise RuntimeError("no free port in %d..%d (%s)" %
                       (BASE_PORT, BASE_PORT + PORT_SCAN - 1, last_err))


def _registry_path():
    return os.path.join(REG_DIR, "bridge_%d_%s.json" % (os.getpid(), _safe_char()))


def _write_registry():
    rec = {
        "character": _char_name(),
        "pid": os.getpid(),
        "port": _port,
        "title": "",
        "map": None,
        "x": None, "y": None, "z": None,
        "version": BRIDGE_VERSION,
        "started": _start_ts,
        "ts": time.time(),
    }
    try:
        rec["title"] = API.GetWindowTitle() or ""
    except Exception:
        pass
    try:
        p = getattr(API, "Player", None)
        if p is not None:
            rec["map"] = API.GetMap()
            rec["x"], rec["y"], rec["z"] = p.X, p.Y, p.Z
    except Exception:
        pass
    try:
        if not os.path.isdir(REG_DIR):
            os.makedirs(REG_DIR)
        with open(_reg_file, "w", encoding="utf-8") as f:
            json.dump(rec, f)
    except Exception:
        pass


def _drain(conn, buffers):
    """Read whatever is available on conn; return list of complete request dicts."""
    reqs = []
    try:
        chunk = conn.recv(65536)
    except Exception:
        chunk = None
    if chunk is None or chunk == b"":
        return None  # closed
    buf = buffers.get(conn)
    if buf is None:
        buf = bytearray()
        buffers[conn] = buf
    buf.extend(chunk)
    if len(buf) > MAX_LINE:
        del buf[:]
        return reqs  # oversize: drop, keep connection
    while b"\n" in buf:
        line, _, rest = buf.partition(b"\n")
        del buf[:len(line) + 1]
        buf.extend(rest)
        line = line.strip()
        if not line:
            continue
        try:
            reqs.append(json.loads(line.decode("utf-8", "replace")))
        except Exception:
            reqs.append({"id": None, "cmd": None, "_bad": True})
    return reqs


def _send(conn, obj):
    try:
        conn.sendall((json.dumps(obj) + "\n").encode("utf-8"))
        return True
    except Exception:
        return False


def main():
    global _start_ts, _port, _serv, _reg_file, _last_reg
    _start_ts = time.time()
    _serv, _port = _bind_listener()
    _reg_file = _registry_path()
    _write_registry()
    _last_reg = time.time()

    buffers = {}
    conns = []
    serv = _serv
    try:
        while not API.StopRequested:
            # Accept new connections (non-blocking).
            try:
                ready = select.select([serv] + list(conns), [], [], 0)[0]
            except Exception:
                ready = [serv]
            if serv in ready:
                try:
                    c, _addr = serv.accept()
                    c.setblocking(False)
                    c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    conns.append(c)
                    buffers[c] = bytearray()
                except Exception:
                    pass
            # Serve readable connections.
            for c in [x for x in ready if x is not serv]:
                reqs = _drain(c, buffers)
                if reqs is None:
                    try:
                        c.close()
                    except Exception:
                        pass
                    if c in conns:
                        conns.remove(c)
                    buffers.pop(c, None)
                    continue
                for req in reqs:
                    if req.get("_bad"):
                        _send(c, {"id": req.get("id"), "ok": False,
                                  "error": "malformed JSON"})
                        continue
                    resp = handle_request(req)
                    if not _send(c, resp):
                        break
            # Refresh the registry file periodically.
            now = time.time()
            if now - _last_reg >= REG_INTERVAL:
                _write_registry()
                _last_reg = now
            API.Pause(POLL_PAUSE)
    finally:
        for c in conns:
            try:
                c.close()
            except Exception:
                pass
        try:
            serv.close()
        except Exception:
            pass
        try:
            if _reg_file and os.path.isfile(_reg_file):
                os.remove(_reg_file)
        except Exception:
            pass


# TazUO execs the script without setting __name__ to "__main__",
# so main() MUST be called at top level.
main()