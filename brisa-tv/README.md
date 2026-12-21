# Brisa TV

Tela inicial para TV, feita para controle remoto. Roda em **Android TV ou Google TV** (Android 5 ou mais novo).
O histórico com imagens está em [ATUALIZACOES.md](ATUALIZACOES.md).

O app organiza e abre os streamings, mas cada um continua sendo o app oficial, com a sua assinatura.

## Onde o pendrive funciona

| Sua TV | O que fazer |
|---|---|
| Já tem Android TV ou Google TV | Pendrive direto na TV |
| Não é smart, ou é smart com outro sistema | Pendrive em uma TV Box Android TV/Google TV **com porta USB**, ligada no HDMI |

Uma TV sem Android não instala este app: o USB dela só lê fotos, vídeos e músicas.

## Instalar pelo pendrive

1. Copie `pendrive/BrisaTV-1.0.apk` para o pendrive (formato FAT32 ou exFAT).
2. No aparelho, instale um gerenciador de arquivos pela Play Store, como o *File Commander* ou o *X-plore*.
3. Coloque o pendrive, abra o gerenciador e escolha o arquivo `BrisaTV-1.0.apk`.
4. Se aparecer o aviso de fontes desconhecidas, permita para o gerenciador e volte.
5. Escolha **Instalar** e depois **Abrir**.

Para atualizar, repita com o arquivo novo por cima; seus ajustes ficam guardados.

## Gerar o APK

Precisa de JDK 17+ e do Android SDK 35.

```bash
cd brisa-tv
./gradlew testDebugUnitTest assembleRelease
```

A chave de assinatura não está no repositório, que é público. Coloque `brisatv.jks` e `assinatura.properties` nesta
pasta antes de gerar. Sem a mesma chave, o Android recusa a atualização e é preciso desinstalar a versão anterior.

Em cada versão nova: aumente `versionCode` e `versionName` em `app/build.gradle.kts`, acrescente a versão em
`NovidadesActivity.java` e em `ATUALIZACOES.md`, e copie o APK para `pendrive/`.

## Dados

Tempo e busca de cidades: [Open-Meteo](https://open-meteo.com/). Bolsa e dólar: Painel de Investimentos deste
repositório.
