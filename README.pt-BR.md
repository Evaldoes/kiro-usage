<div align="center">

# kiro-usage

**Saiba exatamente para onde vão seus créditos do Kiro, direto do terminal e do painel do desktop.**

Saldo do plano · projeção do mês · custo por task · acompanhamento ao vivo · alertas · widget do KDE Plasma

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![Sem dependências](https://img.shields.io/badge/depend%C3%AAncias-0-brightgreen)](pyproject.toml)
[![KDE Plasma 6](https://img.shields.io/badge/KDE%20Plasma-6-1d99f3?logo=kde&logoColor=white)](plasmoid/)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-yellow)](LICENSE)

[English](README.md) · **Português**

<img src="docs/img/pt-widget.png" alt="Widget do kiro-usage no KDE Plasma mostrando uso do plano, projeção e sessões recentes" width="520">

</div>

---

## Por quê?

O Kiro cobra em **créditos**, e o CLI só mostra quanto resta se você perguntar. Ficam algumas
perguntas sem resposta:

- *Vou estourar o plano antes da renovação?*
- *Quanto custou de verdade aquela feature?*
- *Aquele agente rodando em segundo plano entrou em loop e está gastando créditos agora?*

O `kiro-usage` lê os arquivos de sessão que o `kiro-cli` já grava na sua máquina e responde às três.
Não precisa de chave de API e não tem dependências. Seus dados não saem do seu computador.

## Teste em 10 segundos

Não tem o Kiro instalado? A opção `--demo` usa dados fictícios, para você ver tudo antes:

```bash
pipx install git+https://github.com/Evaldoes/kiro-usage
kiro-usage --demo
```

## Funcionalidades

### 📊 Para onde foram meus créditos?

Cada sessão aparece com seus créditos, uso da janela de contexto, chamadas de ferramentas e repositório.
`●` marca uma sessão em andamento, e `⚠` indica contexto quase cheio, quando o agente está prestes a
compactar o histórico e perder detalhes.

![Resumo das sessões](docs/img/pt-summary.png)

### 💳 Saldo do plano e projeção do mês

O saldo real vem do servidor e inclui o uso feito em outras máquinas e na IDE. O `kiro-usage` então
projeta onde você vai chegar na renovação, pelo ritmo até agora.

![Saldo do plano](docs/img/pt-plan.png)

### 🧾 Custo por task (card do Jira ou change do OpenSpec)

As sessões são agrupadas pelo código do card no seu prompt (`SHOP-142`) ou pela change do
[OpenSpec](https://github.com/Fission-AI/OpenSpec) em que o agente trabalhou. Assim você vê quanto
custou construir cada feature.

![Custo por task](docs/img/pt-by-task.png)

### 📝 Relatório da task para colar no PR

```bash
kiro-usage --task SHOP-142
```

O relatório sai em Markdown, com créditos, tempo de execução, repositórios, ferramentas e os arquivos que
o agente escreveu. Fica pronto para a descrição do PR ou um comentário no Jira.

![Relatório da task](docs/img/pt-task.png)

### 📈 Histórico diário

Cada consulta do saldo é gravada num SQLite local, o que dá uma visão do gasto dia a dia.

![Histórico diário](docs/img/pt-history.png)

### 🔔 Alertas no desktop, uma vez cada

Use `--plan --notify`, ou deixe o widget fazer isso. Você recebe um aviso quando:

- o plano chega a **50% / 80% / 100%**
- a **projeção passa** do plano
- uma única sessão passa de **50 créditos** (provável agente em loop)
- o **contexto** de uma sessão ativa passa de **80%**

Cada alerta dispara uma vez por ciclo de cobrança, então você não recebe avisos repetidos.

### 🖥️ Widget para o painel do KDE Plasma 6

O painel mostra uma mini barra de uso, que fica amarela a partir de 70% e vermelha a partir de 90%.
Clique nela para abrir o popup mostrado no topo desta página.

<img src="docs/img/pt-panel.png" alt="Indicador no painel" width="368">

### ⏱️ Acompanhamento ao vivo

```bash
kiro-usage --watch
```

A tela se atualiza a cada 2 segundos e mostra os créditos gastos desde que você começou a acompanhar.
Deixe rodando ao lado de uma execução longa do `kiro-cli`.

## Instalação

```bash
# CLI
pipx install git+https://github.com/Evaldoes/kiro-usage

# Widget do KDE Plasma 6 (opcional)
git clone https://github.com/Evaldoes/kiro-usage && cd kiro-usage
kpackagetool6 -t Plasma/Applet -i plasmoid        # para atualizar depois: -u plasmoid
```

Para adicionar o widget, clique com o botão direito no painel, escolha **Adicionar widgets…** e
selecione **Kiro Usage**. O widget roda `~/.local/bin/kiro-usage`, onde o pipx instala o comando.

## Uso

| Comando | O que mostra |
|---|---|
| `kiro-usage` | Resumo e sessões recentes |
| `kiro-usage --plan` | Saldo do plano e projeção do mês |
| `kiro-usage --plan --notify` | O mesmo, mais alertas no desktop |
| `kiro-usage --by-task` | Créditos por card do Jira / change do OpenSpec |
| `kiro-usage --task CHAVE` | Relatório em Markdown de uma task |
| `kiro-usage --by-repo` | Créditos por repositório |
| `kiro-usage --daily` | Créditos por dia (sessões locais) |
| `kiro-usage --history` | Gasto diário do plano (saldo gravado) |
| `kiro-usage --watch` | Acompanhamento ao vivo |
| `kiro-usage --json` | Saída para máquinas, para seus scripts e barras |
| `kiro-usage --demo …` | Qualquer um dos anteriores com dados fictícios |

Filtros: `--days N`, `--workspace <trecho-do-caminho>`, `--limit N`.
Limites: `--thresholds 50,80,100`, `--session-limit 50`, `--context-limit 80`.

A interface fica em inglês por padrão e em português quando o locale do sistema é `pt_*`. Para forçar
um idioma, defina `KIRO_USAGE_LANG=en|pt`.

## Como funciona

| Dado | Origem |
|---|---|
| Créditos por sessão | `session_metadata / creditSplit` em `~/.kiro/sessions/*/sess_*/messages.jsonl` (acumulado, então o último valor é o total) |
| Uso de contexto | `session_metadata / contextUsage` |
| Saldo do plano | `kiro-cli chat --no-interactive "/usage"` (comando local, nenhum prompt é enviado) |
| Histórico e estado dos alertas | `~/.local/state/kiro-usage/` |

O `kiro-cli` cria uma sessão vazia a cada chamada do `/usage`. O `kiro-usage` faz essas chamadas a
partir de uma pasta própria e depois apaga só essas sessões vazias.

## Perguntas frequentes

**Funciona com a IDE do Kiro?**
O saldo do plano funciona, porque vem do servidor e inclui o uso da IDE. Os detalhes por sessão só
existem para sessões do `kiro-cli`.

**E os tokens?**
O Kiro cobra em créditos, e os contadores de tokens nos arquivos de sessão vêm sempre zerados. Créditos
são o número que importa.

**macOS / GNOME?**
O CLI roda em qualquer lugar onde rodem Python e `kiro-cli`. O widget é só para KDE Plasma 6. Para
outros desktops, o `--json` facilita criar um indicador para GNOME (Argos), waybar ou polybar. PRs são
bem-vindos!

## Como contribuir

Issues e PRs são bem-vindos. Para começar:

```bash
python3 -m venv .venv && .venv/bin/pip install -e . pytest
.venv/bin/pytest
python3 scripts/screenshots.py   # refaz as imagens do README a partir do --demo
```

Se o `kiro-cli` mudar o formato das sessões e algo passar a mostrar zero,
[abra uma issue](https://github.com/Evaldoes/kiro-usage/issues).

## Aviso

Este é um projeto independente da comunidade. Não tem ligação com a Amazon Web Services nem com o Kiro,
e não é endossado ou patrocinado por eles. "Kiro" é marca registrada de seu respectivo dono.

---

<div align="center">

Se o `kiro-usage` te livrou de uma conta surpresa, ⭐ **dê uma estrela no repositório** para outras
pessoas o encontrarem.

MIT © Evaldo Cardoso

</div>
