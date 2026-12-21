package br.com.rotina.brisatv;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Busca e leitura dos dados da internet: tempo (Open-Meteo) e cotação (o painel do Rotina). */
final class Dados {
    static final String PAINEL = "https://matoseb-stack.github.io/rotina/investimentos/";
    private static final Locale BR = new Locale("pt", "BR");

    static final class Cidade {
        final String nome;
        final String detalhe;
        final float lat;
        final float lon;

        Cidade(String nome, String detalhe, float lat, float lon) {
            this.nome = nome;
            this.detalhe = detalhe;
            this.lat = lat;
            this.lon = lon;
        }
    }

    static String urlTempo(float lat, float lon) {
        return String.format(Locale.US, "https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
                + "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min"
                + "&timezone=auto&forecast_days=1", lat, lon);
    }

    static String urlCidades(String busca) throws IOException {
        return "https://geocoding-api.open-meteo.com/v1/search?count=6&language=pt&format=json&name="
                + URLEncoder.encode(busca, "UTF-8");
    }

    static String urlCotacoes() {
        return PAINEL + "api/market/quotes.json";
    }

    /** Devolve { "24°", "Céu limpo, máx. 28° e mín. 19°" }. */
    static String[] lerTempo(String json) throws JSONException {
        JSONObject raiz = new JSONObject(json);
        JSONObject atual = raiz.getJSONObject("current");
        JSONObject dia = raiz.getJSONObject("daily");
        return new String[]{
                graus(atual.getDouble("temperature_2m")),
                descricao(atual.getInt("weather_code"))
                        + ", máx. " + graus(dia.getJSONArray("temperature_2m_max").getDouble(0))
                        + " e mín. " + graus(dia.getJSONArray("temperature_2m_min").getDouble(0))};
    }

    private static String graus(double t) {
        return Math.round(t) + "°";
    }

    /** Códigos WMO usados pela Open-Meteo. */
    static String descricao(int c) {
        if (c == 0) return "Céu limpo";
        if (c <= 2) return "Poucas nuvens";
        if (c == 3) return "Nublado";
        if (c <= 48) return "Neblina";
        if (c <= 57) return "Garoa";
        if (c <= 67) return "Chuva";
        if (c <= 77) return "Neve";
        if (c <= 82) return "Pancadas de chuva";
        if (c <= 86) return "Neve";
        return "Tempestade";
    }

    /** "Ibovespa 167.388 (+1,41%), dólar R$ 5,65". */
    static String lerBolsa(String json) throws JSONException {
        JSONObject raiz = new JSONObject(json);
        JSONObject i = raiz.getJSONObject("index");
        return String.format(BR, "Ibovespa %,.0f (%+.2f%%), dólar R$ %.2f",
                i.getDouble("price"), i.getDouble("changePct"), raiz.getJSONObject("fx").getDouble("price"));
    }

    static List<Cidade> lerCidades(String json) throws JSONException {
        List<Cidade> lista = new ArrayList<>();
        JSONArray r = new JSONObject(json).optJSONArray("results");
        for (int n = 0; r != null && n < r.length(); n++) {
            JSONObject c = r.getJSONObject(n);
            String estado = c.optString("admin1");
            String pais = c.optString("country");
            lista.add(new Cidade(c.getString("name"), estado.isEmpty() ? pais : estado + ", " + pais,
                    (float) c.getDouble("latitude"), (float) c.getDouble("longitude")));
        }
        return lista;
    }

    static String baixar(String url) throws IOException {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(10_000);
        con.setReadTimeout(10_000);
        try {
            if (con.getResponseCode() != 200) throw new IOException("HTTP " + con.getResponseCode());
            try (InputStream in = con.getInputStream()) {
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                byte[] b = new byte[8192];
                for (int n; (n = in.read(b)) > 0; ) out.write(b, 0, n);
                return out.toString("UTF-8");
            }
        } finally {
            con.disconnect();
        }
    }

    private Dados() {}
}
