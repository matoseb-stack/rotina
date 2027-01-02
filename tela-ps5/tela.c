// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL
//
// Mostra a tela do PS5 numa janela do Linux. Só vídeo e som.
// O protocolo do Remote Play vem da biblioteca do chiaki-ng.

#include <chiaki/base64.h>
#include <chiaki/ffmpegdecoder.h>
#include <chiaki/opusdecoder.h>
#include <chiaki/regist.h>
#include <chiaki/session.h>

#include <SDL.h>
#include <libavcodec/avcodec.h>
#include <libavutil/hwcontext.h>

#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define ATRASO_MAX_AUDIO_MS 150
#define INTERVALO_FOTO_MS 250 // de quanto em quanto tempo ver se pediram uma foto

enum { AVISO_QUADRO, AVISO_SENHA, AVISO_FIM };

typedef struct
{
	char ip[256];
	char registro[CHIAKI_SESSION_AUTH_SIZE];
	uint8_t chave[0x10];
} Pareamento;

typedef struct
{
	ChiakiLog log;
	ChiakiSession sessao;
	ChiakiFfmpegDecoder video;
	ChiakiOpusDecoder audio;
	SDL_Window *janela;
	SDL_Renderer *pincel;
	SDL_Texture *textura;
	AVFrame *copia; // quadro trazido da placa de vídeo para a memória
	SDL_AudioDeviceID som;
	uint32_t bytes_por_ms;
	uint32_t evento;
	SDL_atomic_t quadro_pendente;
	const char *foto; // arquivo que o TeleMatos cria vazio para pedir uma foto, ou NULL
	uint32_t foto_ms;
} Tela;

// Mostra um erro. Aberto pelo menu não há terminal: aí vai numa janela.
static void erro(const char *formato, ...)
{
	char texto[512];
	va_list args;
	va_start(args, formato);
	vsnprintf(texto, sizeof(texto), formato, args);
	va_end(args);
	fprintf(stderr, "%s\n", texto);
	if(!isatty(STDERR_FILENO))
		SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Tela do PS5", texto, NULL);
}

/* ---------- chaves do pareamento ---------- */

static bool caminho_chaves(char *saida, size_t tam)
{
	char *pasta = SDL_GetPrefPath("", "tela-ps5");
	if(!pasta)
		return false;
	int n = snprintf(saida, tam, "%schaves", pasta);
	SDL_free(pasta);
	return n > 0 && (size_t)n < tam;
}

static void para_hex(const void *dados, size_t n, char *saida)
{
	for(size_t i = 0; i < n; i++)
		sprintf(saida + i * 2, "%02x", ((const uint8_t *)dados)[i]);
}

static bool de_hex(const char *texto, void *dados, size_t n)
{
	if(strlen(texto) != n * 2)
		return false;
	for(size_t i = 0; i < n; i++)
	{
		unsigned int b;
		if(sscanf(texto + i * 2, "%2x", &b) != 1)
			return false;
		((uint8_t *)dados)[i] = (uint8_t)b;
	}
	return true;
}

static bool salvar(const Pareamento *p)
{
	char caminho[1024], a[33], b[33];
	if(!caminho_chaves(caminho, sizeof(caminho)))
		return false;
	int fd = open(caminho, O_WRONLY | O_CREAT | O_TRUNC, 0600); // só o dono lê
	if(fd < 0)
		return false;
	fchmod(fd, 0600);
	para_hex(p->registro, sizeof(p->registro), a);
	para_hex(p->chave, sizeof(p->chave), b);
	bool ok = dprintf(fd, "%s\n%s\n%s\n", p->ip, a, b) > 0;
	return close(fd) == 0 && ok;
}

static bool carregar(Pareamento *p)
{
	char caminho[1024], a[40], b[40];
	if(!caminho_chaves(caminho, sizeof(caminho)))
		return false;
	FILE *f = fopen(caminho, "r");
	if(!f)
		return false;
	int n = fscanf(f, "%255s %39s %39s", p->ip, a, b);
	fclose(f);
	return n == 3 && de_hex(a, p->registro, sizeof(p->registro)) && de_hex(b, p->chave, sizeof(p->chave));
}

