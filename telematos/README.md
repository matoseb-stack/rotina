# TeleMatos

Grava as voltas que você dá no PS5, deixa comparar uma com a outra, no estilo do Garage61, e fala com você na corrida.
Roda no Linux, abre no navegador e guarda tudo no seu computador. Nada vai para a internet, a não ser que você peça uma busca ou ligue o `--ia`.
Usa só a biblioteca padrão do Python (3.9 ou mais novo).

- Grava sozinho cada volta completa: tempo, velocidade, acelerador, freio, marcha, giro e traçado.
- Reconhece a pista pelo traçado. Você escolhe o nome uma vez.
- No GT7, já sabe o nome de quase 600 carros e guarda as modificações de cada um.
- Compara até quatro voltas metro a metro, com o traçado de cada uma no mapa, e mostra em que curva você ganhou ou perdeu tempo.
- Recomenda o que melhorar, com base nas suas voltas, nas de outros pilotos e, se você pedir, na internet.
- Fala a língua do automobilismo: trail braking, ápice, retomada e ponta-taco.
- Abre no celular, pelo Wi-Fi de casa.
- Filtra a lista por piloto, data, tempo, combustível e modificações, e guarda seus filtros.
- Mostra recordes por pista e carro, sessões com média e consumo, e um painel ao vivo.
- Tem uma aba para cada jogo, tema claro e escuro.
- Exporta qualquer volta em CSV.
- Tem um engenheiro de corrida que fala com você durante a prova.

## O que funciona em cada jogo

| | Gran Turismo 7 | F1 23, 24, 25 e temporada 2026 | ACC e Assetto Corsa |
|---|---|---|---|
| De onde vêm os dados | telemetria | telemetria | você anota os tempos |
| Gráficos, traçado e curva a curva | sim | sim | não |
| Avisos de onde frear | sim | sim | não |
| Tempos de volta salvos | sozinho | sozinho | anotados na página |
| Recomendações das suas voltas | curva a curva | curva a curva | só pela regularidade dos tempos |
| Voltas de outros pilotos | por arquivo | o rival do Contra o Relógio, ou por arquivo | você anota o tempo |
| Recomendações da internet | sim | sim | sim |
| Posição e líder | lendo a tela | sim, com o nome dos pilotos | lendo a tela |

Não encontramos telemetria do ACC e do Assetto Corsa no PS5: as que existem são só para PC.

## Instalar

```bash
git clone https://github.com/matoseb-stack/rotina.git && cd rotina/telematos && ./instalar.sh
```

O instalador baixa também a voz do engenheiro, uns 95 MB. Para ficar sem ela, use `./instalar.sh --sem-voz`.

Para atualizar, rode `git pull` na pasta e o `./instalar.sh` de novo. As voltas salvas ficam, inclusive as de quando o programa se chamava Voltas GT7.

## Usar

1. Abra **TeleMatos** no menu de programas.
2. Prepare o jogo:
   - **Gran Turismo 7:** escreva o IP do PS5 em **Ajustes** (no console: Configurações → Rede → Status da conexão).
   - **F1:** nas configurações de telemetria do jogo, ligue a telemetria UDP e use o IP do computador, que aparece na
     página, a porta 20777 e a taxa de 60 Hz. O formato deve ser de 2023 a 2026.
   - **ACC e Assetto Corsa:** na aba do jogo, escreva a pista, o carro e o tempo de cada volta.
3. Dirija. No GT7 e no F1, a volta aparece na lista quando você cruza a linha de chegada.

Deixe a página aberta enquanto joga; ela pode ficar atrás de outras janelas. Ao fechá-la, o TeleMatos para por completo em
uns 10 segundos: gravação, engenheiro, leitura da tela e a janela da tela do PS5 aberta por ele. As voltas salvas ficam.
Se a página estiver aberta também no celular, ele só para depois que você fechar lá (até 2 minutos depois).

Para conhecer sem o PS5, com voltas de mentira que não se misturam às suas:

```bash
~/.local/bin/telematos --simular
```

