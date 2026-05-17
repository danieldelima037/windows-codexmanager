#!/usr/bin/env python3
"""
codex-manager — Gerenciador de múltiplas contas do Codex CLI
Uso:
  codex-manager              → dashboard com uso de todas as contas
  codex-manager add <nome>   → salva conta atual
  codex-manager switch <n>   → troca conta ativa (reinicie o Codex depois)
"""

import json, sys, shutil, base64, urllib.request, urllib.error, ssl, os
from pathlib import Path
from datetime import datetime, timezone

if sys.platform == "win32":
    os.system("")

CODEX_DIR    = Path.home() / ".codex"
ACCOUNTS_DIR = Path.home() / ".codex-accounts"
AUTH_FILE    = CODEX_DIR / "auth.json"
USAGE_URL    = "https://chatgpt.com/backend-api/wham/usage"

R="\033[0m"; BOLD="\033[1m"; DIM="\033[2m"
GREEN="\033[92m"; YELLOW="\033[93m"; RED="\033[91m"; CYAN="\033[96m"

# ── JWT ──────────────────────────────────────────────────────────────────────
def decode_jwt(token):
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(part))
    except:
        return {}

def email_from_auth(auth):
    try:
        return decode_jwt(auth["tokens"]["id_token"]).get("email", "?")
    except:
        return "?"

def plan_from_auth(auth):
    try:
        oai = decode_jwt(auth["tokens"]["id_token"]).get("https://api.openai.com/auth", {})
        return oai.get("chatgpt_plan_type", "?")
    except:
        return "?"

def sub_until(auth):
    try:
        oai = decode_jwt(auth["tokens"]["id_token"]).get("https://api.openai.com/auth", {})
        return oai.get("chatgpt_subscription_active_until", "")
    except:
        return ""

def fmt_sub_until(raw):
    if not raw: return ""
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone()
        dias = (dt.date() - datetime.now(timezone.utc).astimezone().date()).days
        data_fmt = dt.strftime("%d/%m/%Y")
        return f"até: {data_fmt} {CYAN}({dias} dias restantes){R}"
    except:
        return f"até: {raw[:10]}"

# ── API ──────────────────────────────────────────────────────────────────────
def fetch_usage(auth):
    token = auth.get("tokens", {}).get("access_token", "")
    if not token:
        return None
    try:
        ctx = ssl.create_default_context()
        req = urllib.request.Request(
            USAGE_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
            }
        )
        with urllib.request.urlopen(req, context=ctx, timeout=8) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 401: return {"_error": "token_expired"}
        if e.code == 403: return {"_error": "cloudflare_block"}
        return {"_error": f"http_{e.code}"}
    except Exception as e:
        return {"_error": str(e)[:60]}

# ── render ───────────────────────────────────────────────────────────────────
def bar(pct, width=18):
    filled = int(width * pct / 100)
    b = "█" * filled + "░" * (width - filled)
    color = GREEN if pct > 60 else YELLOW if pct > 25 else RED
    return f"{color}[{b}]{R} {int(pct)}%"

def fmt_reset(ts):
    if not ts: return "?"
    try:
        dt = datetime.fromtimestamp(float(ts), tz=timezone.utc).astimezone()
        now = datetime.now(timezone.utc).astimezone()
        if dt.date() == now.date():
            return dt.strftime("%H:%M hoje")
        return dt.strftime("%H:%M %d/%m")
    except:
        pass
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone()
        now = datetime.now(timezone.utc).astimezone()
        if dt.date() == now.date():
            return dt.strftime("%H:%M hoje")
        return dt.strftime("%H:%M %d/%m")
    except:
        return str(ts)[:16]