/* ---------- pareamento ---------- */

typedef struct
{
	bool ok;
	Pareamento *p;
} Resultado;

static void ao_registrar(ChiakiRegistEvent *ev, void *dado)
{
	Resultado *r = dado;
	if(ev->type != CHIAKI_REGIST_EVENT_TYPE_FINISHED_SUCCESS)
		return;
	memcpy(r->p->registro, ev->registered_host->rp_regist_key, sizeof(r->p->registro));
	memcpy(r->p->chave, ev->registered_host->rp_key, sizeof(r->p->chave));
	r->ok = true;
}

static int parear(ChiakiLog *log, const char *ip, const char *conta, const char *pin)
{
	Pareamento p = { 0 };
	ChiakiRegistInfo info = { 0 };
	size_t tam = sizeof(info.psn_account_id);

	if(strlen(pin) != 8 || strspn(pin, "0123456789") != 8)
	{
		fprintf(stderr, "O PIN tem 8 números, sem espaço.\n");
		return 1;
	}
	if(chiaki_base64_decode(conta, strlen(conta), info.psn_account_id, &tam) != CHIAKI_ERR_SUCCESS
		|| tam != sizeof(info.psn_account_id))
	{
		fprintf(stderr, "Código da conta inválido. Gere com: tela-ps5-conta\n");
		return 1;
	}
	if(strlen(ip) >= sizeof(p.ip))
	{
		fprintf(stderr, "Endereço do PS5 inválido.\n");
		return 1;
	}
	strcpy(p.ip, ip);
	info.target = CHIAKI_TARGET_PS5_1;
	info.host = ip;
	info.pin = (uint32_t)strtoul(pin, NULL, 10);

	printf("Pareando com o PS5 em %s...\n", ip);
	Resultado r = { false, &p };
	ChiakiRegist regist;
	if(chiaki_regist_start(&regist, log, &info, ao_registrar, &r) == CHIAKI_ERR_SUCCESS)
		chiaki_regist_fini(&regist); // espera terminar
	if(!r.ok)
	{
		fprintf(stderr, "Não pareou. Confira o IP, se o PIN ainda está na tela do PS5 e se a conta é a mesma.\n");
		return 1;
	}
	if(!salvar(&p))
	{
		fprintf(stderr, "Pareou, mas não consegui salvar as chaves no disco.\n");
		return 1;
	}
	printf("Pronto. Agora rode: tela-ps5\n");
	return 0;
}

/* ---------- avisos das threads do chiaki para a janela ---------- */

static bool avisar(Tela *t, int codigo, intptr_t valor)
{
	SDL_Event ev = { 0 };
	ev.type = t->evento;
	ev.user.code = codigo;
	ev.user.data1 = (void *)valor;
	return SDL_PushEvent(&ev) == 1;
}

static void ao_ter_quadro(ChiakiFfmpegDecoder *dec, void *dado)
{
	(void)dec;
	Tela *t = dado;
	if(SDL_AtomicCAS(&t->quadro_pendente, 0, 1)) // um aviso por vez: a janela sempre pega o mais novo
		if(!avisar(t, AVISO_QUADRO, 0))
			SDL_AtomicSet(&t->quadro_pendente, 0); // fila cheia: sem isto a imagem congelaria para sempre
}

static void ao_evento(ChiakiEvent *ev, void *dado)
{
	if(ev->type == CHIAKI_EVENT_QUIT)
		avisar(dado, AVISO_FIM, ev->quit.reason);
	else if(ev->type == CHIAKI_EVENT_LOGIN_PIN_REQUEST)
		avisar(dado, AVISO_SENHA, ev->login_pin_request.pin_incorrect);
}

