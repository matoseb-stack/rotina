package br.com.rotina.brisatv;

import java.util.Arrays;
import java.util.List;

/** Catálogo dos serviços da tela inicial, na ordem de fábrica. */
final class Servicos {
    static final class Servico {
        final String id;
        final String nome;
        final int cor;
        /** O primeiro é o que a Play Store abre; os outros são versões alternativas já instaladas. */
        final String[] pacotes;

        Servico(String id, String nome, int cor, String... pacotes) {
            this.id = id;
            this.nome = nome;
            this.cor = cor;
            this.pacotes = pacotes;
        }
    }

    static final List<Servico> TODOS = Arrays.asList(
            new Servico("youtube", "YouTube", 0xFFC4302B,
                    "com.google.android.youtube.tv", "com.google.android.youtube"),
            new Servico("prime", "Prime Video", 0xFF14699E,
                    "com.amazon.amazonvideo.livingroom", "com.amazon.avod.thirdpartyclient"),
            new Servico("netflix", "Netflix", 0xFF8C1019,
                    "com.netflix.ninja", "com.netflix.mediaclient"),
            new Servico("globoplay", "Globoplay", 0xFFC2461F, "com.globo.globotv"),
            new Servico("disney", "Disney+", 0xFF1C3F94, "com.disney.disneyplus"),
            new Servico("hbo", "HBO Max", 0xFF4B2A8C, "com.wbd.stream"),
            new Servico("appletv", "Apple TV", 0xFF3B4347, "com.apple.atve.androidtv.appletv"),
            new Servico("pluto", "Pluto TV", 0xFF6B5A12, "tv.pluto.android"),
            new Servico("spotify", "Spotify", 0xFF187A3E,
                    "com.spotify.tv.android", "com.spotify.music"),
            new Servico("vlc", "VLC (pendrive)", 0xFFB35A08, "org.videolan.vlc"));

    static Servico porId(String id) {
        for (Servico s : TODOS) if (s.id.equals(id)) return s;
        return null;
    }

    private Servicos() {}
}