Se o [tela-ps5](../tela-ps5) estiver instalado, aparece o botão **Ver tela do PS5**.
O pareamento é feito em **Ajustes → Tela do PS5**: você entra na conta no site da Sony, escreve o IP e o número que o PS5
mostra, e o TeleMatos roda os comandos. Ele não vê a sua senha nem guarda o código da conta.

## As seções

| Seção | O que tem |
|---|---|
| Início | última sessão, seus últimos 7 dias e a atividade recente |
| Voltas | todas as voltas, com filtros. Clique em uma para analisar ou marque até quatro da mesma pista |
| Análise | mapa com as linhas, distância entre elas, diferença de tempo, velocidade, pedais, marcha e giro |
| Recomendações | o que melhorar na pista e no carro da volta aberta em Análise |
| Recordes | seu melhor tempo em cada pista com cada carro |
| Sessões | voltas seguidas, com média, variação e combustível por volta |
| Ao vivo | mapa, seu carro, o engenheiro e as perguntas prontas para ele. No F1, também a classificação, os tempos e os pneus de todos |
| Garagem | pistas, carros e modificações |
| Ajustes | IP do PS5, engenheiro, celular, tema e unidades |

**Parar ao vivo**, no alto da página, para tudo de uma vez: gravação de voltas, engenheiro e leitura da tela. Clique em
**Voltar ao vivo** para continuar. A volta em andamento não é salva, e o programa sempre abre ao vivo.

Na Análise, arraste sobre um gráfico para aproximar e clique duas vezes para voltar. **Anotar na pista** guarda um
lembrete num ponto do traçado. Os três setores são partes iguais da pista, e a faixa cinza do mapa é só um guia: os jogos
não informam os setores oficiais nem as bordas.

A organização das telas segue a do Garage61, mas o programa não tem ligação com ele: o código, o desenho e os textos são
próprios. Ficam de fora as partes que dependem do servidor deles ou do iRacing, como equipes, banco público de voltas e rating.

## Pistas, carros e modificações

Ficam em **Garagem**. No GT7, a lista já traz 597 carros e 133 traçados de pista, contando os invertidos, até a versão
1.73 do jogo (dezembro de 2026). Em **Voltas**, todos aparecem nas listas de escolha.

- **Adicionar pista ou carro:** em qualquer jogo. Serve para o que ainda não está na lista, como um carro recém-lançado.
- **Modificações (só no GT7):** escolha o carro, preencha as peças e os ajustes que você instalou e clique em
  **Salvar e usar**. Dá para ter vários conjuntos por carro. As voltas seguintes ficam marcadas com o conjunto em uso, e
  as recomendações mostram a melhor volta com cada um. A busca com a IA também recebe essa lista.

O GT7 não informa as peças, então o programa não as descobre sozinho. Os nomes das peças foram escritos de memória e
podem diferir um pouco dos do jogo. O que faltar vai em "Outras peças e ajustes".

## Recomendações

Ficam em **Recomendações**, para a pista e o carro da volta aberta em Análise. No ACC e no Assetto Corsa, em **Voltas**:

- **Desenho da pista:** feito com o traçado gravado, com o número de cada curva citada nas dicas, as freadas em vermelho e,
  em azul, as curvas onde você mais perde tempo. Abaixo dele, o número das voltas analisadas. Só no GT7 e no F1.
- **Das suas voltas:** compara até 8 voltas recentes com a melhor e mostra onde você perde mais tempo e o que fazer.
  É calculado no seu computador, de graça.
- **Do que o carro sentiu:** roda travada, patinação, rodas fora da pista, troca tardia, pneus e forças em G, em mais da
  metade das últimas três voltas. Se a peça estiver anotada no conjunto em uso, sugere também o ajuste.
- **Onde frear:** uma tabela com o melhor ponto de cada curva (veja abaixo).
- **Da internet:** os links do YouTube e do Google são grátis. O botão **Buscar com a IA** pesquisa guias da pista e
  ajustes do carro, resume e mostra as fontes. O resultado fica salvo.

A busca com a IA precisa da chave da API, que não é gravada em arquivo:

```bash
read -rsp "Chave da API: " ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY && ~/.local/bin/telematos
```

Ela só acontece quando você clica. É paga: até 4 pesquisas (US$ 0,01 cada) mais o texto lido e escrito. Vão para a
Anthropic o jogo, a pista, o carro, seu melhor tempo as médias por curva, os pontos de frenagem, o conjunto de modificações e as recomendações já dadas. Confira as dicas nas fontes: a IA pode errar.

- **Onde os guias mandam frear:** placas e marcos de 23 traçados do GT7, tirados de guias públicos, com o link de cada um.
  Foram resumidos a partir de buscas na internet, não dizem de que carro são e podem ter erro: confira na fonte.

### Freada por carro e por modificação

As recomendações e os avisos usam só as voltas do mesmo carro com o conjunto de modificações em uso. Se você trocar de
conjunto, os pontos antigos servem de ponto de partida, com um aviso, até a primeira volta boa com o novo. Além disso, o
"Freia!" sai antes se você chegar à curva mais rápido que na volta de referência, e depois se chegar mais devagar.

## Tipo de corrida (GT7)

O GT7 não informa se a corrida é de lobby, diária ou do modo Sport. O TeleMatos descobre assim, do mais para o menos certo:

1. **Você escolhe** em **Ao vivo → Tipo de corrida**.
2. **Leitura da tela**, se estiver ligada: a IA olha até 3 vezes o menu antes da corrida. É paga.
3. **Corrida diária:** anote as da semana em **Ajustes**. Ele reconhece quando o número de voltas e a pista ou a categoria
   batem. Um lobby igual à corrida diária seria confundido com ela.
4. Sem nada disso, diz só **Corrida** ou **Treino ou contra o relógio**.

O tipo fica salvo em cada volta e dá para filtrar por ele. Com **Ajustes bloqueados (BoP)**, as voltas não contam para o
seu conjunto de modificações.

## Perguntar ao engenheiro

Em **Ao vivo**, toque em uma das 9 perguntas ou aperte o número dela no teclado: como melhorar a volta, onde você perde
tempo, a próxima freada, pneus, combustível, última volta, posição, voltas que faltam e repetir. A resposta sai em voz alta,
é calculada no seu computador e não usa IA.

## Termos técnicos

- **Trail braking:** o programa mede onde você solta o freio em cada curva. Se a volta mais rápida soltava mais perto do
  ápice, ele diz quantos metros estender.
- **Ponta-taco:** marque "Dirijo este carro com embreagem" (só no GT7). Ele conta as reduções feitas freando sem um toque
  no acelerador e avisa no fim da volta. O jogo não informa o tipo de câmbio, por isso você marca.

## O que a telemetria informa

Além do que já aparece nos gráficos, no GT7: forças em G, deslize de cada roda, suspensão, temperatura dos pneus, volante,
quanto o ABS e o controle de tração agiram, turbo, pressão do óleo, tanque, rotação de troca, marcha sugerida, relações
do câmbio, altura, rodas fora do asfalto e categoria. Tudo em **Ao vivo**; em **Análise**, os botões de **Mais medidas**
ligam os gráficos. O F1 envia uma parte. As voltas antigas não têm esses dados.

O GT7 **não** informa as peças instaladas: elas continuam sendo anotadas por você. Também não informa o nome da pista, mas o
TeleMatos a reconhece pelo formato do traçado quando você completa a primeira volta. Ele conhece 130 das 133 pistas; faltam
Nurburgring Nordschleife Tourist Layout e Special Stage Route X 400 e 1000. Spa 24h aparece como Spa, porque o asfalto e a
linha de chegada são os mesmos. Um nome que você escreveu nunca é trocado.

## Voltas de outros pilotos

### Recorde do GT7

O jogo não deixa baixar os recordes, mas envia a telemetria quando você assiste ao replay de um deles:

1. No GT7, abra a classificação do contra o relógio da pista.
2. No TeleMatos, em **Recomendações**, clique em **Gravar recorde**.
3. No PS5, passe o replay do primeiro colocado, com o mesmo carro que você usa, até o fim da volta.

