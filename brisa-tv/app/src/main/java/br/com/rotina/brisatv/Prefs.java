package br.com.rotina.brisatv;

import android.content.Context;
import android.content.SharedPreferences;
import android.text.TextUtils;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** O que o usuário escolheu, guardado no aparelho. */
final class Prefs {
    private final SharedPreferences sp;

    Prefs(Context c) {
        sp = c.getSharedPreferences("brisa", Context.MODE_PRIVATE);
    }

    /** Serviços visíveis, na ordem do usuário. Serviços novos do catálogo entram no fim. */
    List<Servicos.Servico> visiveis() {
        Set<String> escondidos = escondidos();
        List<Servicos.Servico> lista = new ArrayList<>();
        for (String id : ordem()) if (!escondidos.contains(id)) lista.add(Servicos.porId(id));
        return lista;
    }

    private List<String> ordem() {
        List<String> ids = new ArrayList<>();
        for (String id : sp.getString("ordem", "").split(",")) {
            if (Servicos.porId(id) != null && !ids.contains(id)) ids.add(id);
        }
        for (Servicos.Servico s : Servicos.TODOS) if (!ids.contains(s.id)) ids.add(s.id);
        return ids;
    }

    private Set<String> escondidos() {
        return new HashSet<>(Arrays.asList(sp.getString("escondidos", "").split(",")));
    }

    void moverParaInicio(String id) {
        List<String> ids = ordem();
        ids.remove(id);
        ids.add(0, id);
        sp.edit().putString("ordem", TextUtils.join(",", ids)).apply();
    }

    void esconder(String id) {
        Set<String> e = escondidos();
        e.add(id);
        sp.edit().putString("escondidos", TextUtils.join(",", e)).apply();
    }

    void restaurarServicos() {
        sp.edit().remove("ordem").remove("escondidos").apply();
    }

    /** O usuário pediu para abrir este serviço sempre pelo site, mesmo com o app instalado. */
    boolean peloSite(String id) {
        return sp.getBoolean("site_" + id, false);
    }

    void definirPeloSite(String id, boolean sim) {
        sp.edit().putBoolean("site_" + id, sim).apply();
    }

    String cidade() {
        return sp.getString("cidade", "São Paulo");
    }

    float latitude() {
        return sp.getFloat("lat", -23.5475f);
    }

    float longitude() {
        return sp.getFloat("lon", -46.6361f);
    }

    void definirCidade(String nome, float lat, float lon) {
        sp.edit().putString("cidade", nome).putFloat("lat", lat).putFloat("lon", lon)
                .remove("json_tempo").apply();
    }

    /** Guarda a última resposta boa, para a tela não ficar vazia quando a internet cai. */
    void guardar(String chave, String json, long agora) {
        sp.edit().putString("json_" + chave, json).putLong("hora_" + chave, agora).apply();
    }

    /** Última resposta, ou null se passou da validade. */
    String guardado(String chave, long agora, long validadeMs) {
        if (agora - sp.getLong("hora_" + chave, 0) > validadeMs) return null;
        return sp.getString("json_" + chave, null);
    }
}
