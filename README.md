
# agent-kit

Repositório único que versiona **skills**, **agents/subagents**, fontes externas (submodules) e a **configuração do Claude Code e do OpenCode**.

```
agent-kit/
├── skills/<nome>/SKILL.md     # suas skills
├── agents/<nome>.md           # seus agents/subagents (formato OpenCode)
├── commands/<nome>.md         # seus commands (formato OpenCode)
├── vendor/<fonte>/            # repositórios externos (git submodules)
├── claude/                    # vira ~/.claude        (CLAUDE.md, commands/, hooks/...)
├── opencode/                  # vira ~/.config/opencode (opencode.json, AGENTS.md, command/, plugin/...)
├── ignore.txt                 # o que NÃO expor das fontes externas
├── scripts/agentkit           # CLI
├── scripts/agentkit-convert.py  # tradutor OpenCode -> Claude (usado pelo build)
└── dist/                      # gerado (gitignored): symlinks + arquivos traduzidos para o Claude
```

Depois do `link`:

```
~/.agents/{skills,agents}      -> agent-kit/dist/...
~/.claude                      -> agent-kit/claude
~/.config/opencode             -> agent-kit/opencode     (ou $OPENCODE_HOME)
  e dentro delas:
    claude/skills   -> ../dist/claude/skills     claude/agents   -> ../dist/claude/agents
    opencode/skills -> ../dist/skills (só 1.x)   opencode/agents -> ../dist/opencode/agents
                                                 opencode/commands -> ../dist/opencode/commands
```

### Versão do OpenCode

O `build` e o `link` leem `opencode --version` e mostram a versão detectada:

| OpenCode | `opencode/skills` | Agents e commands |
|---|---|---|
| 1.x, não instalado ou versão ilegível | symlink para `../dist/skills` | iguais |
| 2.x ou mais nova | não existe (é removido se houver) | iguais |

O OpenCode 2 já lê `~/.agents/skills` e `~/.claude/skills`, então o link é desnecessário. Por isso `opencode/skills` não é versionado: quem cria ou remove é o script. **Depois de trocar a versão do OpenCode, rode `agentkit link`**; até lá, quem voltou do 2 para o 1 fica sem as skills no OpenCode.

`claude/` e `opencode/` têm um `.gitignore` de **lista permitida**: só configuração (CLAUDE.md, commands, hooks, opencode.json, plugins...) entra no git. O `settings.json` do Claude fica de fora, porque costuma ter configuração específica da máquina ou da empresa. Login, histórico, projetos, cache e `node_modules` ficam na pasta, mas ignorados.

## Primeiro uso (máquina atual)

```bash
git clone <seu-repo> ~/agent-kit && cd ~/agent-kit
./scripts/agentkit init                        # baixa submodules + build
./scripts/agentkit import                      # copia agents/skills existentes para o projeto
git add -A && git commit -m "chore: importa existentes"
# feche Claude Code e OpenCode, depois:
./scripts/agentkit link --adopt                # move ~/.claude e ~/.config/opencode para o projeto e cria os symlinks
git status                                     # revise opencode.json, commands/ etc.
git add -A && git commit -m "chore: config do claude e opencode"
```

`--adopt` **move** o conteúdo das pastas existentes para `claude/` e `opencode/` (login e histórico continuam funcionando). O que conflitar com o projeto (as pastas `skills` e `agents` antigas) vai para `~/.claude.bak-<data>` e `~/.config/opencode.bak-<data>`; por isso rode o `import` antes.

## Ambiente novo

```bash
git clone <seu-repo> ~/agent-kit && cd ~/agent-kit
./scripts/agentkit init && ./scripts/agentkit link --adopt
```
Se as pastas ainda não existem, `--adopt` não é necessário; se o Claude/OpenCode já criou as suas, ele as incorpora sem apagar nada.

Dica: `ln -s ~/agent-kit/scripts/agentkit ~/.local/bin/agentkit`.

## Dia a dia

```bash
agentkit add https://github.com/mattpocock/skills.git mattpocock-skills
agentkit add git@github.com:astral-sh/agent-plugins.git agent-plugins
agentkit update                  # puxa o último commit de todas as fontes
agentkit update agent-plugins    # só uma
agentkit remove agent-plugins
agentkit list                    # o que está exposto e de onde vem
git add -A && git commit         # o commit grava a versão exata de cada fonte
```

