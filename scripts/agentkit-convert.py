#!/usr/bin/env python3
"""Converte agents/commands no formato do OpenCode para o formato do Claude Code.

Uso:
  agentkit-convert.py agent         <src.md> <dest.md>   # subagente do Claude
  agentkit-convert.py agent-skill   <src.md> <dest_dir>  # SKILL.md a partir de agent primary
  agentkit-convert.py command-skill <src.md> <dest_dir>  # SKILL.md a partir de command
  agentkit-convert.py mode          <src.md>             # imprime o mode do agent (primary|subagent|all)

Todo arquivo gerado leva "generated-by: agentkit" no frontmatter: o build usa isso
para saber o que pode apagar.
"""
import os
import re
import sys

import yaml

MARK = "agentkit"
BASE_TOOLS = ["Read", "Grep", "Glob", "WebFetch", "WebSearch", "TodoWrite"]
TOOL_MAP = {"write": ["Write"], "edit": ["Edit"], "bash": ["Bash"]}
# agents primary nativos do OpenCode: no Claude o command roda na própria sessão
OPENCODE_PRIMARY = {"build", "plan"}


class _Dumper(yaml.SafeDumper):
    pass


def _str_repr(dumper, data):
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _str_repr)


def parse(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\r?\n(.*?)\r?\n---[ \t]*\r?\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def write(path, fm, body):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    head = yaml.dump(fm, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=1000)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"---\n{head}---\n{body if body.startswith(chr(10)) else chr(10) + body}")


def name_of(fm, src):
    return fm.get("name") or os.path.splitext(os.path.basename(src))[0]


def model_of(model):
    if not isinstance(model, str):
        return None
    provider, _, mid = model.rpartition("/")
    if provider and provider != "anthropic":
        return None  # outro provider: herda o modelo da sessão
    for alias in ("opus", "sonnet", "haiku"):
        if alias in mid:
            return alias
    return None


def agent_name(pattern):
    """'worker-*' -> 'worker' (o Claude não aceita glob na lista de agents)."""
    return re.sub(r"[-_]?\*$", "", pattern)


def _rules(value):
    """permission.<x> -> (default, {padrão: ação}) ; aceita string ou mapa."""
    if isinstance(value, str):
        return value, {}
    if isinstance(value, dict):
        rules = {str(k): str(v) for k, v in value.items()}
        default = rules.pop("*", None) or rules.pop("**", None)
        return default, rules
    return None, {}


def translate_tools(fm, for_skill=False):
    """Devolve (campos de frontmatter, linhas de restrições para o corpo)."""
    tools = fm.get("tools")
    perm = fm.get("permission") or {}
    out, notes = {}, []

    enabled = {}
    if isinstance(tools, dict):
        enabled = {str(k): bool(v) for k, v in tools.items()}
    elif isinstance(tools, (str, list)):
        # já está no formato do Claude: mantém
        out["tools"] = tools if isinstance(tools, str) else ", ".join(tools)
    # permission "deny" puro desliga a ferramenta
    for key in ("write", "edit", "bash", "task"):
        default, rules = _rules(perm.get(key))
        if default == "deny" and not any(v == "allow" for v in rules.values()):
            enabled[key] = False
            if key == "edit" and "write" not in perm:  # no OpenCode, "edit" também cobre escrita
                enabled["write"] = False

    task_default, task_rules = _rules(perm.get("task"))
    allowed_agents = [agent_name(p) for p, a in task_rules.items() if a == "allow"]

    if isinstance(tools, dict):
        lst = list(BASE_TOOLS)
        for key, names in TOOL_MAP.items():
            if enabled.get(key, True):
                lst += names
        if enabled.get("task", False):
            lst.append(f"Agent({', '.join(allowed_agents)})" if allowed_agents else "Agent")
        out["tools"] = ", ".join(lst)
    elif "tools" not in out:
        denied = []
        if enabled.get("edit") is False:
            denied += ["Edit", "Write"]
        elif enabled.get("write") is False:
            denied += ["Write"]
        if enabled.get("bash") is False:
            denied.append("Bash")
        if enabled.get("task") is False:
            denied.append("Agent")
        if denied:
            out["disallowedTools"] = ", ".join(dict.fromkeys(denied))

    # regras finas (por caminho/comando) não existem no frontmatter do Claude: viram instrução
    labels = {"edit": "Editar arquivos", "write": "Criar/escrever arquivos", "bash": "Comandos de shell",
              "task": "Despachar subagentes", "webfetch": "Acessar URLs"}
    for key, value in perm.items():
        default, rules = _rules(value)
        if not rules:
            if default == "ask":
                notes.append(f"- {labels.get(key, key)}: peça confirmação ao usuário antes.")
            elif default == "deny" and for_skill:
                # numa skill não há como desligar ferramentas: vira instrução
                notes.append(f"- {labels.get(key, key)}: PROIBIDO.")
            continue
        if key == "task" and allowed_agents and "tools" in out:
            notes.append(f"- Só despache os subagentes: {', '.join(allowed_agents)}.")
            continue
        notes.append(f"- {labels.get(key, key)}:")
        for pat, action in rules.items():
            verb = {"allow": "permitido", "deny": "PROIBIDO", "ask": "pedir confirmação ao usuário"}.get(action, action)
            notes.append(f"  - `{pat}`: {verb}")
        if default:
            verb = {"allow": "permitido", "deny": "PROIBIDO", "ask": "pedir confirmação"}.get(default, default)
            notes.append(f"  - qualquer outro caso: {verb}")
    return out, notes