static void ao_abrir_som(uint32_t canais, uint32_t taxa, void *dado)
{
	Tela *t = dado;
	if(t->som)
		SDL_CloseAudioDevice(t->som);
	SDL_AudioSpec spec = { .freq = (int)taxa, .format = AUDIO_S16SYS, .channels = (uint8_t)canais, .samples = 512 };
	t->bytes_por_ms = taxa * canais * sizeof(int16_t) / 1000;
	t->som = SDL_OpenAudioDevice(NULL, 0, &spec, NULL, 0);
	if(t->som)
		SDL_PauseAudioDevice(t->som, 0);
	else
		fprintf(stderr, "Sem som: %s\n", SDL_GetError());
}

static void ao_ter_som(int16_t *amostras, size_t n, void *dado)
{
	Tela *t = dado;
	if(!t->som)
		return;
	if(SDL_GetQueuedAudioSize(t->som) > ATRASO_MAX_AUDIO_MS * t->bytes_por_ms)
		SDL_ClearQueuedAudio(t->som); // atrasou: descarta para voltar ao tempo real
	SDL_QueueAudio(t->som, amostras, (uint32_t)(n * t->audio.audio_header.channels * sizeof(int16_t)));
}

/* ---------- janela ---------- */

static bool abrir_janela(Tela *t, int largura, int altura)
{
	SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "linear");
	SDL_SetYUVConversionMode(SDL_YUV_CONVERSION_BT709);
	t->janela = SDL_CreateWindow("PS5", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
		largura, altura, SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI);
	if(t->janela)
		t->pincel = SDL_CreateRenderer(t->janela, -1, SDL_RENDERER_PRESENTVSYNC);
	t->copia = av_frame_alloc();
	t->evento = SDL_RegisterEvents(1);
	if(!t->pincel || !t->copia)
	{
		fprintf(stderr, "Não consegui abrir a janela: %s\n", SDL_GetError());
		return false;
	}
	SDL_RenderClear(t->pincel);
	SDL_RenderPresent(t->pincel);
	return true;
}

static bool abrir_video(Tela *t, unsigned int fps)
{
	// Tenta a placa de vídeo (VAAPI). Sem ela, o processador decodifica.
	uint32_t nivel = t->log.level_mask;
	if(!(nivel & CHIAKI_LOG_INFO))
		chiaki_log_set_level(&t->log, 0);
	ChiakiErrorCode err = chiaki_ffmpeg_decoder_init(&t->video, &t->log, CHIAKI_CODEC_H264, fps,
		"vaapi", NULL, ao_ter_quadro, t);
	chiaki_log_set_level(&t->log, nivel);
	if(err != CHIAKI_ERR_SUCCESS)
		err = chiaki_ffmpeg_decoder_init(&t->video, &t->log, CHIAKI_CODEC_H264, fps, NULL, NULL, ao_ter_quadro, t);
	if(err != CHIAKI_ERR_SUCCESS)
		fprintf(stderr, "Não consegui iniciar o decodificador de vídeo H.264.\n");
	return err == CHIAKI_ERR_SUCCESS;
}

static void desenhar(Tela *t)
{
	SDL_SetRenderDrawColor(t->pincel, 0, 0, 0, 255);
	SDL_RenderClear(t->pincel);
	if(t->textura)
		SDL_RenderCopy(t->pincel, t->textura, NULL, NULL);
	SDL_RenderPresent(t->pincel);
}

/* ---------- foto da tela, para o TeleMatos ler a posição ---------- */

static bool gravar(const char *caminho, const AVPacket *jpeg)
{
	char novo[1024];
	if((size_t)snprintf(novo, sizeof(novo), "%s.novo", caminho) >= sizeof(novo))
		return false;
	int fd = open(novo, O_WRONLY | O_CREAT | O_TRUNC, 0600); // só o dono lê
	if(fd < 0)
		return false;
	bool ok = write(fd, jpeg->data, jpeg->size) == jpeg->size;
	ok = close(fd) == 0 && ok;
	if(ok && rename(novo, caminho) == 0) // quem lê nunca vê uma foto pela metade
		return true;
	unlink(novo);
	return false;
}