def render_limits(d):
    lines = []
    err = d.get("_error") if d else "sem_dados"

    if err == "token_expired":
        lines.append(f"  {YELLOW}⚠ Token expirado — relogue com: codex login{R}")
        return lines
    if err == "cloudflare_block":
        lines.append(f"  {YELLOW}⚠ Cloudflare bloqueou — use /status dentro do Codex{R}")
        return lines
    if err:
        lines.append(f"  {DIM}⚠ {err}{R}")
        return lines

    rl = d.get("rate_limit", {}) or {}
    allowed      = rl.get("allowed", True)
    limit_reached = rl.get("limit_reached", False)
    pw = rl.get("primary_window", {}) or {}

    # Campos do primary_window
    used_pct   = pw.get("used_percent", pw.get("used_pct", None))
    resets_at  = pw.get("resets_at", pw.get("reset_at", pw.get("resetAt", "")))
    window_type = pw.get("type", pw.get("window_type", "5h"))

    if used_pct is not None:
        left_pct = max(0, min(100, 100 - int(used_pct)))
        lines.append(f"  {window_type}:  {bar(left_pct)}  reset {fmt_reset(resets_at)}")
    elif limit_reached:
        lines.append(f"  {RED}✗ Limite atingido{R}  reset {fmt_reset(resets_at)}")
    elif allowed:
        lines.append(f"  {GREEN}✓ Disponível{R}  reset {fmt_reset(resets_at)}")

    # Janela semanal (se existir)
    sw = rl.get("secondary_window", rl.get("weekly_window", {})) or {}
    if sw:
        used_pct2  = sw.get("used_percent", sw.get("used_pct", None))
        resets_at2 = sw.get("resets_at", sw.get("reset_at", ""))
        if used_pct2 is not None:
            left2 = max(0, min(100, 100 - int(used_pct2)))
            lines.append(f"  semanal: {bar(left2)}  reset {fmt_reset(resets_at2)}")

    # Créditos extras
    credits = d.get("credits", {}) or {}
    if credits.get("has_credits"):
        lines.append(f"  {CYAN}+ Tem créditos extras disponíveis{R}")

    if not lines:
        # Fallback: sem campos conhecidos, mostra o que tem
        lines.append(f"  {DIM}allowed={allowed}  limit_reached={limit_reached}  reset={fmt_reset(resets_at)}{R}")

    return lines

# ── disponibilidade ─────────────────────────────────────────────────────────
def is_available(usage_data):
    if not usage_data or usage_data.get("_error"):
        return False
    rl = usage_data.get("rate_limit", {}) or {}
    if not rl.get("allowed", False) or rl.get("limit_reached", True):
        return False
    # Verifica janela primária (5h)
    pw = rl.get("primary_window", {}) or {}
    pct_5h = pw.get("used_percent", pw.get("used_pct", None))
    if pct_5h is not None and int(pct_5h) >= 100:
        return False
    # Verifica janela semanal
    sw = rl.get("secondary_window", rl.get("weekly_window", {})) or {}
    pct_wk = sw.get("used_percent", sw.get("used_pct", None))
    if pct_wk is not None and int(pct_wk) >= 100:
        return False
    return True

# ── contas ───────────────────────────────────────────────────────────────────
def load_accounts():
    ACCOUNTS_DIR.mkdir(exist_ok=True)
    accounts = {}
    for f in sorted(ACCOUNTS_DIR.glob("*.json")):
        if f.is_file():
            with open(f) as fh:
                accounts[f.stem] = json.load(fh)
    return accounts

def active_email():
    try:
        with open(AUTH_FILE) as f:
            return email_from_auth(json.load(f))
    except:
        return None

# ── comandos ─────────────────────────────────────────────────────────────────
def cmd_add(name=None):
    try:
        with open(AUTH_FILE) as f:
            auth = json.load(f)
    except:
        print(f"{RED}✗ Não consegui ler ~/.codex/auth.json{R}"); return

    ACCOUNTS_DIR.mkdir(exist_ok=True)
    new_email = email_from_auth(auth)

    for f in ACCOUNTS_DIR.glob("*.json"):
        try:
            with open(f) as fh:
                existing_auth = json.load(fh)
            if email_from_auth(existing_auth) == new_email:
                print(f"{YELLOW}⚠ O email {new_email} já está registrado com o nome '{f.stem}'{R}")
                return
        except:
            pass

    if not name:
        existing = list(ACCOUNTS_DIR.glob("*.json"))
        name = f"conta{len(existing)+1}"

    # Verifica se o nome já existe
    dest = ACCOUNTS_DIR / f"{name}.json"
    if dest.exists():
        with open(dest) as fh:
            existing = json.load(fh)
        print(f"{YELLOW}⚠ Já existe uma conta com o nome '{name}' ({email_from_auth(existing)}){R}")
        print(f"{DIM} Use um nome diferente: codex-manager add <outro_nome>{R}")
        return

    with open(dest, "w") as fh:
        json.dump(auth, fh, indent=2)
    print(f"{GREEN}✓ Conta '{name}' salva ({new_email}){R}")