Em outra máquina: veja "Ambiente novo".

## Como a descoberta funciona

O `build` varre cada fonte e cria symlinks em `dist/`:

- **Skill** = qualquer pasta que contenha `SKILL.md` (em qualquer profundidade; o nome é o da pasta). Isso cobre layouts diferentes, como `skills/engineering/tdd/` ou `plugins/astral/skills/uv/`.
- **Agent** = `.md` dentro de uma pasta `agents/` que comece com frontmatter contendo `description:`.
- **Colisões**: suas skills/agents ganham; entre fontes, a segunda vira `<fonte>--<nome>` e um aviso é exibido.
- **Filtrar**: coloque padrões em `ignore.txt`, p. ex. `mattpocock-skills/skills/in-progress/*` para esconder as skills em desenvolvimento.

Editar uma skill própria vale na hora (symlink). Agents e commands do Claude são **cópias traduzidas**: depois de editar `agents/` ou `commands/`, rode `agentkit build`. Após `add`/`update` o `build` roda sozinho.

## Agents e commands: Claude × OpenCode

A fonte é única e fica no **formato do OpenCode** (`agents/*.md`, `commands/*.md`). O OpenCode recebe symlinks dos originais. O Claude Code recebe **cópias traduzidas**, geradas pelo `build` (`scripts/agentkit-convert.py`, que precisa de `python3` + PyYAML ou do `uv`):

```
dist/agents              # todos os agents (é o que ~/.agents/agents expõe)
dist/opencode/agents     # symlinks dos originais
dist/opencode/commands   # symlinks dos originais
dist/claude/agents       # subagentes traduzidos (gerados)
dist/claude/skills       # symlinks das skills + skills geradas de agents primary e commands
```

| OpenCode | Claude Code |
|---|---|
| agent `mode: subagent` | subagente nativo |
| agent `mode: primary` (ou sem `mode`) | subagente nativo **e** skill `/<nome>` |
| command `commands/x.md` | skill `/x` |

Tradução do frontmatter dos agents:

- `name:` → mantido; sem ele, usa o nome do arquivo.
- `model: anthropic/claude-sonnet-*` → `sonnet` (o mesmo vale para `opus` e `haiku`); modelo de outro provider é omitido e o agent herda o da sessão.
- `tools:` em mapa → lista do Claude: leitura/busca sempre; `write`/`edit`/`bash: true` → `Write`/`Edit`/`Bash`; `task: true` → `Agent(<agents permitidos em permission.task>)`.
- `permission.edit|bash: deny` → `disallowedTools`.
- Regras por caminho ou comando (`write: {".agent/runs/**": allow}`, `bash: {"git push*": deny}`) não existem no Claude: viram a seção **"Restrições (traduzidas do OpenCode)"** no fim do prompt.
- Commands: `agent: x` → `context: fork` + `agent: x` (exceto `build` e `plan`, agents nativos do OpenCode: o command roda na própria sessão); `subtask: true` → `context: fork`; `$1`, `$2` → `$ARGUMENTS[0]`, `$ARGUMENTS[1]`.

**Command diferente no Claude.** Quando a tradução automática não serve (por exemplo, o command usa um agent que só existe no OpenCode), há duas saídas:

1. Bloco `claude:` no frontmatter do próprio command. O OpenCode ignora esse bloco; no Claude, os campos dele substituem os gerados, e um campo `null` é removido:

   ```markdown
   ---
   description: revisa o diff atual
   agent: review-oc        # agent do OpenCode
   claude:
     agent: task-reviewer  # subagente usado no Claude
     model: sonnet
   ---
   ```

   `claude: false` não gera nada para o Claude.

2. Arquivo próprio em `claude/commands/<nome>.md` (vira `~/.claude/commands/`, formato nativo do Claude). Quando ele existe, o build não gera a skill `/nome`, e o Claude usa o seu arquivo.

As skills geradas de agents primary têm `disable-model-invocation: true`: o Claude delega sozinho para o subagente, e a skill só roda quando você digita `/nome`.