// O vídeo usa 16-235 no brilho e 16-240 na cor; o JPEG usa 0-255.
static uint8_t ampliar(int v, int meio, int faixa)
{
	v = meio ? (v - 128) * 255 / faixa + 128 : (v - 16) * 255 / faixa;
	return (uint8_t)(v < 0 ? 0 : v > 255 ? 255 : v);
}

// Só existe foto quando alguém pede: um arquivo vazio é o pedido, e quem pediu apaga depois de ler.
static bool pediram_foto(const char *caminho)
{
	struct stat st;
	return stat(caminho, &st) == 0 && S_ISREG(st.st_mode) && st.st_size == 0;
}

static bool fotografar(const char *caminho, const AVFrame *q)
{
	bool ok = false, nv12 = q->format == AV_PIX_FMT_NV12;
	const AVCodec *codec = avcodec_find_encoder(AV_CODEC_ID_MJPEG);
	AVCodecContext *ctx = codec ? avcodec_alloc_context3(codec) : NULL;
	AVFrame *f = av_frame_alloc();
	AVPacket *pacote = av_packet_alloc();
	if(!ctx || !f || !pacote)
		goto fim;
	ctx->width = f->width = q->width;
	ctx->height = f->height = q->height;
	ctx->pix_fmt = AV_PIX_FMT_YUVJ420P;
	f->format = AV_PIX_FMT_YUVJ420P;
	ctx->color_range = f->color_range = AVCOL_RANGE_JPEG;
	ctx->time_base = (AVRational){ 1, 1 };
	ctx->flags |= AV_CODEC_FLAG_QSCALE;
	ctx->global_quality = f->quality = FF_QP2LAMBDA * 4;
	if(avcodec_open2(ctx, codec, NULL) < 0 || av_frame_get_buffer(f, 0) < 0)
		goto fim;

	uint8_t brilho[256], cor[256];
	bool cheio = q->format == AV_PIX_FMT_YUVJ420P || q->color_range == AVCOL_RANGE_JPEG;
	for(int i = 0; i < 256; i++)
	{
		brilho[i] = cheio ? i : ampliar(i, 0, 219);
		cor[i] = cheio ? i : ampliar(i, 1, 224);
	}
	for(int y = 0; y < q->height; y++)
		for(int x = 0; x < q->width; x++)
			f->data[0][y * f->linesize[0] + x] = brilho[q->data[0][y * q->linesize[0] + x]];
	for(int y = 0; y < (q->height + 1) / 2; y++)
		for(int x = 0; x < (q->width + 1) / 2; x++)
			for(int c = 1; c <= 2; c++)
				f->data[c][y * f->linesize[c] + x] = cor[nv12 ? q->data[1][y * q->linesize[1] + x * 2 + c - 1]
					: q->data[c][y * q->linesize[c] + x]];

	ok = avcodec_send_frame(ctx, f) >= 0 && avcodec_receive_packet(ctx, pacote) >= 0 && gravar(caminho, pacote);
fim:
	av_packet_free(&pacote);
	av_frame_free(&f);
	avcodec_free_context(&ctx);
	return ok;
}