A volta fica salva com o nome do piloto, nunca como sua, e a gravação desliga sozinha. A partir daí, a tabela **Onde frear**
e o engenheiro usam também os pontos dele. Isso foi testado com um replay simulado, ainda não com um PS5.

### Arquivos

- **Gran Turismo 7:** em **Voltas**, clique em **Importar volta de outro piloto** e abra o CSV que um amigo baixou no TeleMatos dele, ou o arquivo
  JSON de uma volta do [TRACE](https://github.com/ransh2014/gt7telemtrace) ou do
  [GT7 Datalogger](https://github.com/jbhoorasingh/gt7-datalogger). O fantasma baixado do ranking do TRACE não serve:
  ele vem sem o traçado da pista.
- **F1:** no Contra o Relógio, escolha um rival na classificação do jogo. A volta dele é gravada quando você dá a sua.
  Se você cruzar a linha antes dele, ela não é salva.
- **ACC e Assetto Corsa:** escreva o nome do piloto ao anotar o tempo.

Elas ficam na lista com o nome do piloto e nunca contam como a sua melhor volta.

## No celular

Em **Ajustes**, clique em **Usar no celular** e abra no celular o endereço que aparece. No menu do navegador, escolha "Adicionar à tela
inicial". O computador precisa ficar ligado, com o TeleMatos aberto, e no mesmo Wi-Fi.
Marque "Falar neste celular" para ouvir o engenheiro por ele, com a tela acesa.

O endereço tem um código: quem o tiver, na sua rede, pode ver e apagar voltas. **Desligar o acesso pelo celular** cancela
o código. Use só numa rede de confiança, porque a conexão não é criptografada.

## Engenheiro de corrida

Ele avisa sobre combustível, última volta e temperaturas. A partir da segunda volta, acompanha curva a curva contra a
sua melhor volta: antes da freada diz o que mudar ("Curva 6: freie uns 25 metros mais cedo") e depois da curva diz quanto
você ganhou ou perdeu. No fim da volta, compara com a melhor e com a anterior.
As mensagens também aparecem na página.

### Onde frear

Cada freada é **forte** (pedal a 75% ou mais), **média** ou **leve** (abaixo de 45%), **em linha reta** ou **já virando**. O
engenheiro diz isso antes da curva, e na hora fala "Freia!" ou "Freia leve!".

Alguns segundos antes da curva ele diz o ponto ("Curva 6: freie 120 metros antes do ápice, terceira marcha") e, meio
segundo antes dele, "Freia!". Se você já estiver no freio, ele não fala.

O melhor ponto é o da passagem mais rápida por aquela curva, entre a sua melhor volta, as quatro mais recentes e a do
rival mais rápido, sempre com o mesmo carro, no mesmo jogo. Precisa de uma volta salva na pista com aquele carro.
No ACC e no Assetto Corsa não há telemetria no PS5, então não dá para saber onde o carro está: lá os pontos só vêm da
busca da IA na internet, quando as páginas trazem.

### Volta reiniciada

Se o carro reaparece em um ponto por onde já passou, ou no grid, o TeleMatos entende que você reiniciou a volta, na primeira
vez ou na décima. O engenheiro avisa, conta as tentativas feitas do mesmo ponto e retoma as dicas dali. O que veio antes não
se mistura com a volta nova, e ela só é salva se for inteira, conferida com o tempo oficial do jogo. Não contam como
reinício: passar normalmente pelo mesmo lugar, pausar, ser reposto na pista depois de sair dela (menos de 150 metros atrás) e
o botão do F1 que volta no tempo.

### A voz

É a [Piper](https://github.com/rhasspy/piper), uma voz neural que roda no seu computador, sem internet e de graça. Em
**Ajustes** dá para ouvir e trocar. A feminina, Dii, só pode ser usada para fins não comerciais. Só há programa para
computadores de 64 bits. A voz robótica do sistema (`espeak-ng`) só é usada se nenhuma natural estiver instalada.
No celular, **Falar neste celular** toca a mesma voz, gerada no computador.

- **Corrida por tempo:** o jogo não informa a duração. Escreva os minutos em Ajustes. Em corrida por voltas, deixe 0.
- **Limites de temperatura:** são estimativas, no topo de `engenheiro.py`. Ajuste e rode o `./instalar.sh` de novo.
- **Só o resumo da volta:** desmarque "Dicas curva a curva".
- **Só texto:** desmarque "Falar em voz alta" ou use `--mudo`.

Com `--ia`, a Claude escreve o comentário de cada volta e as dicas das curvas. Se ela falhar ou demorar, valem os textos
padrão. É pago por uso, e os números da volta são enviados à Anthropic. A chave não é gravada em arquivo: cole quando o terminal pedir.

```bash
read -rsp "Chave da API: " ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY && ~/.local/bin/telematos --ia
```

### Ultrapassagens e líder (leitura da tela, começa desligada)

No F1, tudo isso vem da telemetria: não precisa de IA nem de fotos.

No GT7, a telemetria não traz os adversários, e no ACC e no Assetto Corsa não há telemetria. Mas a imagem mostra a sua posição e as distâncias. Com **Ver a tela do PS5** marcado, em Ajustes, o
[tela-ps5](../tela-ps5) tira fotos da tela e a Claude lê esses números. Abra o programa com a chave da API:

```bash
read -rsp "Chave da API: " ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY && ~/.local/bin/telematos
```

Marque **Ver a tela do PS5**, clique no botão **Ver tela do PS5**, no alto, e deixe a janela aberta durante a corrida.
Para já abrir com a leitura ligada, use `--ia --ver-tela`.

- A leitura é feita a cada 8 segundos, então o aviso de posição chega com alguns segundos de atraso.
- A distância do líder só é dita quando o jogo a mostra. O que não estiver na tela ele não fala.
- Uma posição ganha pode ser ultrapassagem ou parada do adversário no box: ele diz só que você ganhou a posição.
- As fotos da tela são enviadas à Anthropic, com o que estiver aparecendo nela. No GT7, só com o carro na pista.
- Elas não ocupam o disco: cada foto fica na memória RAM por menos de um segundo e é apagada.
  Só depois disso a posição e os tempos são salvos. Se a foto não puder ser apagada, nada dela é lido nem salvo.
- No ACC e no Assetto Corsa, o tempo da volta é salvo depois de aparecer igual em duas leituras. Nos menus, a leitura
  passa a ser a cada 30 segundos. Feche a tela do PS5 quando parar de jogar.
- São até 450 leituras pagas por hora. Com `--economica`, a leitura usa um modelo mais barato.

## Onde ficam os resultados

Em `~/.local/share/telematos/voltas.db`. Com o programa encerrado, esta é uma cópia de segurança:

```bash
cp ~/.local/share/telematos/voltas.db ~/telematos-copia.db
```

## Limites

- Ainda não foi testado com um PS5 real. O protocolo do GT7 não é oficial e pode mudar com atualizações.
- Só voltas inteiras são salvas. Entrar no meio, reiniciar ou perder a rede por mais de meio segundo descarta a volta.
- O GT7 não informa a pista, só o número do carro. Os nomes dos carros e das pistas vêm do
  [gt7info](https://github.com/ddm999/gt7info), de Daniel Lee; SUGO e Autumn Ring foram incluídas à mão. Carro mais novo que a lista aparece só com o número.
- O GT7 também envia telemetria em replays, e o programa não sabe a diferença: encerre-o antes de assistir a um.
- Só um programa por vez pode receber a telemetria. Não use junto com o antigo `engenheiro.py`.
- Não há um banco público de voltas: as de outros pilotos vêm por arquivo ou pelo rival do F1.
- A gravação do rival do F1 segue a especificação do jogo, mas ainda não foi testada com o jogo real.

## Testes

```bash
python3 -m unittest -v teste_telematos teste_engenheiro teste_f1 teste_treino teste_rivais teste_garagem teste_medidas teste_pistas teste_reinicio teste_presenca teste_parear teste_corrida
```