**Como usar no Claude Code**

- `@agent-planner gere o plano para X` → força aquele subagente (o `@` tem autocomplete).
- "use o agente task-reviewer para revisar o diff" → pedido em texto.
- `claude --agent controller` → a sessão inteira roda como o agent (equivale ao `mode: primary`).
- `/controller <goal>` → roda o prompt do agent primary na sessão atual.
- `/agents` lista e edita os subagentes.

**Limite:** no Claude, um subagente não despacha outros subagentes. Orquestradores como o `controller` precisam rodar na thread principal (`claude --agent controller` ou `/controller`), não via `@agent-controller`.

Nomes iguais aos de comandos nativos do Claude (`loop`, `init`, `review`...) geram aviso no build: renomeie o arquivo.

`targets: claude` ou `targets: opencode` no frontmatter continua disponível para excluir um destino; sem a linha, o agent vai para os dois. Os arquivos gerados têm `generated-by: agentkit` e são recriados a cada `build`: edite sempre a fonte em `agents/` ou `commands/`.

### Importar o que você já tem

```bash
agentkit import                       # procura em ~/.config/opencode, ~/.opencode e ~/.claude
agentkit import ~/outra/pasta both    # ou uma pasta específica e o destino
```

Cópias novas entram em `skills/`, `agents/` e `commands/` (os commands vêm de `command/`/`commands/` do OpenCode; nada é sobrescrito nem apagado na origem). Agents no formato do OpenCode (`model: provider/x`, `tools:` em mapa, `permission:`) ficam sem `targets:`, porque o build os traduz para o Claude. Com `tools: A, B` (formato Claude) recebem `targets: claude`. Os que forem para o Claude ganham `name:` se faltar. Depois: `git diff`, commit, e só então `link --adopt`.

Os originais continuam no lugar até o `link --adopt`, que guarda as pastas `skills`/`agents` antigas em `*.bak-<data>`. Se o OpenCode usava `agent/` (singular), ela é movida para `opencode/agent/` (ignorada pelo git): apague-a depois de conferir, para não duplicar.

## OpenSpec

O OpenSpec 2.x entrega o fluxo como **skills** (a pasta `skills/` do repositório dele traz `SKILL.md` prontos: `openspec-propose`, `openspec-apply-change`, `openspec-archive-change`...), então entra como qualquer outra fonte:

```bash
agentkit add https://github.com/Fission-AI/OpenSpec.git openspec   # já vem registrado neste projeto
agentkit update openspec                                           # pega novas versões das skills
```

- **Comandos:** a 2.x não distribui comandos prontos; as skills são chamadas como `/openspec-propose` etc. Os comandos `/opsx:*` eram da 1.x e eram gerados pelo CLI, não ficavam no repositório.
- **CLI necessário:** as skills chamam o comando `openspec` (`npm i -g @fission-ai/openspec`). Cada projeto ainda precisa do `openspec init` para criar a pasta `openspec/` (specs e changes), versionada no próprio projeto.
- **Filtro:** o `ignore.txt` já exclui as skills de manutenção do repositório do OpenSpec (`.agents/`), e o build ignora sozinho pastas `test/`, `fixtures/` e `node_modules/` de qualquer fonte.
- **Se o `openspec init/update` gravar skills no projeto**, elas aparecem duplicadas (global e local). A do projeto tem prioridade, sem conflito; escolha um dos dois lados para não manter dois conjuntos.
- **Se gravar em `~/.claude/skills`**, a escrita cai em `dist/`; o `build` avisa e você move para `skills/`.

## Segredos

Nada além da lista permitida é versionado, mas **revise `git status` antes de cada commit**: `opencode.json` e `commands/` podem conter tokens ou caminhos pessoais. Se o repositório for público, mantenha chaves em variáveis de ambiente.

## Observações

- Submodules ficam fixados num commit; `update` move o ponteiro e você decide se commita.
- Fontes externas podem executar scripts ou instruções com acesso ao seu ambiente: revise antes de adicionar e use `ignore.txt` para o que não quiser.
- `git@github.com:...` (SSH) funciona normalmente no `add`.