static bool mostrar(Tela *t, AVFrame *q)
{
	if(q->format == t->video.hw_pix_fmt)
	{
		av_frame_unref(t->copia);
		if(av_hwframe_transfer_data(t->copia, q, 0) < 0)
			return false;
		q = t->copia;
	}

	uint32_t formato;
	if(q->format == AV_PIX_FMT_NV12)
		formato = SDL_PIXELFORMAT_NV12;
	else if(q->format == AV_PIX_FMT_YUV420P || q->format == AV_PIX_FMT_YUVJ420P)
		formato = SDL_PIXELFORMAT_IYUV;
	else
		return false;

	uint32_t f = 0;
	int l = 0, a = 0;
	if(t->textura)
		SDL_QueryTexture(t->textura, &f, NULL, &l, &a);
	if(f != formato || l != q->width || a != q->height)
	{
		if(t->textura)
			SDL_DestroyTexture(t->textura);
		t->textura = SDL_CreateTexture(t->pincel, formato, SDL_TEXTUREACCESS_STREAMING, q->width, q->height);
		if(!t->textura)
			return false;
		SDL_RenderSetLogicalSize(t->pincel, q->width, q->height); // mantém a proporção
	}

	int r = formato == SDL_PIXELFORMAT_NV12
		? SDL_UpdateNVTexture(t->textura, NULL, q->data[0], q->linesize[0], q->data[1], q->linesize[1])
		: SDL_UpdateYUVTexture(t->textura, NULL, q->data[0], q->linesize[0],
			q->data[1], q->linesize[1], q->data[2], q->linesize[2]);
	if(r != 0)
		return false;
	desenhar(t);
	if(t->foto && (!t->foto_ms || SDL_GetTicks() - t->foto_ms >= INTERVALO_FOTO_MS))
	{
		static bool avisou;
		t->foto_ms = SDL_GetTicks();
		if(pediram_foto(t->foto) && !fotografar(t->foto, q) && !avisou)
		{
			avisou = true;
			fprintf(stderr, "Não consegui salvar a foto da tela em %s\n", t->foto);
		}
	}
	return true;
}

static void novo_quadro(Tela *t)
{
	static bool avisou;
	int32_t perdidos;
	SDL_AtomicSet(&t->quadro_pendente, 0);
	AVFrame *q = chiaki_ffmpeg_decoder_pull_frame(&t->video, &perdidos).frame;
	if(!q)
		return;
	if(!mostrar(t, q) && !avisou)
	{
		avisou = true;
		fprintf(stderr, "Não consegui desenhar o vídeo (formato %d): %s\n", q->format, SDL_GetError());
	}
	av_frame_free(&q);
}

static void fechar(Tela *t)
{
	if(t->som)
		SDL_CloseAudioDevice(t->som);
	if(t->textura)
		SDL_DestroyTexture(t->textura);
	if(t->pincel)
		SDL_DestroyRenderer(t->pincel);
	if(t->janela)
		SDL_DestroyWindow(t->janela);
	av_frame_free(&t->copia);
}

static void explicar_fim(ChiakiQuitReason motivo)
{
	switch(motivo)
	{
		case CHIAKI_QUIT_REASON_STOPPED:
			return;
		case CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN:
		case CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED:
			erro("O PS5 encerrou a transmissão.");
			return;
		case CHIAKI_QUIT_REASON_SESSION_REQUEST_CONNECTION_REFUSED:
		case CHIAKI_QUIT_REASON_SESSION_REQUEST_UNKNOWN:
			erro("Não conectei. Confira se o PS5 está ligado, se o Uso Remoto está ativado e se o IP "
				"não mudou.\nSe o IP mudou: tela-ps5 --ip NOVO_IP");
			return;
		case CHIAKI_QUIT_REASON_SESSION_REQUEST_RP_IN_USE:
			erro("Outro aparelho já está usando o Uso Remoto deste PS5.");
			return;
		default:
			erro("A transmissão caiu: %s", chiaki_quit_reason_string(motivo));
	}
}

static void pedir_senha(Tela *t, bool errada)
{
	char linha[32];
	if(!isatty(STDIN_FILENO))
	{
		erro("Seu usuário no PS5 tem senha. Abra um terminal e rode: tela-ps5");
		chiaki_session_stop(&t->sessao);
		return;
	}
	printf("%sSenha de 4 números do seu usuário no PS5: ", errada ? "Senha errada. " : "");
	fflush(stdout);
	if(!fgets(linha, sizeof(linha), stdin))
	{
		chiaki_session_stop(&t->sessao);
		return;
	}
	chiaki_session_set_login_pin(&t->sessao, (uint8_t *)linha, strcspn(linha, "\r\n"));
}

