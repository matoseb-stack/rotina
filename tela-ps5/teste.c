// Testa tudo que não depende do PS5: chaves no disco, decodificação de vídeo e de áudio, e desenho na janela.
// Uso: tela-ps5-teste VIDEO.h264   (vídeo todo vermelho, com um quadro por pacote)
#define main main_do_programa
#include "tela.c"
#undef main

#include <opus/opus.h>

#define CONFERIR(c) do { if(!(c)) { fprintf(stderr, "FALHOU %s:%d: %s\n", __FILE__, __LINE__, #c); exit(1); } } while(0)

static void testar_chaves(void)
{
	Pareamento a = { .ip = "192.168.0.50", .registro = "abc12345" }, b = { 0 };
	for(int i = 0; i < 16; i++)
		a.chave[i] = (uint8_t)(i * 17);
	CONFERIR(!carregar(&b));
	CONFERIR(salvar(&a) && carregar(&b) && !memcmp(&a, &b, sizeof(a)));
	char caminho[1024];
	struct stat st;
	CONFERIR(caminho_chaves(caminho, sizeof(caminho)) && !stat(caminho, &st) && (st.st_mode & 0777) == 0600);
	FILE *f = fopen(caminho, "w");
	fputs("192.168.0.50\nzz\n", f);
	fclose(f);
	CONFERIR(!carregar(&b));
}

static void testar_video(Tela *t, const char *arquivo)
{
	size_t n;
	uint8_t *dados = SDL_LoadFile(arquivo, &n);
	CONFERIR(dados && abrir_video(t, 60));

	// Separa por quadro, como o PS5 entrega.
	AVCodecParserContext *sep = av_parser_init(AV_CODEC_ID_H264);
	int enviados = 0, desenhados = 0;
	uint8_t *p = dados;
	uint32_t inicio = SDL_GetTicks();
	for(;;)
	{
		uint8_t *pacote;
		int tam;
		int lidos = av_parser_parse2(sep, t->video.codec_context, &pacote, &tam, p, (int)n, 0, 0, 0);
		p += lidos;
		n -= lidos;
		if(tam)
		{
			uint8_t *buf = calloc(1, tam + AV_INPUT_BUFFER_PADDING_SIZE);
			memcpy(buf, pacote, tam);
			CONFERIR(chiaki_ffmpeg_decoder_video_sample_cb(buf, tam, 0, false, &t->video));
			free(buf);
			enviados++;
		}
		SDL_Event ev;
		while(SDL_PollEvent(&ev))
			if(ev.type == t->evento && ev.user.code == AVISO_QUADRO)
			{
				novo_quadro(t);
				desenhados++;
			}
		if(!n && !tam)
			break;
	}
	uint32_t ms = SDL_GetTicks() - inicio;
	CONFERIR(enviados > 10 && desenhados > 10 && t->textura);

	desenhar(t);
	uint8_t px[4];
	SDL_Rect meio = { 640, 360, 1, 1 };
	SDL_RenderCopy(t->pincel, t->textura, NULL, NULL);
	CONFERIR(!SDL_RenderReadPixels(t->pincel, &meio, SDL_PIXELFORMAT_RGBA32, px, 4));
	printf("video: %d quadros em %u ms, cor no meio = %d,%d,%d\n", enviados, ms, px[0], px[1], px[2]);
	CONFERIR(px[0] > 235 && px[1] < 20 && px[2] < 20);
	av_parser_close(sep);
	SDL_free(dados);
}

static void testar_audio(Tela *t)
{
	int erro;
	OpusEncoder *enc = opus_encoder_create(48000, 2, OPUS_APPLICATION_AUDIO, &erro);
	int16_t pcm[480 * 2] = { 0 };
	uint8_t pacote[4000];
	int tam = opus_encode(enc, pcm, 480, pacote, sizeof(pacote));
	CONFERIR(tam > 0);
	chiaki_opus_decoder_init(&t->audio, &t->log);
	chiaki_opus_decoder_set_cb(&t->audio, ao_abrir_som, ao_ter_som, t);
	ChiakiAudioSink s;
	chiaki_opus_decoder_get_sink(&t->audio, &s);
	ChiakiAudioHeader h;
	chiaki_audio_header_set(&h, 2, 16, 48000, 480);
	s.header_cb(&h, s.user);
	CONFERIR(t->som);
	SDL_PauseAudioDevice(t->som, 1); // a fila só cresce; o limite de atraso tem de segurar
	uint32_t maior = 0;
	for(int i = 0; i < 100; i++) // 1 segundo de som
	{
		s.frame_cb(pacote, tam, s.user);
		uint32_t fila = SDL_GetQueuedAudioSize(t->som);
		maior = fila > maior ? fila : maior;
	}
	printf("audio: fila maxima = %u ms\n", maior / t->bytes_por_ms);
	CONFERIR(maior > 0 && maior <= (ATRASO_MAX_AUDIO_MS + 10) * t->bytes_por_ms);
	opus_encoder_destroy(enc);
	chiaki_opus_decoder_fini(&t->audio);
}

int main(int argc, char **argv)
{
	static Tela t;
	CONFERIR(argc == 2);
	t.foto = "/tmp/tela-ps5-teste.jpg";
	CONFERIR(!fclose(fopen(t.foto, "w")) && !chmod(t.foto, 0600)); // pede uma foto
	chiaki_log_init(&t.log, CHIAKI_LOG_ERROR, chiaki_log_cb_print, NULL);
	testar_chaves();
	CONFERIR(!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) && abrir_janela(&t, 1280, 720));
	testar_video(&t, argv[1]);
	struct stat st;
	CONFERIR(!stat(t.foto, &st) && st.st_size > 1000 && (st.st_mode & 0777) == 0600);
	CONFERIR(!pediram_foto(t.foto)); // já tirou: não tira outra
	unlink(t.foto);
	CONFERIR(!pediram_foto(t.foto)); // sem pedido, sem foto
	testar_audio(&t);
	chiaki_ffmpeg_decoder_fini(&t.video);
	fechar(&t);
	SDL_Quit();
	printf("Tudo certo.\n");
	return 0;
}
