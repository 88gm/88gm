<!-- As imagens saem de scripts/build_assets.py. Para mudar carreira, textos ou cores, edite lá e rode de novo. -->

<p>
<picture>
  <source media="(max-width: 700px)" srcset="assets/hero-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <img src="assets/hero-light.svg" width="100%" alt="Gabriel Marques, AI Engineer na CI&T. Faço agente de IA sair da demo e aguentar produção. Ao fundo, o Dedo de Deus visto de Teresópolis, desenhado com código.">
</picture>
</p>

<a href="https://www.linkedin.com/in/88gmss/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/btn-linkedin-dark.svg"><img src="assets/btn-linkedin-light.svg" height="36" alt="LinkedIn"></picture></a>
<a href="https://88gm.github.io/gmarques-dev/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/btn-site-dark.svg"><img src="assets/btn-site-light.svg" height="36" alt="Site"></picture></a>
<a href="https://www.credly.com/badges/9eb0db21-b3e1-4744-bd65-7e4fca499d77/public_url"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/btn-credencial-dark.svg"><img src="assets/btn-credencial-light.svg" height="36" alt="Credencial Claude Certified Architect, Foundations, emitida pela Anthropic"></picture></a>

Escrevo software desde 2019, boa parte dele para banco: API de pagamento, fila, Lambda e dashboard para saber o que quebrou antes do cliente. Hoje sou **AI Engineer na CI&T** e cobro dos agentes o mesmo que sempre cobrei de um sistema crítico: contrato claro, teste e observabilidade.

<sub>A montanha do topo é o Dedo de Deus, que fica aqui do lado de casa. Chegue perto: ela é feita do <a href="https://github.com/88gm/arize-phoenix-poc/tree/main/01-agentic-loop-clima"><code>run_agent</code></a> de um dos meus repositórios.</sub>

## O que eu construo em volta do modelo

<p>
<picture>
  <source media="(max-width: 700px)" srcset="assets/loop-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/loop-dark.svg">
  <img src="assets/loop-light.svg" width="100%" alt="Modelo bom é o começo. O harness é o que entrega. Um loop de nove peças: spec, rules, skills, modelo, hooks, tools e MCP, subagents, traces e evals. Só uma delas é o modelo.">
</picture>
</p>

Nove peças, e só uma é o modelo. As outras oito são engenharia, e é nelas que eu trabalho. Tem código aberto de quase todas:

- **[arize-phoenix-poc](https://github.com/88gm/arize-phoenix-poc)** `traces` `evals`<br>Agentic loop escrito à mão, instrumentado com OpenTelemetry. Depois o Claude vira juiz: escolheu a tool certa? Passou os parâmetros certos? A resposta bate com o que a tool devolveu?
- **[artifact-converter](https://github.com/88gm/artifact-converter)** `subagents` `hooks`<br>Agente que converte skills, hooks, rules e subagents entre Claude Code, Copilot CLI e Devin CLI, com uma matriz do que quebra no caminho.
- **[ai-stuff](https://github.com/88gm/ai-stuff)** `skills`<br>Minhas skills versionadas e prontas para instalar. Tem até uma que formata trabalho acadêmico na ABNT.
- **[cca-f-study-agent](https://github.com/88gm/cca-f-study-agent)** `rules` `skills`<br>Tutor para a prova da Anthropic. Só responde com base no material, e admite quando a resposta não está lá.
- **[mcp-server-test](https://github.com/88gm/mcp-server-test)** `tools + MCP`<br>Servidores MCP em TypeScript, incluindo consulta a PostgreSQL e SQLite.
- **[estudos-sdd-openrouter](https://github.com/88gm/estudos-sdd-openrouter)** `spec` `rules` `tools`<br>Laboratório de spec-driven development: um agente com rules e tools próprias, rodando via OpenRouter.

## Como cheguei aqui

<p>
<picture>
  <source media="(max-width: 700px)" srcset="assets/trace-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/trace-dark.svg">
  <img src="assets/trace-light.svg" width="100%" alt="Minha carreira em formato de trace. Target Work, estágio e júnior fullstack, 2019 a 2020. CPQi, analista em pagamentos do BTG Pactual, 2020 a 2022. CI&T, fullstack, a partir de 2022. CI&T, analista de sistemas sênior, a partir de 2024. CI&T, AI Engineer, 2026 até hoje. Certificações em 2026: AI para Devs e Claude Certified Architect.">
</picture>
</p>

## Me instale

Se eu fosse uma skill, o `SKILL.md` seria este:

```yaml
---
name: gabriel-marques
description: >
  Leva agente de IA da demo à produção. Use quando a conversa envolver harness,
  MCP, evals, spec-driven development ou IA no ciclo de desenvolvimento, mesmo
  que a pessoa só diga "queria botar uma IA aqui".

agentes:    [Claude Code, Claude API, MCP, Arize Phoenix, OpenTelemetry, OpenRouter, Spec Kit]
linguagens: [C#, TypeScript, Python, SQL]
aplicação:  [.NET, Angular, React, Node.js]
nuvem:      [AWS Lambda, SQS, SNS, Docker, Kubernetes, GitHub Actions]
monitoria:  [Datadog, Grafana, CloudWatch]
idiomas:    [português, inglês, espanhol básico]

regras:
  - Spec antes de código.
  - Sem medir, não dá para melhorar.
  - Tool que falha aparece no trace.
---
```

Para invocar, é só [me chamar no LinkedIn](https://www.linkedin.com/in/88gmss/).

## `/compact`

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/88gm/88gm/output/github-contribution-grid-snake-dark.svg">
  <img src="https://raw.githubusercontent.com/88gm/88gm/output/github-contribution-grid-snake.svg" width="100%" alt="Cobrinha percorrendo e comendo o gráfico de contribuições do último ano">
</picture>
</p>

<sub>Um ano de commits sendo compactado para caber na janela de contexto.</sub>
