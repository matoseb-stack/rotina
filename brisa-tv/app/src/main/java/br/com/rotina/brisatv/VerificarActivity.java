package br.com.rotina.brisatv;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.media.MediaDrm;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.StatFs;
import android.provider.Settings;
import android.view.View;
import android.widget.LinearLayout;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

/** Procura no aparelho as causas mais comuns de problema em TV Box e diz o que fazer. */
public class VerificarActivity extends Activity {
    static final class Item {
        final boolean ok;
        final String titulo;
        final String detalhe;
        /** Tela do Android que resolve, ou null. */
        final String acao;

        Item(boolean ok, String titulo, String detalhe, String acao) {
            this.ok = ok;
            this.titulo = titulo;
            this.detalhe = detalhe;
            this.acao = acao;
        }
    }

    private static final UUID WIDEVINE = new UUID(0xEDEF8BA979D64ACEL, 0xA3C827DCD51D21EDL);

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout col = Ui.pagina(this, "Verificar aparelho");
        col.addView(Ui.texto(this, "Verificando...", 18, Ui.SUAVE));
        new Thread(() -> {
            List<Item> itens = verificar();
            runOnUiThread(() -> {
                if (!isFinishing()) mostrar(itens);
            });
        }).start();
    }

    void mostrar(List<Item> itens) {
        LinearLayout col = Ui.pagina(this, "Verificar aparelho");
        View primeiro = null;
        // Problemas primeiro.
        for (boolean ok : new boolean[]{false, true}) {
            for (Item i : itens) {
                if (i.ok != ok) continue;
                View v = Ui.opcao(this, (i.ok ? "✓  " : "!  ") + i.titulo, i.detalhe, () -> {
                    if (i.acao != null && !Apps.iniciar(this, new Intent(i.acao))) {
                        Apps.iniciar(this, new Intent(Settings.ACTION_SETTINGS));
                    }
                });
                if (!i.ok) ((android.widget.TextView) ((LinearLayout) v).getChildAt(0)).setTextColor(Ui.FOCO);
                col.addView(v);
                if (primeiro == null) primeiro = v;
            }
        }
        if (primeiro != null) Ui.focar(primeiro);
    }

    private List<Item> verificar() {
        PackageManager pm = getPackageManager();
        Long certa = horaDaInternet();
        ActivityManager.MemoryInfo m = new ActivityManager.MemoryInfo();
        ((ActivityManager) getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(m);
        long livre = new StatFs(Environment.getDataDirectory().getPath()).getAvailableBytes();
        List<Item> l = new ArrayList<>();
        l.add(certa != null ? new Item(true, "Internet funcionando", "Conexão respondendo", null)
                : new Item(false, "Sem resposta da internet",
                "Confira o Wi-Fi ou use cabo de rede. Aperte OK para abrir.", Settings.ACTION_WIFI_SETTINGS));
        if (certa != null) l.add(avaliarHora(System.currentTimeMillis() - certa));
        l.add(avaliarEspaco(livre));
        l.add(avaliarMemoria(m.totalMem));
        l.add(avaliarYoutube(Apps.instalado(pm, Servicos.YOUTUBE)));
        l.add(avaliarProtecao(nivelWidevine()));
        l.add(versao(pm, "com.android.vending") != null
                ? new Item(true, "Play Store presente", "Prefira sempre instalar os apps por ela", null)
                : new Item(false, "Sem Play Store", "O aparelho não parece certificado. Se um app não instalar,"
                + " segure OK no logotipo e escolha \"Abrir pelo site\".", null));
        l.add(avaliarWebView(Build.VERSION.SDK_INT >= 26 && WebViewAtual.versao() != null
                ? WebViewAtual.versao() : versao(pm, "com.google.android.webview")));
        l.add(new Item(Build.VERSION.SDK_INT >= 26, "Android " + Build.VERSION.RELEASE,
                Build.VERSION.SDK_INT >= 26 ? "Versão aceita pela maioria dos streamings"
                        : "Versão antiga: alguns streamings podem não instalar mais", null));
        return l;
    }

    /** Isolado para o Android antigo não carregar um método que não existe nele. */
    private static final class WebViewAtual {
        static String versao() {
            if (Build.VERSION.SDK_INT < 26) return null;
            PackageInfo p = android.webkit.WebView.getCurrentWebViewPackage();
            return p == null ? null : p.versionName;
        }
    }

    static Item avaliarHora(long diferencaMs) {
        return Math.abs(diferencaMs) < 5 * 60_000
                ? new Item(true, "Data e hora certas", "Hora errada faz os streamings recusarem a conexão", null)
                : new Item(false, "Data ou hora errada", "É uma causa comum de YouTube que não abre."
                + " Ligue a hora automática. Aperte OK para abrir.", Settings.ACTION_DATE_SETTINGS);
    }

    static Item avaliarEspaco(long bytes) {
        String s = gb(bytes) + " livres";
        return bytes >= 1L << 30 ? new Item(true, "Espaço: " + s, "Suficiente para atualizar os apps", null)
                : new Item(false, "Pouco espaço: " + s, "Os apps podem travar ou não atualizar."
                + " Apague o que não usa. Aperte OK para abrir.", Settings.ACTION_INTERNAL_STORAGE_SETTINGS);
    }

    static Item avaliarMemoria(long bytes) {
        return bytes >= 1_500_000_000L ? new Item(true, "Memória: " + gb(bytes), "Suficiente", null)
                : new Item(false, "Pouca memória: " + gb(bytes),
                "Use um app por vez e reinicie o aparelho se ficar lento", null);
    }

    static Item avaliarYoutube(String pacote) {
        if (pacote == null) {
            return new Item(true, "YouTube pelo site", "O app não está instalado; a Brisa TV abre a versão de TV do site",
                    null);
        }
        return pacote.equals(Servicos.YOUTUBE.pacotes[0])
                ? new Item(true, "YouTube para TV instalado", "Se ele pedir para atualizar ou não abrir,"
                + " segure OK no logotipo e escolha usar o site", null)
                : new Item(false, "YouTube de celular instalado", "Ele não foi feito para controle remoto."
                + " Segure OK no logotipo e escolha usar o site.", null);
    }

    static Item avaliarProtecao(String nivel) {
        if ("L1".equals(nivel)) {
            return new Item(true, "Proteção de vídeo L1", "Aceita HD, se o streaming também aprovar o aparelho", null);
        }
        return new Item(false, nivel == null ? "Sem proteção de vídeo" : "Proteção de vídeo " + nivel,
                nivel == null ? "Netflix, Prime Video e parecidos não devem tocar neste aparelho"
                        : "Netflix, Prime Video e parecidos costumam ficar em qualidade baixa. É limite do aparelho.",
                null);
    }

    static Item avaliarWebView(String versao) {
        int n = 0;
        try {
            if (versao != null) n = Integer.parseInt(versao.split("\\.")[0]);
        } catch (NumberFormatException ignorado) {
            // Versão fora do padrão: trata como desconhecida.
        }
        return n >= 80 ? new Item(true, "Navegador interno " + n, "Usado para abrir os sites", null)
                : new Item(false, "Navegador interno " + (n == 0 ? "não encontrado" : n + ", antigo"),
                "Atualize o \"Android System WebView\" na Play Store, senão os sites podem falhar", null);
    }

    private static String gb(long bytes) {
        return String.format(new Locale("pt", "BR"), "%.1f GB", bytes / 1e9);
    }

    private static String versao(PackageManager pm, String pacote) {
        try {
            return String.valueOf(pm.getPackageInfo(pacote, 0).versionName);
        } catch (PackageManager.NameNotFoundException e) {
            return null;
        }
    }

    private static String nivelWidevine() {
        MediaDrm drm = null;
        try {
            drm = new MediaDrm(WIDEVINE);
            return drm.getPropertyString("securityLevel");
        } catch (Exception e) {
            return null; // Cada fabricante falha de um jeito; todos significam "não tem".
        } finally {
            if (drm != null) drm.release();
        }
    }

    /** Hora por NTP: funciona mesmo com o relógio errado, quando o HTTPS falha. */
    private static Long horaDaInternet() {
        for (String servidor : new String[]{"time.google.com", "pool.ntp.org"}) {
            try (DatagramSocket s = new DatagramSocket()) {
                s.setSoTimeout(4_000);
                byte[] b = new byte[48];
                b[0] = 0x1B;
                s.send(new DatagramPacket(b, 48, InetAddress.getByName(servidor), 123));
                s.receive(new DatagramPacket(b, 48));
                return lerNtp(b);
            } catch (IOException ignorado) {
                // Tenta o próximo servidor.
            }
        }
        return null;
    }

    static long lerNtp(byte[] resposta) {
        long segundos = ByteBuffer.wrap(resposta).getInt(40) & 0xFFFFFFFFL;
        return (segundos - 2_208_988_800L) * 1000;
    }
}
