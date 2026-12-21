package br.com.rotina.brisatv;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.provider.Settings;
import android.widget.Toast;

import java.text.Collator;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/** Encontra, abre e manda instalar os outros apps do aparelho. */
final class Apps {
    /** Prefere a versão de TV do app; cai para a de celular se for a única. */
    static Intent abertura(PackageManager pm, String pacote) {
        Intent i = pm.getLeanbackLaunchIntentForPackage(pacote);
        return i != null ? i : pm.getLaunchIntentForPackage(pacote);
    }

    static String instalado(PackageManager pm, Servicos.Servico s) {
        for (String p : s.pacotes) if (abertura(pm, p) != null) return p;
        return null;
    }

    static void abrir(Activity a, String pacote) {
        Intent i = abertura(a.getPackageManager(), pacote);
        if (i == null || !iniciar(a, i)) aviso(a, "Não consegui abrir este app.");
    }

    static boolean temLoja(PackageManager pm) {
        return new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=x")).resolveActivity(pm) != null;
    }

    static void abrirLoja(Activity a, Servicos.Servico s) {
        Intent loja = new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + s.pacotes[0]));
        if (iniciar(a, loja)) return;
        if (s == Servicos.NUVIO) InstalarActivity.porProjeto(a, "NuvioMedia/NuvioTV", "com.nuvio.tv");
        else aviso(a, "Este aparelho não tem a Play Store. Instale o " + s.nome + " pela loja dele.");
    }

    /** Tela do Android com "Limpar dados", "Forçar parada" e "Desinstalar atualizações". */
    static void abrirDetalhes(Activity a, String pacote) {
        Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + pacote));
        if (!iniciar(a, i)) aviso(a, "Abra Configurações > Apps no menu do aparelho.");
    }

    /** Tudo que dá para abrir no aparelho, sem repetição e em ordem alfabética. */
    static List<ResolveInfo> todos(Activity a) {
        PackageManager pm = a.getPackageManager();
        Map<String, ResolveInfo> porPacote = new LinkedHashMap<>();
        for (String categoria : new String[]{Intent.CATEGORY_LEANBACK_LAUNCHER, Intent.CATEGORY_LAUNCHER}) {
            Intent i = new Intent(Intent.ACTION_MAIN).addCategory(categoria);
            for (ResolveInfo r : pm.queryIntentActivities(i, 0)) {
                String p = r.activityInfo.packageName;
                if (!p.equals(a.getPackageName()) && !porPacote.containsKey(p)) porPacote.put(p, r);
            }
        }
        List<ResolveInfo> lista = new ArrayList<>(porPacote.values());
        Collator ordem = Collator.getInstance(new Locale("pt", "BR"));
        Collections.sort(lista, (x, y) ->
                ordem.compare(x.loadLabel(pm).toString(), y.loadLabel(pm).toString()));
        return lista;
    }

    static boolean iniciar(Activity a, Intent i) {
        try {
            a.startActivity(i);
            return true;
        } catch (ActivityNotFoundException | SecurityException e) {
            return false;
        }
    }

    static void aviso(Activity a, String texto) {
        Toast.makeText(a, texto, Toast.LENGTH_LONG).show();
    }

    private Apps() {}
}
