package br.com.rotina.brisatv;

import android.annotation.TargetApi;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** Baixa um APK e entrega ao instalador do Android, que sempre pede a confirmação do usuário. */
public class InstalarActivity extends Activity {
    private static final String LINK = "link";
    private static final String PROJETO = "projeto";
    private static final String PACOTE = "pacote";
    private static final String RESULTADO = "br.com.rotina.brisatv.RESULTADO";

    private TextView estado;
    private boolean comecou;
    private boolean pediuPermissao;
    private volatile boolean cancelado;

    static void porLink(Context c, String link) {
        c.startActivity(new Intent(c, InstalarActivity.class).putExtra(LINK, link));
    }

    /** Última versão publicada pelo projeto no GitHub; só aceita o pacote esperado. */
    static void porProjeto(Context c, String projeto, String pacote) {
        c.startActivity(new Intent(c, InstalarActivity.class).putExtra(PROJETO, projeto).putExtra(PACOTE, pacote));
    }

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout col = Ui.pagina(this, "Instalar app");
        estado = Ui.texto(this, "Preparando...", 20, Ui.CLARO);
        col.addView(estado);
        TextView dica = Ui.texto(this, "Aperte Voltar para cancelar.", 15, Ui.SUAVE);
        dica.setPadding(0, Ui.dp(this, 10), 0, 0);
        col.addView(dica);
        // O Android pode recriar a tela só para entregar o resultado: não é um download novo.
        if (RESULTADO.equals(getIntent().getAction())) {
            comecou = true;
            tratar(getIntent());
        } else if (b != null) {
            finish();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (comecou || isFinishing()) return;
        if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
            pedirPermissao();
            return;
        }
        comecou = true;
        new Thread(this::baixarEInstalar).start();
    }

    @TargetApi(26)
    private void pedirPermissao() {
        if (pediuPermissao) {
            estado.setText("Sem a permissão \"instalar apps desconhecidos\" para a Brisa TV, não dá para continuar.");
            return;
        }
        pediuPermissao = true;
        Apps.aviso(this, "Permita que a Brisa TV instale apps e aperte Voltar.");
        Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName()));
        if (!Apps.iniciar(this, i) && !Apps.iniciar(this, new Intent(Settings.ACTION_SECURITY_SETTINGS))) {
            estado.setText("Permita \"instalar apps desconhecidos\" para a Brisa TV nas configurações do aparelho.");
        }
    }

    private void baixarEInstalar() {
        PackageInstaller instalador = getPackageManager().getPackageInstaller();
        int id = -1;
        try {
            String link = getIntent().getStringExtra(LINK);
            String projeto = getIntent().getStringExtra(PROJETO);
            if (projeto != null) {
                link = escolherApk(Dados.baixar("https://api.github.com/repos/" + projeto + "/releases/latest"),
                        Build.SUPPORTED_ABIS);
                if (link == null) throw new IOException("sem APK para este aparelho");
            }
            PackageInstaller.SessionParams p =
                    new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            if (getIntent().hasExtra(PACOTE)) p.setAppPackageName(getIntent().getStringExtra(PACOTE));
            id = instalador.createSession(p);
            try (PackageInstaller.Session s = instalador.openSession(id)) {
                copiar(link, s);
                if (cancelado) {
                    s.abandon();
                    return;
                }
                Intent volta = new Intent(this, InstalarActivity.class).setAction(RESULTADO)
                        .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                int f = PendingIntent.FLAG_UPDATE_CURRENT
                        | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                s.commit(PendingIntent.getActivity(this, id, volta, f).getIntentSender());
                mostrar("Confirme a instalação na tela do Android.");
            }
        } catch (IOException | JSONException | RuntimeException e) {
            if (id != -1) {
                try {
                    instalador.abandonSession(id);
                } catch (RuntimeException ignorado) {
                    // A sessão já tinha sido encerrada.
                }
            }
            mostrar("Não consegui baixar. Confira a internet, o link e o espaço livre. (" + e.getMessage() + ")");
        }
    }

    private void copiar(String link, PackageInstaller.Session s) throws IOException {
        HttpURLConnection con = (HttpURLConnection) new URL(link).openConnection();
        con.setConnectTimeout(15_000);
        con.setReadTimeout(30_000);
        try {
            if (con.getResponseCode() != 200) throw new IOException("HTTP " + con.getResponseCode());
            String tipo = con.getContentType();
            if (tipo != null && tipo.startsWith("text/")) throw new IOException("o link abre uma página, não um APK");
            long total = Build.VERSION.SDK_INT >= 24 ? con.getContentLengthLong() : con.getContentLength();
            try (InputStream in = con.getInputStream(); OutputStream out = s.openWrite("app.apk", 0, total)) {
                byte[] b = new byte[65536];
                long feito = 0;
                int ultimo = -1;
                for (int n; !cancelado && (n = in.read(b)) > 0; ) {
                    out.write(b, 0, n);
                    feito += n;
                    int parte = (int) (total > 0 ? feito * 100 / total : feito >> 20);
                    if (parte != ultimo) {
                        ultimo = parte;
                        mostrar("Baixando: " + parte + (total > 0 ? "%" : " MB"));
                    }
                }
                s.fsync(out);
            }
        } finally {
            con.disconnect();
        }
    }

    /** O APK do processador do aparelho; se não houver, o universal. */
    static String escolherApk(String json, String[] processadores) throws JSONException {
        JSONArray arquivos = new JSONObject(json).getJSONArray("assets");
        String[] procurar = new String[processadores.length + 1];
        System.arraycopy(processadores, 0, procurar, 0, processadores.length);
        procurar[processadores.length] = "universal";
        for (String p : procurar) {
            for (int n = 0; n < arquivos.length(); n++) {
                String nome = arquivos.getJSONObject(n).getString("name").toLowerCase(java.util.Locale.ROOT);
                // "x86" também aparece dentro de "x86_64".
                if (p.equals("x86") && nome.contains("x86_64")) continue;
                if (nome.endsWith(".apk") && nome.contains(p)) {
                    return arquivos.getJSONObject(n).getString("browser_download_url");
                }
            }
        }
        return null;
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        if (RESULTADO.equals(i.getAction())) tratar(i);
    }

    @SuppressWarnings("deprecation")
    private void tratar(Intent i) {
        int r = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (r == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirmar = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (confirmar == null || !Apps.iniciar(this, confirmar)) estado.setText("O aparelho bloqueou a instalação.");
        } else if (r == PackageInstaller.STATUS_SUCCESS) {
            Apps.aviso(this, "App instalado.");
            finish();
        } else if (r == PackageInstaller.STATUS_FAILURE_ABORTED) {
            finish();
        } else {
            estado.setText("O Android não instalou: "
                    + i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
        }
    }

    private void mostrar(String texto) {
        runOnUiThread(() -> estado.setText(texto));
    }

    @Override
    protected void onDestroy() {
        cancelado = true;
        super.onDestroy();
    }
}
