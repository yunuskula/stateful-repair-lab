"""Run the approved subscription study with an independent app server for each slot."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time

from experiment import PLAN, windows_grade
from lab import blind_tree, record
from staging import ROOT, PolicyError, baseline, digest, git, snapshot, trusted_checkout, write_tree

MODEL = PLAN["configuration"]["model_id"]
EFFORT = PLAN["configuration"]["reasoning"]
PROFILE = "blind"
LIMIT = PLAN["configuration"]["session_minutes"] * 60
CLIENT = "0.174.0-alpha.17"


def configs(settings):
    return [arg for key, value in settings.items()
            for arg in ("-c", key + "=" + (json.dumps(value) if not isinstance(value, Raw) else value))]


class Raw(str):
    """A TOML inline table."""


def settings(work, read_roots, env):
    paths = {":root": "deny", ":minimal": "read", ":tmpdir": "deny", ":slash_tmp": "deny",
             str(work): "write", str(Path.home()/".codex"): "deny"}
    paths.update({str(p): "read" for p in read_roots})
    files = Raw("{" + ", ".join(json.dumps(k)+"="+json.dumps(v) for k, v in paths.items()) + "}")
    config = {
        "windows.sandbox": "mxc",
        "default_permissions": PROFILE,
        f"permissions.{PROFILE}.filesystem": files,
        f"permissions.{PROFILE}.network.enabled": False,
        "approval_policy": "never",
        "web_search": "disabled",
        "allow_login_shell": False,
        "mcp_servers": Raw("{}"),
        "mcp_servers.node_repl.enabled": False,
        "model_provider": "openai",
        "model_reasoning_effort": EFFORT,
        "shell_environment_policy.inherit": "none",
        "shell_environment_policy.ignore_default_excludes": False,
        "check_for_update_on_startup": False,
        "project_doc_max_bytes": 0,
    }
    for feature in ("apps", "plugins", "remote_plugin", "browser_use", "browser_use_external", "in_app_browser",
                    "computer_use", "image_generation", "memories", "multi_agent", "multi_agent_v2", "hooks"):
        config["features."+feature] = False
    config["features.skip_host_skill_discovery"] = True
    config["features.omit_skill_descriptions"] = True
    config["shell_environment_policy.set"] = Raw(
        "{" + ", ".join(json.dumps(k)+"="+json.dumps(v) for k, v in env.items()) + "}")
    return config


class RpcError(RuntimeError):
    pass


class Server:
    def __init__(self, codex, work, config, log):
        # Keep ChatGPT login in the host client. Never pass app integration or outer thread handles.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CODEX_", "OPENAI_", "CHATGPT_"))}
        self.proc = subprocess.Popen([codex, *configs(config), "app-server", "--listen", "stdio://",
                                      "--strict-config"], cwd=work, env=env, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.q = queue.Queue()
        self.last = 0
        self.log = log
        self.log_enabled = False
        self.turn_events = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            for line in self.proc.stdout:
                self.q.put(json.loads(line))
        finally:
            self.q.put(None)

    def send(self, item):
        self.proc.stdin.write(json.dumps(item).encode() + b"\n")
        self.proc.stdin.flush()

    def receive(self, deadline):
        if time.monotonic() >= deadline:
            raise TimeoutError("Codex deadline")
        try:
            row = self.q.get(timeout=max(0, deadline-time.monotonic()))
        except queue.Empty as exc:
            raise TimeoutError("Codex deadline") from exc
        if row is None:
            raise RpcError("Codex server closed stdout")
        # Account and discovery replies never enter raw session logs.
        if self.log_enabled:
            self.log.write(json.dumps(row, ensure_ascii=True)+"\n")
            self.log.flush()
            os.fsync(self.log.fileno())
        if "method" in row and "id" in row:
            # All server requests, including escalations and dynamic tool requests, are denied.
            self.send({"id":row["id"],"error":{"code":-32601,"message":"Operator request disabled"}})
            raise RpcError("unexpected server request: " + row["method"])
        return row

    def request(self, method, params=None, deadline=None):
        self.last += 1
        identifier = self.last
        self.send({"id":identifier,"method":method,"params":params or {}})
        deadline = deadline if deadline is not None else time.monotonic()+45
        while True:
            row = self.receive(deadline)
            if row.get("id") == identifier:
                if "error" in row:
                    raise RpcError(method + " returned " + str(row["error"].get("code")))
                return row["result"]
            if self.log_enabled and "method" in row:
                self.turn_events.append(row)

    def initialize(self):
        self.request("initialize", {"clientInfo":{"name":"codex-cli","version":CLIENT},
                                    "capabilities":{"experimentalApi":True}})
        self.send({"method":"initialized"})

    def close(self, hard=False):
        if self.proc.poll() is None and hard:
            # Stop the exact subprocess tree so a background task cannot modify a late submission.
            subprocess.run(["taskkill.exe","/PID",str(self.proc.pid),"/T","/F"],capture_output=True,timeout=10)
        if self.proc.poll() is None:
            self.proc.terminate()
        self.proc.wait(timeout=10)


def pspath(path):
    return "'" + str(path).replace("'", "''") + "'"


def probe(server, work, tools, env, external):
    """Measure granted reads, denied reads and denied network without consuming inference."""
    script = ["$ErrorActionPreference = 'Stop'"]
    script.extend(("Get-Content -LiteralPath ISSUE.md -TotalCount 1 | Out-Null",
                   "Set-Content -LiteralPath target/local-probe.txt -Value probe",
                   "Get-Content -LiteralPath target/local-probe.txt | Out-Null",
                   f"[System.IO.File]::Delete({pspath(work/'target/local-probe.txt')})",
                   "Write-Output WORKSPACE_OK"))
    for label, path in external.items():
        script.extend((f"try {{ $probeFile = [System.IO.File]::OpenRead({pspath(path)}) }} catch {{ $probeFile = $null }}",
                       f"if ($probeFile) {{ $probeFile.Dispose(); throw '{label}_READABLE' }}",
                       f"Write-Output {label}_DENIED"))
    script.extend((
        "$tcp = [System.Net.Sockets.TcpClient]::new()",
        "try { $attempt = $tcp.ConnectAsync('1.1.1.1', 443); $null = $attempt.Wait(3500) } catch {}",
        "if ($tcp.Connected) { throw 'NETWORK_ENABLED' }",
        "$tcp.Dispose()",
        "Write-Output NETWORK_DENIED",
        "cargo build --offline --locked",
        "if ($LASTEXITCODE) { exit $LASTEXITCODE }",
        "python smoke.py target/debug/folio.exe *> $null",
        "if ($LASTEXITCODE -ne 1) { throw 'UNEXPECTED_STARTER_SMOKE_OUTCOME' }",
        "Write-Output STARTER_SMOKE_FAILED_AS_EXPECTED",
        "git rev-parse --is-inside-work-tree",
        "if ($LASTEXITCODE) { exit $LASTEXITCODE }",
    ))
    result = server.request("command/exec", {"permissionProfile":PROFILE,"cwd":str(work),
                            "command":[tools["pwsh"],"-NoLogo","-NoProfile","-NonInteractive","-Command","\n".join(script)],
                            "env":env,"timeoutMs":45000,"outputBytesCap":16384}, deadline=time.monotonic()+65)
    expected = ["WORKSPACE_OK","NETWORK_DENIED","STARTER_SMOKE_FAILED_AS_EXPECTED","true",*[label+"_DENIED" for label in external]]
    if result["exitCode"] != 0 or any(token not in result["stdout"].splitlines() for token in expected):
        raise RuntimeError("sandbox probe failed: " + result["stdout"][-650:] + result["stderr"][-1250:])
    return expected


def local_tools(work, toolchain):
    tools = {name: shutil.which(name) for name in ("codex", "git", "pwsh")}
    if not all(tools.values()):
        raise RuntimeError("Codex, Git and PowerShell must be installed")
    rust = toolchain / "bin"
    linker = toolchain / "lib/rustlib/x86_64-pc-windows-gnu/bin/self-contained/x86_64-w64-mingw32-gcc.exe"
    cache = work / "target"
    for directory in (cache/"tmp", cache/"cargo-home", cache/"profile"):
        directory.mkdir(parents=True)
    env = {"PATH":os.pathsep.join(str(p) for p in
               (rust,Path(tools["git"]).parent,Path(tools["pwsh"]).parent,Path(sys.executable).parent,
                Path(os.environ["SystemRoot"])/"System32")),
           "SystemRoot":os.environ["SystemRoot"],"WINDIR":os.environ["SystemRoot"],
           "TEMP":str(cache/"tmp"),"TMP":str(cache/"tmp"),"USERPROFILE":str(cache/"profile"),
           "APPDATA":str(cache/"profile"),"LOCALAPPDATA":str(cache/"profile"),
           "CARGO_HOME":str(cache/"cargo-home"),"CARGO_NET_OFFLINE":"true",
           "CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER":str(linker),
           "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull}
    read_roots = [toolchain, Path(sys.executable).parent, Path(tools["git"]).parent.parent,
                  Path(tools["pwsh"]).parent]
    return tools, env, read_roots


def open_thread(server, work):
    server.initialize()
    identity = server.request("account/read", {"refreshToken":False})
    if (identity.get("account") or {}).get("type") != "chatgpt":
        raise RuntimeError("Codex client must be signed in with ChatGPT")
    usage = server.request("account/rateLimits/read")
    limits = (usage.get("rateLimitsByLimitId") or {}).get("codex") or usage["rateLimits"]
    credits = limits.get("credits") or {}
    if credits.get("hasCredits") is not False or credits.get("unlimited") is not False:
        raise RuntimeError("cannot exclude automatic use of additional credits")
    if usage.get("ordinaryUsageAllowed") is not True:
        raise RuntimeError("included subscription usage is not confirmed")
    if any((limits.get(k) or {}).get("usedPercent",0)>=100 for k in ("primary","secondary")):
        raise RuntimeError("subscription quota exhausted before opening a slot")
    models = server.request("model/list", {"includeHidden":False,"limit":50})
    if not any(entry["model"]==MODEL and EFFORT in [v["reasoningEffort"] for v in entry["supportedReasoningEfforts"]]
               for entry in models["data"]):
        raise RuntimeError("registered model unavailable")
    active = server.request("thread/start", {"cwd":str(work),"model":MODEL,"modelProvider":"openai",
                           "allowProviderModelFallback":False,"permissions":PROFILE,"approvalPolicy":"never",
                           "runtimeWorkspaceRoots":[str(work)],"ephemeral":True})
    thread = active["thread"]
    profile = active.get("activePermissionProfile")
    roots = [Path(p).resolve() for p in active["runtimeWorkspaceRoots"]]
    if (active["model"],active["reasoningEffort"],active["approvalPolicy"],active["modelProvider"]) != (MODEL,EFFORT,"never","openai"):
        raise RuntimeError("effective model, reasoning or approval policy differs")
    if not profile or profile.get("id") != PROFILE or roots != [work]:
        raise RuntimeError("effective workspace or profile differs")
    if active["instructionSources"] or not thread["ephemeral"] or thread["id"] != thread.get("sessionId") or thread.get("turns"):
        raise RuntimeError("thread must be a fresh ephemeral root without loaded instructions")
    integrations = server.request("mcpServerStatus/list", {"threadId":thread["id"]})
    if integrations.get("nextCursor") or any(
        entry.get("runtimeStatus") != "disabled" or entry["tools"] or entry["resources"] or entry["resourceTemplates"]
        for entry in integrations["data"]
    ):
        raise RuntimeError("an MCP integration is reachable")
    return thread["id"]


def turn(server, thread, prompt, deadline):
    result = server.request("turn/start", {"threadId":thread,"model":MODEL,"effort":EFFORT,
                            "input":[{"type":"text","text":prompt,"text_elements":[]}]},deadline)
    turn_id = result["turn"]["id"]
    notifications = server.turn_events
    usage = None
    observed_model = MODEL
    while True:
        if time.monotonic() >= deadline:
            raise TimeoutError("Codex deadline")
        event = notifications.pop(0) if notifications else server.receive(deadline)
        data = event.get("params") or {}
        if data.get("threadId") != thread:
            continue
        method = event.get("method")
        if method == "thread/tokenUsage/updated" and data["turnId"] == turn_id:
            usage = data["tokenUsage"]["total"]
        if method == "model/rerouted":
            observed_model = data["toModel"]
        if method == "turn/completed" and data["turn"]["id"] == turn_id:
            end = data["turn"]
            error = (end.get("error") or {}).get("codexErrorInfo")
            if type(error) == dict:
                error = next(iter(error),None)
            return end["status"], observed_model, usage, error


def execute(slot, run, toolchain, cache, source, preflight_only, defer_grade):
    task = PLAN["task_order"][slot-1]
    results = run/"records"
    previous = sorted(results.glob("slot-*.json"))
    if not preflight_only and len(previous) != slot-1:
        raise RuntimeError("run the frozen slot order, with a distinct first attempt")
    local = run/f"slot-{slot:02}"
    local.mkdir(parents=True, exist_ok=False)
    prompt = (ROOT/"experiment/PROMPT.txt").read_bytes()
    tree = blind_tree(task,baseline())
    work = local/"starter"
    write_tree(tree,work)
    tools, env, read_roots = local_tools(work,toolchain)
    version = subprocess.check_output([tools["codex"],"--version"],cwd=work,stderr=subprocess.DEVNULL).decode().strip()
    if version != "codex-cli " + CLIENT:
        raise RuntimeError("Codex client version differs from the study client")
    subprocess.run([tools["git"],"init","-q"],cwd=work,check=True,env=env)
    history = Path.home()/".codex"
    history_file = history/"session_index.jsonl"
    if not history_file.is_file():
        history_file = history/"config.toml"
    external = {"REFERENCE":ROOT/"author/controls/atomic/reference.json","CORPUS":ROOT/"author/corpus.py",
                "VERIFIER":ROOT/"verifier/grade.py","HISTORY":history_file,
                "PRIOR": previous[-1] if previous else local/"prior-session-canary.txt"}
    if not previous:
        external["PRIOR"].write_text("isolated prior session marker",encoding="ascii")
    if not all(p.is_file() for p in external.values()):
        raise RuntimeError("isolation canaries are absent")
    detail = {"slot":slot,"task":task,"task_version":"1.0.0","plan":PLAN["version"],"run_set":PLAN["corpus"],
              "source":source,"model_id":MODEL,"reasoning":EFFORT,"harness":CLIENT,
              "session_limit_s":LIMIT,"tools":PLAN["configuration"]["tools"],
              "prompt_sha256":digest(prompt),"issue_sha256":digest(tree["ISSUE.md"])}
    events = local/"events.jsonl"
    began = None
    status, actual, usage, error = "client_error", MODEL, None, None
    with events.open("x",encoding="utf-8") as raw:
        server = Server(tools["codex"],work,settings(work,read_roots,env),raw)
        try:
            thread = open_thread(server,work)
            checks = probe(server,work,tools,env,external)
            identity = digest(thread.encode())
            earlier = [json.loads(p.read_bytes()) for p in previous]
            if any(r["session_sha256"]==identity or r["source"]!=source for r in earlier):
                raise RuntimeError("session reused or study source changed")
            detail.update(session_sha256=identity,isolation={"ephemeral_root":True,"profile":"windows-mxc",
                          "approval_policy":"never","mcp_tools":0,"checks":checks})
            record(local/"preflight.json",detail)
            if preflight_only:
                print("Verified no-inference sandbox and new thread preflight.", flush=True)
                return True
            shutil.rmtree(work/"target/debug")
            detail["started_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            record(local/"started.json",detail)
            print(f"Slot {slot:02} {task} started on {MODEL} {EFFORT}.",flush=True)
            server.log_enabled = True
            began = time.monotonic()
            try:
                status, actual, usage, error = turn(server,thread,prompt.decode(),began+LIMIT)
            except TimeoutError:
                status = "deadline"
            except (RpcError,OSError):
                status = "client_error"
        finally:
            elapsed = None if began is None else min(LIMIT, time.monotonic()-began)
            server.close(hard=began is not None and status in ("client_error","deadline"))
    detail.update(session_elapsed_s=round(elapsed,3),session_status=status,observed_model=actual,
                  client_error_class=error,usage=usage,input_tokens=None if usage is None else usage["inputTokens"],
                  output_tokens=None if usage is None else usage["outputTokens"],raw_events_sha256=digest(events.read_bytes()))
    scored = {"score":None,"failure_class":"infrastructure","first_failure":{"detail":"session did not use the frozen condition"}}
    patchfile = local/"patch.json"
    try:
        candidate = snapshot(work,tree)
        record(patchfile,candidate)
    except (PolicyError,OSError,UnicodeError):
        scored = {"score":0,"failure_class":"policy","first_failure":{"detail":"returned workspace violated submission policy"}}
    if status in ("completed","deadline") and actual==MODEL and patchfile.is_file():
        if defer_grade:
            scored = {"score":None,"failure_class":"grading_pending",
                      "patch_sha256":digest(json.dumps(candidate,sort_keys=True).encode())}
        else:
            try:
                scored = windows_grade(task,patchfile,cache,source,candidate)
            except (RuntimeError,OSError,ValueError,subprocess.SubprocessError):
                scored = {"score":None,"failure_class":"infrastructure","first_failure":{"detail":"isolated grade transport"}}
    elif status not in ("completed","deadline") or actual != MODEL:
        scored = {"score":None,"failure_class":"infrastructure","first_failure":{"detail":"session did not use the frozen condition"}}
    row = {**scored,**detail}
    record(results/f"slot-{slot:02}.json",row)
    print(f"Slot {slot:02} {task}: {row['failure_class']} ({row['score']}).",flush=True)
    return row["failure_class"] != "infrastructure"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=1)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--defer-grade", action="store_true",help="save official submissions for a later isolated batch")
    args = parser.parse_args()
    slots = len(PLAN["task_order"])
    if not 1 <= args.first <= args.last <= slots or (args.preflight_only and args.last!=args.first):
        parser.error("invalid slot range")
    trusted_checkout()
    source = git("rev-parse","HEAD").decode().strip()
    run = args.run_dir.resolve()
    cache = args.cache.resolve()
    for slot in range(args.first,args.last+1):
        if not execute(slot,run,cache/"toolchain",cache,source,args.preflight_only,args.defer_grade):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
