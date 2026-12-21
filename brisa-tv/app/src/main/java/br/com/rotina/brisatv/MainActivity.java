package br.com.rotina.brisatv;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONException;

import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Tela inicial: relógio, tempo, streamings e atalhos. */
public class MainActivity extends Activity {
    private static final Locale BR = new Locale("pt", "BR");
    /** Altura de cada linha de logotipos, em dp. */
    private static final int ALTURA = 118;
    private static final long HORA = 3_600_000L;
    private static final long ATUALIZA_A_CADA = HORA / 2;

    private final Handler relogio = new Handler(Looper.getMainLooper());
    private ExecutorService rede;
    private Prefs prefs;
    private TextView hora, data, temperatura, tempo, bolsa;
    private LinearLayout servicos;
    private long ultimaBusca;

    private final Runnable tique = new Runnable() {
        @Override
        public void run() {
            long agora = System.currentTimeMillis();
            mostrarHora(agora);
            if (agora - ultimaBusca >= ATUALIZA_A_CADA) buscar(agora);
            relogio.postDelayed(this, 60_000 - agora % 60_000);
        }
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = new Prefs(this);
        rede = Executors.newSingleThreadExecutor();

        LinearLayout tela = Ui.coluna(this);
        tela.addView(cabecalho());
        servicos = new LinearLayout(this);
        servicos.setClipChildren(false);
        tela.addView(servicos);

        List<View> atalhos = new ArrayList<>();
        atalhos.add(atalho("Investimentos", () -> SiteActivity.abrir(this, Dados.PAINEL)));
        atalhos.add(atalho("Pendrive", this::abrirVlc));
        atalhos.add(atalho("Todos os apps", () -> startActivity(new Intent(this, AppsActivity.class))));
        atalhos.add(atalho("Ajustes", () -> startActivity(new Intent(this, AjustesActivity.class))));
        LinearLayout barra = new LinearLayout(this);
        barra.setOrientation(LinearLayout.VERTICAL);
        barra.setClipChildren(false);
        barra.setPadding(0, Ui.dp(this, 12), 0, 0);
        Ui.grade(barra, atalhos, 4, 56);
        tela.addView(barra);

        ScrollView rolagem = new ScrollView(this);
        rolagem.setFocusable(false);
        rolagem.setClipChildren(false);
        rolagem.setVerticalScrollBarEnabled(false);
        rolagem.addView(tela);
        setContentView(rolagem);
    }

    @Override
    protected void onStart() {
        super.onStart();
        // Refaz a grade: um app pode ter sido instalado ou removido enquanto estávamos fora.
        montarServicos(idFocado());
        mostrarGuardados();
        relogio.post(tique);
    }

    @Override
    protected void onStop() {
        relogio.removeCallbacks(tique);
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        rede.shutdownNow();
        super.onDestroy();
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        // Como tela inicial não há para onde voltar; sair deixaria a TV sem nada na tela.
        if (!AjustesActivity.ehTelaInicial(this)) super.onBackPressed();
    }

    private View cabecalho() {
        LinearLayout linha = new LinearLayout(this);
        linha.setPadding(0, 0, 0, Ui.dp(this, 20));

        LinearLayout esquerda = new LinearLayout(this);
        esquerda.setOrientation(LinearLayout.VERTICAL);
        hora = Ui.texto(this, "", 54, Ui.CLARO);
        hora.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        hora.setIncludeFontPadding(false);
        data = Ui.texto(this, "", 17, Ui.SUAVE);
        esquerda.addView(hora);
        esquerda.addView(data);
        linha.addView(esquerda, new LinearLayout.LayoutParams(0, -2, 1));

        LinearLayout direita = new LinearLayout(this);
        direita.setOrientation(LinearLayout.VERTICAL);
        temperatura = Ui.texto(this, "", 30, Ui.CLARO);
        temperatura.setIncludeFontPadding(false);
        tempo = Ui.texto(this, "", 15, Ui.SUAVE);
        bolsa = Ui.texto(this, "", 15, Ui.SUAVE);
        for (TextView t : new TextView[]{temperatura, tempo, bolsa}) t.setGravity(Gravity.END);
        direita.addView(temperatura);
        direita.addView(tempo);
        direita.addView(bolsa);
        linha.addView(direita);
        return linha;
    }

