#!/usr/bin/env python3
r"""video_chain.py — ChainDagLaw 製作鏈依賴圖執行器（261123 i241）。

使用者回饋。
根因：手寫單線 chain_*.sh 把重活（TTS／ASR／渲染）的排隊與執行時間轉嫁給所有不相依的輕步驟（示範片 A輕活空等 ≈49 分）。

鏈檔格式（一行一步，`#` 註解；樣板＝videos-contract/references/chain.template.chain）：
  @cd  DIR                 工作目錄（可用 $VAR）
  @env KEY=VALUE           匯出變數（依序展開，後行可引用前行）
  name | kind | needs | command
    kind  light            輕步驟：依賴滿足即跑，永不排隊、永不包 resgate
          heavy            重步驟：腳本已內建 resgate 租約（render.py／mix.py／asr_check.py／tts…），執行器不再加外層閘
          heavy:CLS[:MEM]  重步驟但指令沒有內建租約 → 執行器以 resgate_client.lease(CLS, mem=MEM) 包住（子行程帶 RESGATE_TICKET 直通）
          尾加 ?            soft：失敗只記錄，下游照跑（lint、驗收報告類）
    needs - ｜ a,b         前置步驟名；只寫真依賴（品質驗收分支只掛在交付步驟上）
    command                交給 bash -c 執行；stdout+stderr → {log}/{name}.log

執行：
  video_chain.py run  CHAIN [--log DIR] [--resume] [--light-jobs 4] [--heavy-jobs 4] [--note-sec 600]
  （起跑前自動跑 chain_sweep 清斷電半成品；--no-sweep 略過）
  video_chain.py plan CHAIN                依賴波次與輕重分類（不執行）
PID 取法（PidCaptureLaw 261123）：禁止 `setsid video_chain.py … & echo $!`——`$!` 抓到的是 setsid 包裝程序（或其 fork 前的殼），
  不是執行器本體，之後 kill／存活檢查會對錯程序。正解：加 `--pidfile P`，執行器啟動即把自己的 os.getpid() 寫進 P（結束時移除）：
    setsid python3 video_chain.py run X.chain --pidfile $LOG/chain.pid > X.log 2>&1 &   # 之後 kill -0 "$(cat $LOG/chain.pid)"
  只能自己啟動的程序才可依此 PID 管理；別人的程序一律不碰。
事件列（stdout，一行一事件）：CHAIN_START／STEP_START／STEP_DONE name rc 秒／STEP_SKIP name（上游失敗）／
  CHAIN_HEAVY_ONLY（只剩重活在跑或排隊 → 委派端轉做無依賴他項，QueueNoIdleLaw）／CHAIN_DONE ok= fail= skip=
exit：0 全部非 soft 步成功｜1 有步驟失敗或被略過｜2 鏈檔錯（格式、未知依賴、循環）｜78 @cd 屬已公開片（PublishedFreezeLaw，不跑）
狀態：{log}/state.json（--resume 跳過上次 rc=0 的步驟）。
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path



class ChainError(ValueError):
    pass


@dataclass
class Step:
    name: str
    heavy: bool
    soft: bool
    needs: list[str]
    cmd: str
    gate_cls: str = ""
    gate_mem: str = ""
    line: int = 0
    extra: dict = field(default_factory=dict)

    @property
    def kind(self) -> str:
        return ("heavy" if self.heavy else "light") + ("?" if self.soft else "")

    def argv(self) -> list[str]:
        if self.gate_cls:
            return [sys.executable, str(Path(__file__).resolve()), "_lease", self.gate_cls, self.gate_mem, self.cmd]
        return ["bash", "-c", self.cmd]


def lease_run(cls: str, mem: str, cmd: str) -> int:
    """heavy:CLS 步：取全機租約後執行（resgate_client 為 self-management-contract SSOT 的逐字副本）。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from resgate_client import lease
    with lease(cls, mem=mem or None):
        return subprocess.call(["bash", "-c", cmd])