def cmd_switch(name):
    f = ACCOUNTS_DIR / f"{name}.json"
    if not f.exists():
        print(f"{RED}✗ Conta '{name}' não encontrada{R}")
        accounts = load_accounts()
        if accounts: print(f"  Disponíveis: {', '.join(accounts)}")
        return
    shutil.copy(f, AUTH_FILE)
    with open(f) as fh:
        auth = json.load(fh)
    print(f"{GREEN}✓ Trocado para '{name}' ({email_from_auth(auth)}){R}")
    print(f"{DIM}  Reinicie o Codex para usar a nova conta.{R}")

def cmd_dashboard():
    accounts  = load_accounts()
    now_email = active_email()
    W = 62

    print()
    print(f"{BOLD}╔{'═'*W}╗{R}")
    print(f"{BOLD}║{CYAN}{'  CODEX ACCOUNT MANAGER'.center(W)}{R}{BOLD}║{R}")
    print(f"{BOLD}╠{'═'*W}╣{R}")

    if not accounts:
        print(f"{BOLD}║{R}  Nenhuma conta salva. Use: codex-manager add <nome>")
        print(f"{BOLD}╚{'═'*W}╝{R}"); return

    for i, (name, auth) in enumerate(accounts.items()):
        if i > 0:
            print(f"{BOLD}║{DIM}{'─'*W}{R}{BOLD}║{R}")

        email     = email_from_auth(auth)
        plan      = plan_from_auth(auth)
        until     = sub_until(auth)
        is_active = (email == now_email)
        marker    = f"{GREEN}{BOLD}● ATIVA{R}" if is_active else f"{DIM}○ inativa{R}"

        usage = fetch_usage(auth)
        disponivel = is_available(usage)
        badge = f"  {GREEN}{BOLD}✓ USO DISPONÍVEL{R}" if disponivel else ""

        print(f"{BOLD}║{R}  {BOLD}{name}{R}  {marker}{badge}")
        print(f"{BOLD}║{R}  {DIM}email:{R} {email}  {DIM}plano:{R} {plan}  {DIM}{fmt_sub_until(until)}{R}")

        for line in render_limits(usage):
            print(f"{BOLD}║{R}{line}")

    print(f"{BOLD}╠{'═'*W}╣{R}")
    print(f"{BOLD}║{R}  {DIM}codex-manager add <nome>    salva conta atual{R}")
    print(f"{BOLD}║{R}  {DIM}codex-manager switch <nome> troca conta ativa{R}")
    print(f"{BOLD}║{R}  {DIM}codex-manager next          troca pra próxima conta disponível{R}")
    print(f"{BOLD}╚{'═'*W}╝{R}")
    print()

def cmd_next():
    accounts  = load_accounts()
    now_email = active_email()
    for name, auth in accounts.items():
        email = email_from_auth(auth)
        if email == now_email:
            continue  # pula a ativa
        usage = fetch_usage(auth)
        if is_available(usage):
            shutil.copy(ACCOUNTS_DIR / f"{name}.json", AUTH_FILE)
            print(f"{GREEN}✓ Trocado para '{name}' ({email}) — uso disponível{R}")
            print(f"{DIM}  Reinicie o Codex para usar a nova conta.{R}")
            return
    # nenhuma disponível — mostra quando a próxima vai liberar
    print(f"{YELLOW}⚠ Nenhuma conta disponível no momento.{R}")
    for name, auth in accounts.items():
        usage = fetch_usage(auth)
        if usage and not usage.get("_error"):
            rl = usage.get("rate_limit", {}) or {}
            pw = rl.get("primary_window", {}) or {}
            resets_at = pw.get("resets_at", pw.get("reset_at", ""))
            if resets_at:
                print(f"  {DIM}{name}: libera em {fmt_reset(resets_at)}{R}")

# ── main ─────────────────────────────────────────────────────────────────────
def main():
    args = sys.argv[1:]
    if not args or args[0] in ("list", "status"):
        cmd_dashboard()
    elif args[0] == "add":
        cmd_add(args[1] if len(args) > 1 else None)
    elif args[0] == "switch":
        if len(args) < 2:
            print("Uso: codex-manager switch <nome>"); return
        cmd_switch(args[1])
    elif args[0] in ("next", "active"):
        cmd_next()
    else:
        print(f"Comando desconhecido: {args[0]}")
        print("Comandos: add <nome> | switch <nome> | next | (sem args = dashboard)")

if __name__ == "__main__":
    main()
