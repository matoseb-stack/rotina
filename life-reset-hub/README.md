# Life Reset Hub

App web responsivo de **rotina, mudança de vida e performance pessoal**: rotina do dia com horários e lembretes, hábitos,
estudos com cronômetro Pomodoro e acesso direto ao [Logic Academy](https://logicacademy.web.app), treinos com semana
planejada, cardio e modelos prontos, alimentação com água, macros e **estimativa de calorias por foto com IA**, sono,
humor/diário, peso e um resumo semanal com conquistas.

A identidade visual e a navegação seguem o Logic Academy: neutros "zinco", destaque ciano `#00e5ff`, fonte Geist,
"tema preto", barra lateral em seções recolhíveis no computador e, no celular, barra inferior com 4 atalhos + **Mais**
(abre a gaveta com o menu completo).

- **Stack:** Vite + React 19 + TypeScript + Tailwind CSS v4 + Zustand + React Router
- **IA:** Claude (Anthropic SDK), com saída estruturada (JSON validado com Zod)
- **Bases nutricionais:** Open Food Facts (sem chave) e USDA FoodData Central
- **Fotos dos exercícios:** [free-exercise-db](https://github.com/yuhonas/free-exercise-db) (domínio público)
- **Dados:** salvos no `localStorage` do navegador (com exportar/importar backup em Perfil)

## Funcionalidades

| Aba | O que tem |
| --- | --- |
| **Triagem** | Fluxo inicial em 5 etapas (você, estudos, treinos, alimentação, resumo). Calcula metabolismo (Mifflin-St Jeor), calorias, macros e meta de água; sugere um modelo de treino. Editável a qualquer momento em **Perfil**. |
| **Início** | Resumo do dia: próximas tarefas da rotina, hábitos de hoje, sono/humor, treino, água, estudo, calorias/macros e % de metas cumpridas. |
| **Rotina do dia** | Tarefas com horário, duração, categoria e dias de repetição; linha do tempo por manhã/tarde/noite, "agora", "a seguir" e atrasadas; navegação entre dias; rotina sugerida a partir da triagem; lembrete no horário. |
| **Hábitos** | Meta diária (ex.: 10 páginas), dias da semana, contador, sequência (🔥), últimos 7 dias e mapa de calor de 12 semanas. |
| **Sono e humor** | Registro de horário de dormir/acordar e qualidade, meta de sono, média, regularidade e débito da semana; check-in de humor e energia, sentimentos, gratidão e diário. |
| **Progresso** | Pontuação da semana e comparação com a anterior (estudo, treinos, água, hábitos, rotina, sono, calorias, humor), conquistas e evolução de peso/cintura com peso-meta. |
| **Estudos** | Botão de conexão direta com o **Logic Academy** (`logicacademy.web.app`), cronômetro Pomodoro global (foco + pausa, continua ao trocar de página e aparece em miniatura na lateral) que registra a sessão, metas diária/semanal, sequência de dias, gráfico da semana, checklist de metas e histórico. |
| **Treinos** | **Semana** (dias de treino e descanso explícito, concluir treino/cardio), **Meus treinos** (montagem com séries, repetições e descanso), **Exercícios** (51 exercícios com nome correto, foto demonstrativa animada e execução passo a passo, postura e pontos de atenção), **Corrida e cardio** (12 opções para encaixar nos dias) e **Modelos** (PPL, Upper/Lower, ABC, Full Body, Emagrecimento, Rumo aos 5 km, Em casa). |
| **Alimentação** | **Água** (adição rápida, valor personalizado, quanto falta, ritmo ideal por horário e dicas), **Macros e refeições** (calorias/proteínas/carboidratos/gorduras vs. meta), **Foto com IA** (estimativa por item, porções editáveis e consulta automática de produtos embalados no Open Food Facts/USDA) e **Bases nutricionais** (busca por nome ou código de barras). |

**Lembretes** (Perfil → Lembretes): notificações de água a cada X minutos dentro do horário acordado, das tarefas da rotina
no horário e do fim do foco/pausa (com som). Funcionam com o app aberto em uma aba ou instalado na tela inicial.

Tema **claro / preto / automático** salvo no aparelho.

## Estrutura

```
life-reset-hub/
├── api/                    # Funções serverless (Vercel): /api/analyze-food, /api/usda, /api/health
├── server/
│   ├── handlers.ts         # Handlers Request → Response (usados pela Vercel e pelo dev server)
│   └── devApi.ts           # Plugin do Vite que expõe /api/* no `npm run dev`
├── src/
│   ├── components/         # UI base (Card, Button, Modal, ProgressRing…), layout e botão do Logic Academy
│   ├── data/               # Catálogo de exercícios, cardio e modelos de treino
│   ├── lib/
│   │   ├── ai/             # Schema, chamada ao Claude e cliente do navegador
│   │   ├── nutrition/      # Open Food Facts e USDA
│   │   └── calc.ts         # Metabolismo, calorias, macros e água
│   ├── pages/              # Início, Triagem, Estudos, Treinos, Alimentação, Perfil
│   ├── store/              # Estado persistente (Zustand)
│   ├── theme/              # Tema claro/escuro
│   └── index.css           # PALETA DE CORES (tokens claro/escuro)
└── .env.example
```

## Cores

Todas as cores ficam em **`src/index.css`**, em `:root` (claro) e `.dark` (escuro): primária, secundária, fundo,
superfícies/cards, textos, estados (sucesso, alerta, erro) e metas (água, proteína, carboidrato, gordura, calorias).
Troque os valores hexadecimais ali e o app inteiro acompanha.

## Rodar localmente

Requisitos: Node.js 20 ou mais novo.

```bash
cd life-reset-hub
npm install
cp .env.example .env.local
npm run dev
```

Abra http://localhost:5173. As rotas `/api/*` já funcionam no `npm run dev` (lendo o `.env.local`).

Outros comandos:

```bash
npm run build      # checa os tipos e gera dist/
npm run preview    # serve o dist/ (sem as rotas /api)
npm run typecheck
```

## Variáveis de ambiente

| Variável | Onde | Para quê |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | servidor | Chave da API da Anthropic usada pela análise de fotos. Crie em https://console.anthropic.com. **Nunca** vai para o navegador. |
| `CLAUDE_MODEL` | servidor | Modelo da análise (padrão `claude-opus-5-5`). |
| `USDA_API_KEY` | servidor | Chave gratuita da USDA FoodData Central (https://fdc.nal.usda.gov/api-key-signup). Sem ela usa `DEMO_KEY`, com limite baixo. |
| `CORS_ORIGIN` | servidor | Origem liberada para chamar a API (padrão `*`). Ex.: `https://matoseb-stack.github.io`. |
| `VITE_LOGIC_ACADEMY_URL` | build | Link do Logic Academy (padrão `https://logicacademy.web.app`). O usuário também pode trocar na triagem/Perfil. |
| `VITE_API_BASE_URL` | build | URL da API quando o site e a API estão em domínios diferentes (ex.: site no GitHub Pages, API na Vercel). |
| `BASE_PATH` | build | Caminho base do site (ex.: `/rotina/life-reset-hub/` no GitHub Pages). |

Sem servidor, a análise por foto também pode usar uma **chave pessoal** digitada em *Perfil → Inteligência Artificial*
(fica só naquele navegador). É prático para uso pessoal, mas a chave fica exposta no aparelho; prefira a chave no servidor.

A análise usa o recurso de *fallback* do lado do servidor da Anthropic: se o modelo principal recusar uma imagem, a API
tenta automaticamente um modelo alternativo na mesma chamada.

## Produção

### Opção A: Vercel (site + API no mesmo domínio, recomendado)

1. Importe o repositório na Vercel e defina **Root Directory** = `life-reset-hub`.
2. Em *Settings → Environment Variables*, adicione `ANTHROPIC_API_KEY` (e, se quiser, `USDA_API_KEY`, `VITE_LOGIC_ACADEMY_URL`).
3. Deploy. O `vercel.json` já define build (`npm run build`) e saída (`dist`); a pasta `api/` vira funções serverless.

### Opção B: GitHub Pages (site) + Vercel (API)

O workflow `.github/workflows/life-reset-hub.yml` publica o site em `https://<usuário>.github.io/rotina/life-reset-hub/`
a cada push na `main` que altere `life-reset-hub/`. Para a IA funcionar ali:

1. Faça o deploy da Opção A (é o que fornece a API) e anote a URL, ex.: `https://life-reset-hub.vercel.app`.
2. No GitHub: *Settings → Secrets and variables → Actions → Variables*, crie `LRH_API_BASE_URL` com essa URL
   (e, opcionalmente, `LRH_LOGIC_ACADEMY_URL`).
3. Na Vercel, defina `CORS_ORIGIN=https://<usuário>.github.io`.

Também é possível colar a URL da API em *Perfil → Inteligência Artificial* sem rebuild.

## Observações

- Estimativas de calorias, porções e metas são aproximadas e não substituem um nutricionista ou educador físico.
- O Open Food Facts é uma base colaborativa; confira o rótulo sempre que possível.