def parse(text: str, env: dict | None = None) -> tuple[list[Step], str | None, dict]:
    env = dict(os.environ if env is None else env)
    steps: list[Step] = []
    cwd = None
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("@env "):
            k, _, v = s[5:].strip().partition("=")
            if not k or not _:
                raise ChainError(f"L{i}: @env 需 KEY=VALUE")
            env[k.strip()] = _expand(v.strip(), env)
            continue
        if s.startswith("@cd "):
            cwd = _expand(s[4:].strip(), env)
            continue
        parts = [p.strip() for p in s.split("|", 3)]
        if len(parts) != 4 or not all(parts[:2]) or not parts[3]:
            raise ChainError(f"L{i}: 需 name | kind | needs | command")
        name, kind, needs, cmd = parts
        soft = kind.endswith("?")
        kind = kind.rstrip("?")
        head, *rest = kind.split(":")
        if head not in ("light", "heavy") or (head == "light" and rest):
            raise ChainError(f"L{i}: kind 只能是 light｜heavy｜heavy:CLS[:MEM]（可加 ?）：{parts[1]}")
        if any(x.name == name for x in steps):
            raise ChainError(f"L{i}: 步驟名重複 {name}")
        dep = [] if needs in ("-", "") else [n.strip() for n in needs.split(",") if n.strip()]
        steps.append(Step(name, head == "heavy", soft, dep, cmd, rest[0] if rest else "",
                          rest[1] if len(rest) > 1 else "", i))
    names = {x.name for x in steps}
    for x in steps:
        miss = [n for n in x.needs if n not in names]
        if miss:
            raise ChainError(f"L{x.line}: {x.name} 依賴未知步驟 {','.join(miss)}")
    waves(steps)  # 循環檢查
    return steps, cwd, env


def _expand(v: str, env: dict) -> str:
    old = os.environ.copy()
    try:
        os.environ.clear(); os.environ.update(env)
        return os.path.expanduser(os.path.expandvars(v))
    finally:
        os.environ.clear(); os.environ.update(old)


def waves(steps: list[Step]) -> list[list[Step]]:
    done: set[str] = set()
    left = list(steps)
    out = []
    while left:
        w = [x for x in left if all(n in done for n in x.needs)]
        if not w:
            raise ChainError("依賴循環：" + ",".join(x.name for x in left))
        out.append(w)
        done |= {x.name for x in w}
        left = [x for x in left if x.name not in done]
    return out


def _pdeathsig():
    """子程序在執行器被 SIGKILL 時也收到 SIGTERM（Linux prctl PR_SET_PDEATHSIG）；失敗略過。"""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)
    except Exception:  # noqa: BLE001
        pass


def reap(procs: dict, grace: float = 3.0) -> int:
    """OrphanReapLaw：整組收（每步自成 process group，含 bash／_lease／asr 等子孫）；先 SIGTERM，逾 grace 秒補 SIGKILL。回收組數。"""
    n = 0
    for p, _st, fh in list(procs.values()):
        if p.poll() is None:
            n += 1
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError, OSError):
                pass
    t = time.time()
    for p, _st, fh in list(procs.values()):
        try:
            p.wait(timeout=max(0.0, grace - (time.time() - t)))
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                pass
        try:
            fh.close()
        except OSError:
            pass
    procs.clear()
    return n


def run(steps: list[Step], cwd: str | None, env: dict, log: Path, resume=False,
        light_jobs=4, heavy_jobs=4, note_sec=600.0, poll=0.1, out=print) -> int:
    """執行並保證結束／被 SIGTERM／Ctrl-C 時整組收掉在跑的步驟（不留孤兒 asr 等子程序）。"""
    procs: dict[str, tuple[subprocess.Popen, float, object]] = {}
    def _term(*_):
        raise KeyboardInterrupt
    try:
        old = signal.signal(signal.SIGTERM, _term)
    except ValueError:   # 非主執行緒不能掛訊號處理器
        old = None
    try:
        return _run(steps, cwd, env, log, resume, light_jobs, heavy_jobs, note_sec, poll, out, procs)
    except KeyboardInterrupt:
        out(f"CHAIN_ABORT 收到終止訊號 → 整組收掉 {reap(procs)} 個執行中步驟")
        return 130
    finally:
        reap(procs)
        if old is not None:
            signal.signal(signal.SIGTERM, old)