static void tela_cheia(Tela *t)
{
	bool cheia = SDL_GetWindowFlags(t->janela) & SDL_WINDOW_FULLSCREEN_DESKTOP;
	SDL_SetWindowFullscreen(t->janela, cheia ? 0 : SDL_WINDOW_FULLSCREEN_DESKTOP);
	SDL_ShowCursor(cheia ? SDL_ENABLE : SDL_DISABLE);
}

static int laco(Tela *t)
{
	SDL_Event ev;
	while(SDL_WaitEvent(&ev))
	{
		if(ev.type == SDL_QUIT)
			return 0;
		if(ev.type == SDL_KEYDOWN && !ev.key.repeat)
		{
			if(ev.key.keysym.sym == SDLK_ESCAPE || ev.key.keysym.sym == SDLK_q)
				return 0;
			if(ev.key.keysym.sym == SDLK_f || ev.key.keysym.sym == SDLK_F11)
				tela_cheia(t);
		}
		else if(ev.type == SDL_MOUSEBUTTONDOWN && ev.button.clicks == 2)
			tela_cheia(t);
		else if(ev.type == SDL_WINDOWEVENT && ev.window.event == SDL_WINDOWEVENT_EXPOSED)
			desenhar(t);
		else if(ev.type == t->evento && ev.user.code == AVISO_QUADRO)
			novo_quadro(t);
		else if(ev.type == t->evento && ev.user.code == AVISO_SENHA)
			pedir_senha(t, ev.user.data1 != NULL);
		else if(ev.type == t->evento && ev.user.code == AVISO_FIM)
		{
			ChiakiQuitReason motivo = (ChiakiQuitReason)(intptr_t)ev.user.data1;
			explicar_fim(motivo);
			return chiaki_quit_reason_is_error(motivo);
		}
	}
	return 1;
}

static int assistir(ChiakiLog *log, const Pareamento *p, bool hd, bool fps30, bool mudo, const char *foto)
{
	static Tela t; // zerada
	int saida = 1;
	t.log = *log;
	t.foto = foto;

	ChiakiConnectInfo info = { 0 };
	info.ps5 = true;
	info.host = p->ip;
	memcpy(info.regist_key, p->registro, sizeof(info.regist_key));
	memcpy(info.morning, p->chave, sizeof(info.morning));
	chiaki_connect_video_profile_preset(&info.video_profile,
		hd ? CHIAKI_VIDEO_RESOLUTION_PRESET_720p : CHIAKI_VIDEO_RESOLUTION_PRESET_1080p,
		fps30 ? CHIAKI_VIDEO_FPS_PRESET_30 : CHIAKI_VIDEO_FPS_PRESET_60);
	info.video_profile_auto_downgrade = true;
	info.packet_loss_max = 0.05;
	info.enable_idr_on_fec_failure = true;
	info.audio_video_disabled = mudo ? CHIAKI_AUDIO_DISABLED : CHIAKI_NONE_DISABLED;

	if(SDL_Init(SDL_INIT_VIDEO | (mudo ? 0 : SDL_INIT_AUDIO)) != 0)
	{
		// Sem placa de som ainda dá para assistir.
		if(SDL_Init(SDL_INIT_VIDEO) != 0)
		{
			fprintf(stderr, "Sem interface gráfica: %s\n", SDL_GetError());
			return 1;
		}
	}
	if(!abrir_janela(&t, 1280, 720))
		goto fim_janela;
	if(!abrir_video(&t, info.video_profile.max_fps))
		goto fim_janela;

	ChiakiErrorCode err = chiaki_session_init(&t.sessao, &info, &t.log);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		erro("Endereço do PS5 inválido (%s): %s", p->ip, chiaki_error_string(err));
		goto fim_video;
	}
	chiaki_opus_decoder_init(&t.audio, &t.log);
	chiaki_opus_decoder_set_cb(&t.audio, ao_abrir_som, ao_ter_som, &t);
	if(!mudo)
	{
		ChiakiAudioSink saida_som;
		chiaki_opus_decoder_get_sink(&t.audio, &saida_som);
		chiaki_session_set_audio_sink(&t.sessao, &saida_som);
	}
	chiaki_session_set_event_cb(&t.sessao, ao_evento, &t);
	chiaki_session_set_video_sample_cb(&t.sessao, chiaki_ffmpeg_decoder_video_sample_cb, &t.video);

	printf("Conectando em %s... (F: tela cheia, Esc: sair)\n", p->ip);
	if(chiaki_session_start(&t.sessao) == CHIAKI_ERR_SUCCESS)
	{
		saida = laco(&t);
		chiaki_session_stop(&t.sessao);
		chiaki_session_join(&t.sessao);
	}
	chiaki_session_fini(&t.sessao);
	chiaki_opus_decoder_fini(&t.audio);
