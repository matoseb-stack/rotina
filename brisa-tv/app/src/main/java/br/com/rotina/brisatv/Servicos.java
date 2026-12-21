package br.com.rotina.brisatv;

import java.util.Arrays;
import java.util.List;

/** Catálogo dos serviços da tela inicial, na ordem de fábrica. */
final class Servicos {
    static final class Servico {
        final String id;
        final String nome;
        final String descricao;
        final int logo;
        final int cor;
        /** Plano B quando o app não existe ou não funciona no aparelho (null se não houver). */
        final String site;
        /** O primeiro é o que a Play Store abre; os outros são versões alternativas já instaladas. */
        final String[] pacotes;

        Servico(String id, String nome, int logo, int cor, String site, String... pacotes) {
            this(id, nome, null, logo, cor, site, pacotes);
        }

        Servico(String id, String nome, String descricao, int logo, int cor, String site, String... pacotes) {
            this.id = id;
            this.nome = nome;
            this.descricao = descricao;
            this.logo = logo;
            this.cor = cor;
            this.site = site;
            this.pacotes = pacotes;
        }
    }

    /** Um dos dois cartões grandes, com o Nuvio. Ficam fixos: não dá para mover nem esconder. */
    static final Servico YOUTUBE = new Servico("youtube", "YouTube", "Vídeos, com app próprio para TV", R.drawable.logo_youtube, 0xFF0F0F0F,
            "https://www.youtube.com/tv", "com.google.android.youtube.tv", "com.google.android.youtube");

    /** com.nuvio.app é a versão da Play Store; com.nuvio.tv, a do GitHub oficial. */
    static final Servico NUVIO = new Servico("nuvio", "Nuvio", "Organiza filmes e séries das fontes que você adicionar",
            R.drawable.logo_nuvio, 0xFF0D101E, null, "com.nuvio.app", "com.nuvio.tv");

    /** Só aparecem na tela inicial depois de instalados. */
    static final List<Servico> TODOS = Arrays.asList(
            new Servico("prime", "Prime Video", R.drawable.logo_prime, 0xFF0779FF, "https://www.primevideo.com",
                    "com.amazon.amazonvideo.livingroom", "com.amazon.avod.thirdpartyclient"),
            new Servico("disney", "Disney+", R.drawable.logo_disney, 0xFF042F3F, "https://www.disneyplus.com/pt-br",
                    "com.disney.disneyplus"),
            new Servico("netflix", "Netflix", R.drawable.logo_netflix, 0xFFFFFFFF, "https://www.netflix.com/browse",
                    "com.netflix.ninja", "com.netflix.mediaclient"),
            new Servico("globoplay", "Globoplay", R.drawable.logo_globoplay, 0xFFE8001C,
                    "https://globoplay.globo.com", "com.globo.globotv"),
            new Servico("hbo", "HBO Max", R.drawable.logo_hbo, 0xFF0A0D18, "https://www.hbomax.com/br/pt",
                    "com.wbd.stream"),
            new Servico("appletv", "Apple TV", R.drawable.logo_appletv, 0xFF222222, "https://tv.apple.com/br",
                    "com.apple.atve.androidtv.appletv"),
            new Servico("pluto", "Pluto TV", R.drawable.logo_pluto, 0xFFFFF200, "https://pluto.tv",
                    "tv.pluto.android"),
            new Servico("spotify", "Spotify", R.drawable.logo_spotify, 0xFF1ED760, "https://open.spotify.com",
                    "com.spotify.tv.android", "com.spotify.music"));

    /** Toca os arquivos do pendrive; é um atalho, não um streaming. */
    static final Servico VLC = new Servico("vlc", "VLC", "Vídeos e músicas do pendrive", 0, 0, null, "org.videolan.vlc");

    static Servico porId(String id) {
        for (Servico s : TODOS) if (s.id.equals(id)) return s;
        return null;
    }

    private Servicos() {}
}