def _run(steps, cwd, env, log, resume, light_jobs, heavy_jobs, note_sec, poll, out, procs) -> int:
    log.mkdir(parents=True, exist_ok=True)
    sf = log / "state.json"
    prev = json.loads(sf.read_text(encoding="utf-8")) if resume and sf.exists() else {}
    state: dict[str, dict] = {}
    status: dict[str, str] = {}   # pending｜running｜ok｜fail｜soft_fail｜skip
    for x in steps:
        if resume and prev.get(x.name, {}).get("rc") == 0:
            status[x.name] = "ok"; state[x.name] = prev[x.name]
            out(f"STEP_RESUME {x.name}")
        else:
            status[x.name] = "pending"
    t0 = time.time(); last_note = t0
    out(f"CHAIN_START {time.strftime('%T')} steps={len(steps)}")

    def save():
        sf.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    while True:
        for name, (p, st, fh) in list(procs.items()):
            rc = p.poll()
            if rc is None:
                continue
            fh.close(); del procs[name]
            x = next(s for s in steps if s.name == name)
            status[name] = "ok" if rc == 0 else ("soft_fail" if x.soft else "fail")
            state[name] = {"rc": rc, "start": st, "end": time.time(), "kind": x.kind}
            save()
            out(f"STEP_DONE {name} rc={rc} {time.time() - st:.1f}s")
        changed = True
        while changed:   # 上游失敗 → 下游略過（soft 失敗不擋）
            changed = False
            for x in steps:
                if status[x.name] == "pending" and any(status[n] in ("fail", "skip") for n in x.needs):
                    status[x.name] = "skip"; changed = True
                    out(f"STEP_SKIP {x.name}（上游失敗）")
        ready = [x for x in steps if status[x.name] == "pending"
                 and all(status[n] in ("ok", "soft_fail") for n in x.needs)]
        run_l = sum(1 for n in procs if not _get(steps, n).heavy)
        run_h = len(procs) - run_l
        for x in ready:   # 輕步驟先送，不被重活擋
            if x.heavy and run_h >= heavy_jobs or not x.heavy and run_l >= light_jobs:
                continue
            fh = open(log / f"{x.name}.log", "w", encoding="utf-8")
            procs[x.name] = (subprocess.Popen(x.argv(), cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT,
                                              start_new_session=True, preexec_fn=_pdeathsig),
                             time.time(), fh)
            status[x.name] = "running"
            run_h, run_l = (run_h + 1, run_l) if x.heavy else (run_h, run_l + 1)
            out(f"STEP_START {x.name} {x.kind}")
        if not procs and not any(v == "pending" for v in status.values()):
            break
        if procs and run_l == 0 and not any(status[x.name] == "pending" and not x.heavy for x in ready) \
                and time.time() - last_note >= note_sec:
            last_note = time.time()
            out(f"CHAIN_HEAVY_ONLY {','.join(procs)} → 只剩重活排隊／執行；委派端轉做無依賴他項（QueueNoIdleLaw）")
        time.sleep(poll)
    c = {k: sum(1 for v in status.values() if v == k) for k in ("ok", "fail", "soft_fail", "skip")}
    out(f"CHAIN_DONE {time.strftime('%T')} ok={c['ok']} fail={c['fail']} soft_fail={c['soft_fail']} "
        f"skip={c['skip']} {time.time() - t0:.1f}s")
    return 1 if c["fail"] or c["skip"] else 0


def _get(steps, name):
    return next(s for s in steps if s.name == name)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("chain", type=Path)
    r = sub.add_parser("run"); r.add_argument("chain", type=Path)
    r.add_argument("--log", type=Path); r.add_argument("--resume", action="store_true")
    r.add_argument("--light-jobs", type=int, default=4); r.add_argument("--heavy-jobs", type=int, default=4)
    r.add_argument("--note-sec", type=float, default=600.0)
    r.add_argument("--no-sweep", action="store_true", help="略過起跑前斷電半成品善後（預設會跑 chain_sweep）")
    r.add_argument("--pidfile", type=Path, help="啟動即寫入本執行器自身 PID（取代 `setsid … & echo $!`，後者抓到包裝程序）；結束時移除")
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["_lease"] and len(argv) == 4:
        return lease_run(*argv[1:])
    a = ap.parse_args(argv)
    try:
        steps, cwd, env = parse(a.chain.read_text(encoding="utf-8"))
    except ChainError as e:
        print(f"CHAIN_SPEC_ERROR {e}", file=sys.stderr)
        return 2
    if a.cmd == "plan":
        for i, w in enumerate(waves(steps), 1):
            print(f"wave {i}: " + "  ".join(f"{x.name}[{x.kind}{':' + x.gate_cls if x.gate_cls else ''}]" for x in w))
        return 0
    if cwd and "resources" in Path(cwd).resolve().parts:   # PublishedFreezeLaw（261126）：鏈的工作目錄屬已公開片 → 整條鏈不跑
        import publish_freeze as PF
        if PF.guard(str(Path(cwd).resolve()), "跑製作鏈（video_chain run）"):
            print("CHAIN_FROZEN %s" % cwd, flush=True)
            return PF.FROZEN_EXIT
    if cwd and not a.no_sweep:   # PowerLossLaw（261128）：接手／重啟第一步清斷電半成品（只刪壞檔與假 gen.done，完成檔不動），再跑鏈
        import chain_sweep
        for r_, why in chain_sweep.sweep(cwd) + chain_sweep.gen_check(cwd):
            print(f"SWEPT {r_} {why}", flush=True)
    log = a.log or Path(cwd or ".") / "work" / "chain"
    if a.pidfile:
        a.pidfile.parent.mkdir(parents=True, exist_ok=True)
        a.pidfile.write_text(str(os.getpid()), encoding="utf-8")
    try:
        return run(steps, cwd, env, log, a.resume, a.light_jobs, a.heavy_jobs, a.note_sec,
                   out=lambda m: print(m, flush=True))
    finally:
        if a.pidfile:
            try:
                if a.pidfile.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    a.pidfile.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