    private View atalho(String nome, Runnable aoClicar) {
        TextView t = Ui.texto(this, nome, 17, Ui.CLARO);
        t.setGravity(Gravity.CENTER);
        Ui.focavel(t, Ui.CARTAO, aoClicar);
        return t;
    }

    private String idFocado() {
        View f = getWindow().getCurrentFocus();
        return f != null && f.getTag() instanceof String ? (String) f.getTag() : null;
    }

    private void montarServicos(String focar) {
        View youtube = cartao(Servicos.YOUTUBE, false);
        List<View> outros = new ArrayList<>();
        for (Servicos.Servico s : prefs.visiveis()) outros.add(cartao(s, true));
        outros.add(baixar());

        servicos.removeAllViews();
        servicos.addView(youtube, new LinearLayout.LayoutParams(0, Ui.dp(this, 2 * ALTURA + 12), 2));
        LinearLayout grade = new LinearLayout(this);
        grade.setOrientation(LinearLayout.VERTICAL);
        grade.setClipChildren(false);
        Ui.grade(grade, outros, 5, ALTURA);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 5);
        lp.leftMargin = Ui.dp(this, 12);
        servicos.addView(grade, lp);

        View alvo = focar == null ? null : servicos.findViewWithTag(focar);
        if (alvo == null && getWindow().getCurrentFocus() == null) alvo = youtube;
        if (alvo != null) Ui.focar(alvo);
    }

    private View cartao(Servicos.Servico s, boolean preencher) {
        String pacote = Apps.instalado(getPackageManager(), s);
        View v = Ui.logotipo(this, s, pacote != null, preencher, () -> abrir(s));
        v.setTag(s.id);
        v.setOnLongClickListener(x -> {
            menu(s);
            return true;
        });
        return v;
    }

    /** O "+" no fim da grade. */
    private View baixar() {
        TextView t = Ui.texto(this, "+", 44, Ui.CLARO);
        t.setGravity(Gravity.CENTER);
        t.setContentDescription("Baixar apps");
        t.setTag("baixar");
        Ui.focavel(t, Ui.CARTAO, () -> startActivity(new Intent(this, BaixarActivity.class)));
        return t;
    }

    private void abrir(Servicos.Servico s) {
        String pacote = Apps.instalado(getPackageManager(), s);
        if (prefs.peloSite(s.id) || pacote == null && s == Servicos.YOUTUBE) {
            SiteActivity.abrir(this, s.site);
        } else if (pacote != null) {
            Apps.abrir(this, pacote);
        } else if (s.site == null) {
            Apps.abrirLoja(this, s);
        } else {
            new AlertDialog.Builder(this)
                    .setTitle(s.nome)
                    .setItems(new String[]{"Instalar o app (melhor imagem)", "Abrir pelo site"}, (d, n) -> {
                        if (n == 0) Apps.abrirLoja(this, s);
                        else SiteActivity.abrir(this, s.site);
                    })
                    .show();
        }
    }

    /** Menu de quem segura OK: trocar entre app e site, consertar o app e organizar a tela. */
    private void menu(Servicos.Servico s) {
        String pacote = Apps.instalado(getPackageManager(), s);
        List<String> nomes = new ArrayList<>();
        List<Runnable> acoes = new ArrayList<>();
        if (pacote == null) {
            nomes.add("Instalar o app");
            acoes.add(() -> Apps.abrirLoja(this, s));
            if (s.site != null) {
                nomes.add("Abrir pelo site");
                acoes.add(() -> SiteActivity.abrir(this, s.site));
            }
        } else {
            if (s.site != null) {
                boolean site = prefs.peloSite(s.id);
                nomes.add(site ? "Voltar a usar o app" : "Usar sempre o site");
                acoes.add(() -> prefs.definirPeloSite(s.id, !site));
            }
            nomes.add("Corrigir o app (limpar dados ou atualizar)");
            acoes.add(() -> Apps.abrirDetalhes(this, pacote));
        }
        if (s != Servicos.YOUTUBE) {
            nomes.add("Mover para o começo");
            acoes.add(() -> {
                prefs.moverParaInicio(s.id);
                montarServicos(s.id);
            });
            nomes.add("Esconder da tela inicial");
            acoes.add(() -> {
                prefs.esconder(s.id);
                montarServicos(Servicos.YOUTUBE.id);
            });
        }
        new AlertDialog.Builder(this)
                .setTitle(s.nome)
                .setItems(nomes.toArray(new String[0]), (d, n) -> acoes.get(n).run())
                .show();
    }

    private void abrirVlc() {
        String pacote = Apps.instalado(getPackageManager(), Servicos.VLC);
        if (pacote != null) {
            Apps.abrir(this, pacote);
            return;
        }
        Apps.aviso(this, "Para ver os arquivos do pendrive, instale o VLC.");
        Apps.abrirLoja(this, Servicos.VLC);
    }

    private void mostrarHora(long agora) {
        Date d = new Date(agora);
        hora.setText(new SimpleDateFormat("HH:mm", BR).format(d));
        String s = new SimpleDateFormat("EEEE, d 'de' MMMM", BR).format(d);
        data.setText(s.substring(0, 1).toUpperCase(BR) + s.substring(1));
    }

    private void mostrarGuardados() {
        long agora = System.currentTimeMillis();
        String t = prefs.guardado("tempo", agora, 3 * HORA);
        String q = prefs.guardado("bolsa", agora, 24 * HORA);
        temperatura.setText("");
        tempo.setText("");
        bolsa.setText("");
        try {
            if (t != null) {
                String[] lido = Dados.lerTempo(t);
                temperatura.setText(lido[0] + " em " + prefs.cidade());
                tempo.setText(lido[1]);
            }
        } catch (JSONException ignorado) {
            // Resposta inesperada: a tela só fica sem o tempo.
        }
        try {
            if (q != null) bolsa.setText(Dados.lerBolsa(q));
        } catch (JSONException ignorado) {
            // Idem para a bolsa.
        }
    }

    private void buscar(long agora) {
        ultimaBusca = agora;
        String cidade = prefs.cidade();
        String url = Dados.urlTempo(prefs.latitude(), prefs.longitude());
        rede.execute(() -> {
            boolean ok = baixarEGuardar("tempo", url, cidade);
            ok &= baixarEGuardar("bolsa", Dados.urlCotacoes(), null);
            boolean tudoCerto = ok;
            runOnUiThread(() -> {
                if (isDestroyed()) return;
                mostrarGuardados();
                // Falhou (a TV pode ter ligado antes do Wi-Fi): tenta de novo em cerca de 2 minutos.
                if (!tudoCerto) ultimaBusca = System.currentTimeMillis() - ATUALIZA_A_CADA + 120_000;
            });
        });
    }

    private boolean baixarEGuardar(String chave, String url, String cidade) {
        try {
            String json = Dados.baixar(url);
            // Se a cidade mudou durante a busca, este resultado é da cidade antiga.
            if (cidade == null || cidade.equals(prefs.cidade())) {
                prefs.guardar(chave, json, System.currentTimeMillis());
            }
            return true;
        } catch (IOException e) {
            return false;
        }
    }

    @Override
    protected void onRestart() {
        super.onRestart();
        // A cidade pode ter mudado em Ajustes: sem tempo guardado, busca já.
        if (prefs.guardado("tempo", System.currentTimeMillis(), 3 * HORA) == null) ultimaBusca = 0;
    }
}
