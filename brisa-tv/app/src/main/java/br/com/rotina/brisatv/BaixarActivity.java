package br.com.rotina.brisatv;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.widget.EditText;
import android.widget.LinearLayout;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Busca e instalação de outros apps: Play Store primeiro, link direto como alternativa. */
public class BaixarActivity extends Activity {
    /** Apps com versão para TV na Play Store. */
    static final Servicos.Servico[] SUGESTOES = {
            Servicos.YOUTUBE,
            Servicos.NUVIO,
            Servicos.VLC,
            app("Kodi", "Central de filmes, músicas e fotos guardados em casa", "org.xbmc.kodi"),
            app("Plex", "Sua biblioteca de filmes e canais grátis", "com.plexapp.android"),
            app("Jellyfin", "Seu próprio servidor de filmes, gratuito", "org.jellyfin.androidtv"),
            app("Crunchyroll", "Animes", "com.crunchyroll.crunchyroid"),
            app("YouTube Music", "Músicas do YouTube", "com.google.android.youtube.tvmusic"),
            app("X-plore", "Gerenciador de arquivos, abre APK do pendrive", "com.lonelycatgames.Xplore"),
            app("BrowseHere", "Navegador de internet feito para TV", "com.tcl.browser"),
    };

    private static Servicos.Servico app(String nome, String descricao, String pacote) {
        return new Servicos.Servico(nome, nome, descricao, 0, 0, null, pacote);
    }

    @Override
    protected void onStart() {
        super.onStart();
        // Refaz ao voltar da loja, para marcar o que acabou de ser instalado.
        LinearLayout col = Ui.pagina(this, "Baixar apps");
        int primeira = col.getChildCount();
        col.addView(Ui.opcao(this, "Buscar na Play Store", "Digite o nome; ela mostra o que serve para o seu aparelho",
                () -> perguntar("Buscar app", "Nome do app", "", InputType.TYPE_CLASS_TEXT, this::buscar)));
        col.addView(Ui.opcao(this, "Instalar por link", "Para um APK que não está na loja. Use só o site oficial do app",
                () -> perguntar("Link do APK", "https://", "https://",
                        InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI, this::porLink)));
        List<Servicos.Servico> lista = new ArrayList<>(Arrays.asList(SUGESTOES));
        lista.addAll(2, Servicos.TODOS); // Streamings logo depois do YouTube e do Nuvio.
        for (Servicos.Servico s : lista) {
            String pacote = Apps.instalado(getPackageManager(), s);
            col.addView(Ui.opcao(this, s.nome + (pacote == null ? "" : "  ✓ instalado"),
                    s.descricao == null ? "Streaming" : s.descricao, () -> {
                if (pacote == null) Apps.abrirLoja(this, s);
                else Apps.abrir(this, pacote);
            }));
        }
        Ui.focar(col.getChildAt(primeira));
    }

    private interface Resposta {
        void usar(String texto);
    }

    private void perguntar(String titulo, String dica, String inicial, int tipo, Resposta r) {
        EditText campo = new EditText(this);
        campo.setHint(dica);
        campo.setSingleLine(true);
        campo.setInputType(tipo);
        campo.setText(inicial);
        campo.setSelection(inicial.length());
        LinearLayout caixa = new LinearLayout(this);
        caixa.setPadding(Ui.dp(this, 20), Ui.dp(this, 8), Ui.dp(this, 20), 0);
        caixa.addView(campo, new LinearLayout.LayoutParams(-1, -2));
        new AlertDialog.Builder(this)
                .setTitle(titulo)
                .setView(caixa)
                .setPositiveButton("Continuar", (d, n) -> r.usar(campo.getText().toString().trim()))
                .setNegativeButton("Cancelar", null)
                .show();
    }

    private void buscar(String nome) {
        if (nome.isEmpty()) return;
        Uri u = Uri.parse("market://search?c=apps&q=" + Uri.encode(nome));
        if (!Apps.iniciar(this, new Intent(Intent.ACTION_VIEW, u))) {
            Apps.aviso(this, "Este aparelho não tem a Play Store. Use \"Instalar por link\".");
        }
    }

    private void porLink(String link) {
        if (!linkValido(link)) {
            Apps.aviso(this, "O link precisa começar com https://");
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("Baixar de " + Uri.parse(link).getHost() + "?")
                .setMessage("Um APK de site desconhecido pode trazer vírus. Continue só se este for o site oficial do app.")
                .setPositiveButton("Baixar", (d, n) -> InstalarActivity.porLink(this, link))
                .setNegativeButton("Cancelar", null)
                .show();
    }

    static boolean linkValido(String link) {
        Uri u = Uri.parse(link);
        return "https".equalsIgnoreCase(u.getScheme()) && u.getHost() != null && u.getHost().contains(".");
    }
}
