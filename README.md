
# agent-kit

Repositório único que versiona **skills**, **agents/subagents**, fontes externas (submodules) e a **configuração do Claude Code e do OpenCode**.

```
agent-kit/
├── skills/<nome>/SKILL.md     # suas skills
├── agents/<nome>.md           # seus agents/subagents
├── vendor/<fonte>/            # repositórios externos (git submodules)
├── claude/                    # vira ~/.claude        (settings.json, CLAUDE.md, commands/, hooks/...)
├── opencode/                  # vira ~/.config/opencode (opencode.json, AGENTS.md, command/, plugin/...)
├── ignore.txt                 # o que NÃO expor das fontes externas
├── scripts/agentkit           # CLI
└── dist/                      # gerado (gitignored): symlinks de skills e agents
```

Depois do `link`:

```
~/.agents/{skills,agents}      -> agent-kit/dist/...
~/.claude                      -> agent-kit/claude
~/.config/opencode             -> agent-kit/opencode     (ou $OPENCODE_HOME)
  e dentro delas:  skills/ -> ../dist/skills,  agents/ -> ../dist/{claude,opencode}/agents
```

`claude/` e `opencode/` têm um `.gitignore` de **lista permitida**: só configuração (settings, CLAUDE.md, commands, hooks, opencode.json, plugins...) entra no git. Login, histórico, projetos, cache e `node_modules` ficam na pasta, mas ignorados.

## Primeiro uso (máquina atual)

```bash
git clone <seu-repo> ~/agent-kit && cd ~/agent-kit
./scripts/agentkit init                        # baixa submodules + build
./scripts/agentkit import                      # copia agents/skills existentes para o projeto
git add -A && git commit -m "chore: importa existentes"
# feche Claude Code e OpenCode, depois:
./scripts/agentkit link --adopt                # move ~/.claude e ~/.config/opencode para o projeto e cria os symlinks
git status                                     # revise settings.json, opencode.json, commands/ etc.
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

Como `dist/` só tem symlinks, editar uma skill própria vale na hora; após `add`/`update` o `build` roda sozinho. Se criar/remover skills próprias, rode `agentkit build`.

## Agents: Claude × OpenCode

Os formatos são parecidos, mas não iguais (`model`, `tools`, `name`). Por isso o `build` gera três listas:

```
dist/agents            # todos (é o que ~/.agents/agents expõe)
dist/claude/agents     # claude/agents aponta para cá
dist/opencode/agents   # opencode/agents aponta para cá
```

Cada agent escolhe seu destino com `targets:` no frontmatter (ignorado pelas duas ferramentas). Sem a linha, vai para os dois.

```markdown
---
name: meu-agent            # exigido pelo Claude Code
description: ...
mode: subagent             # OpenCode; o Claude ignora
targets: opencode          # omita para valer nos dois
model: anthropic/claude-sonnet-4-5   # específico do OpenCode -> use targets: opencode
---
```

Regra prática: sem `model`/`tools`/`permission` o arquivo serve aos dois. Com qualquer um deles, marque o destino, ou faça dois arquivos (`x.md` com `targets: claude` e `x-oc.md` com `targets: opencode`).

### Importar o que você já tem

```bash
agentkit import                       # procura em ~/.config/opencode, ~/.opencode e ~/.claude
agentkit import ~/outra/pasta both    # ou uma pasta específica e o destino
```

Cópias novas entram em `skills/` e `agents/` (nada é sobrescrito nem apagado na origem). Agents com `model: provider/x`, `tools:` em mapa ou `permission:` recebem `targets: opencode`; com `tools: A, B` recebem `targets: claude`; os demais ganham `name:` se faltar. Depois: `git diff`, commit, e só então `link --adopt`.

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

Nada além da lista permitida é versionado, mas **revise `git status` antes de cada commit**: `settings.json`, `opencode.json` e `commands/` podem conter tokens ou caminhos pessoais. Se o repositório for público, mantenha chaves em variáveis de ambiente.

## Observações

- Submodules ficam fixados num commit; `update` move o ponteiro e você decide se commita.
- Fontes externas podem executar scripts ou instruções com acesso ao seu ambiente: revise antes de adicionar e use `ignore.txt` para o que não quiser.
- `git@github.com:...` (SSH) funciona normalmente no `add`.