def with_notes(body, notes):
    if not notes:
        return body
    return body.rstrip() + "\n\n## Restrições (traduzidas do OpenCode)\n\n" + "\n".join(notes) + "\n"


def cmd_agent(src, dest):
    fm, body = parse(src)
    out = {"name": name_of(fm, src), "description": fm.get("description", "")}
    tools, notes = translate_tools(fm)
    out.update(tools)
    model = model_of(fm.get("model"))
    if model:
        out["model"] = model
    for k in ("color", "permissionMode", "skills", "hooks", "mcpServers", "memory"):
        if k in fm:
            out[k] = fm[k]
    out["generated-by"] = MARK
    write(dest, out, with_notes(body, notes))


def cmd_agent_skill(src, dest_dir):
    fm, body = parse(src)
    name = name_of(fm, src)
    _, notes = translate_tools(fm, for_skill=True)
    out = {
        "name": name,
        "description": fm.get("description", ""),
        # o Claude delega sozinho para o subagente; a skill só roda via /nome
        "disable-model-invocation": True,
        "generated-by": MARK,
    }
    model = model_of(fm.get("model"))
    if model:
        out["model"] = model
    write(os.path.join(dest_dir, "SKILL.md"), out, with_notes(body, notes))


def cmd_command_skill(src, dest_dir):
    fm, body = parse(src)
    name = os.path.splitext(os.path.basename(src))[0]
    override = fm.get("claude")
    if override is False:
        print(f"› command '{name}': claude: false, nenhuma skill gerada para o Claude")
        return
    if override is not None and not isinstance(override, dict):
        raise SystemExit(f"{src}: 'claude:' precisa ser um mapa de campos ou false")
    out = {"name": name, "description": fm.get("description") or f"Command /{name}"}
    agent = fm.get("agent")
    if agent and agent not in OPENCODE_PRIMARY:
        out["context"] = "fork"
        out["agent"] = agent
    elif fm.get("subtask"):
        out["context"] = "fork"
    model = model_of(fm.get("model"))
    if model:
        out["model"] = model
    if "$" in body:
        out["argument-hint"] = fm.get("argument-hint") or "[args]"
    # bloco "claude:" do command: sobrescreve os campos gerados (valor null remove o campo)
    for key, value in (override or {}).items():
        if value is None:
            out.pop(key, None)
        else:
            out[key] = value
    out["name"] = name
    out["generated-by"] = MARK
    # OpenCode: $1..$n (base 1) ; Claude: $ARGUMENTS[0..n-1]
    body = re.sub(r"\$(\d+)", lambda m: f"$ARGUMENTS[{int(m.group(1)) - 1}]" if int(m.group(1)) > 0 else m.group(0), body)
    write(os.path.join(dest_dir, "SKILL.md"), out, body)


def cmd_mode(src):
    fm, _ = parse(src)
    print(fm.get("mode") or "all")


def main(argv):
    cmds = {"agent": (cmd_agent, 2), "agent-skill": (cmd_agent_skill, 2),
            "command-skill": (cmd_command_skill, 2), "mode": (cmd_mode, 1)}
    if len(argv) < 2 or argv[1] not in cmds or len(argv) - 2 != cmds[argv[1]][1]:
        print(__doc__, file=sys.stderr)
        return 2
    fn, _ = cmds[argv[1]]
    fn(*argv[2:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