fim_video:
	chiaki_ffmpeg_decoder_fini(&t.video);
fim_janela:
	fechar(&t);
	SDL_Quit();
	return saida;
}

static int ajuda(int codigo)
{
	fprintf(codigo ? stderr : stdout,
		"Uso:\n"
		"  tela-ps5 parear IP CONTA PIN   pareia com o PS5 (uma vez só)\n"
		"  tela-ps5 [opções]              mostra a tela do PS5\n"
		"\n"
		"Opções:\n"
		"  --ip IP      usa outro endereço desta vez\n"
		"  --720        720p em vez de 1080p (mais leve)\n"
		"  --30         30 quadros por segundo em vez de 60 (mais leve)\n"
		"  --mudo       sem som\n"
		"  --foto-pedida ARQ   quando ARQ existe e está vazio, põe nele uma foto da tela (para o TeleMatos)\n"
		"  --detalhes   mostra o registro da conexão\n"
		"\n"
		"Teclas: F ou F11 = tela cheia, Esc ou Q = sair\n");
	return codigo;
}

int main(int argc, char **argv)
{
	Pareamento p = { 0 };
	const char *ip = NULL, *foto = NULL;
	bool hd = false, fps30 = false, mudo = false, detalhes = false;
	bool pareando = argc > 1 && !strcmp(argv[1], "parear");

	for(int i = pareando ? 5 : 1; i < argc; i++)
	{
		if(!strcmp(argv[i], "--detalhes"))
			detalhes = true;
		else if(pareando)
			return ajuda(2);
		else if(!strcmp(argv[i], "--ip") && i + 1 < argc)
			ip = argv[++i];
		else if(!strcmp(argv[i], "--foto-pedida") && i + 1 < argc)
			foto = argv[++i];
		else if(!strcmp(argv[i], "--720"))
			hd = true;
		else if(!strcmp(argv[i], "--30"))
			fps30 = true;
		else if(!strcmp(argv[i], "--mudo"))
			mudo = true;
		else
			return ajuda(strcmp(argv[i], "--help") && strcmp(argv[i], "-h") ? 2 : 0);
	}
	if(pareando && argc < 5)
		return ajuda(2);

	ChiakiLog log;
	chiaki_log_init(&log, detalhes ? CHIAKI_LOG_ALL & ~CHIAKI_LOG_VERBOSE : CHIAKI_LOG_ERROR, chiaki_log_cb_print, NULL);
	if(chiaki_lib_init() != CHIAKI_ERR_SUCCESS)
	{
		fprintf(stderr, "Não consegui iniciar a biblioteca do Remote Play.\n");
		return 1;
	}
	if(pareando)
		return parear(&log, argv[2], argv[3], argv[4]);

	if(!carregar(&p))
	{
		erro("Este computador ainda não foi pareado com o PS5.\nNum terminal, rode: tela-ps5 parear IP CONTA PIN");
		return 1;
	}
	if(ip)
		snprintf(p.ip, sizeof(p.ip), "%s", ip);
	return assistir(&log, &p, hd, fps30, mudo, foto);
}
