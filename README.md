# codex-manager

Gerencie múltiplas contas do [OpenAI Codex CLI](https://github.com/openai/codex) no seu computador. Veja o status de uso de cada conta (limite de 5h e semanal) e troque de conta com um único comando — tudo direto do terminal.

---

## O que ele faz

- Lista todas as contas salvas com status de uso em tempo real
- Mostra limite de 5h e semanal de cada conta com barra de progresso
- Indica quais contas estão **disponíveis para uso**
- Troca automaticamente para a próxima conta disponível com `codex-manager next`
- Avisa quando um nome ou e-mail já está cadastrado

---

## Requisitos

- Python 3.7+
- [Codex CLI](https://github.com/openai/codex) instalado e com pelo menos uma conta logada

---

## Instalação

### Linux / macOS

```bash
mv ~/Downloads/codex-manager.py ~/.local/bin/codex-manager
chmod +x ~/.local/bin/codex-manager
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
```

> Se usar bash, troque `~/.zshrc` por `~/.bashrc`

### Windows (PowerShell)

Cole isso no PowerShell e execute:

```powershell
New-Item -ItemType Directory -Force "$HOME\scripts"; Move-Item "$HOME\Downloads\codex-manager.py" "$HOME\scripts\codex-manager.py"; '@python "%USERPROFILE%\scripts\codex-manager.py" %*' | Out-File "$HOME\scripts\codex-manager.bat" -Encoding ASCII; $path = [Environment]::GetEnvironmentVariable("PATH","User"); [Environment]::SetEnvironmentVariable("PATH","$path;$HOME\scripts","User")
```

Depois feche e reabra o terminal. Pronto.

---

## Uso

### Salvar uma conta

Logue no Codex normalmente (`codex login`) e depois:

```bash
codex-manager add minha-conta
```

Repita para cada conta que quiser gerenciar.

### Ver o dashboard

```bash
codex-manager
```

### Trocar de conta manualmente

```bash
codex-manager switch conta2
```

### Trocar automaticamente para a próxima conta disponível

```bash
codex-manager next
```

> Após trocar de conta, reinicie o Codex para a nova conta entrar em efeito.

---

## Como funciona

O Codex CLI armazena a sessão ativa em `~/.codex/auth.json`. O `codex-manager` salva uma cópia do `auth.json` de cada conta em `~/.codex-accounts/` e, ao trocar de conta, copia o arquivo correspondente de volta para `~/.codex/auth.json`.

Os dados de uso (limite de 5h e semanal) são buscados em tempo real na mesma API interna que o Codex CLI usa (`/backend-api/wham/usage`).

---

## Observações

- Tokens OAuth expiram periodicamente. Se uma conta mostrar "token expirado", execute `codex login` com ela ativa e salve novamente com `codex-manager add <nome>`.
- O script não armazena nem transmite nenhum dado — tudo roda localmente na sua máquina.
