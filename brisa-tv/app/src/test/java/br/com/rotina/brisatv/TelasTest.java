package br.com.rotina.brisatv;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;

import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.shadows.ShadowAlertDialog;
import org.robolectric.shadows.ShadowPackageManager;

import java.io.File;
import java.io.FileOutputStream;

/** Confere o comportamento e, de quebra, gera as imagens do catálogo em docs/. */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 34, qualifiers = "pt-rBR-w960dp-h540dp-land-television-xhdpi")
public class TelasTest {
    private static final String TEMPO = "{\"current\":{\"temperature_2m\":24.4,\"weather_code\":2},"
            + "\"daily\":{\"temperature_2m_max\":[28.6],\"temperature_2m_min\":[19.2]}}";
    private static final String BOLSA = "{\"index\":{\"price\":167388.4,\"changePct\":1.40977},\"fx\":{\"price\":5.6466}}";

    private Context c;
    private Prefs prefs;

    @Before
    public void preparar() {
        // TV usa controle remoto, não toque: sem isso nenhum cartão recebe foco.
        InstrumentationRegistry.getInstrumentation().setInTouchMode(false);
        c = RuntimeEnvironment.getApplication();
        prefs = new Prefs(c);
        long agora = System.currentTimeMillis();
        prefs.guardar("tempo", TEMPO, agora);
        prefs.guardar("bolsa", BOLSA, agora);
    }

    private void instalar(String pacote) throws Exception {
        ShadowPackageManager pm = shadowOf(c.getPackageManager());
        ComponentName n = new ComponentName(pacote, pacote + ".Main");
        pm.addActivityIfNotPresent(n);
        IntentFilter f = new IntentFilter(Intent.ACTION_MAIN);
        f.addCategory(Intent.CATEGORY_LEANBACK_LAUNCHER);
        pm.addIntentFilterForActivity(n, f);
    }

    private <T extends Activity> T abrir(Class<T> tela) {
        ActivityController<T> a = Robolectric.buildActivity(tela).setup();
        shadowOf(Looper.getMainLooper()).idle();
        return a.get();
    }

    private void foto(Activity a, String nome) throws Exception {
        View v = a.getWindow().getDecorView();
        Bitmap b = Bitmap.createBitmap(v.getWidth(), v.getHeight(), Bitmap.Config.ARGB_8888);
        v.draw(new Canvas(b));
        assertEquals(1920, b.getWidth());
        File pasta = new File(System.getProperty("telas"));
        pasta.mkdirs();
        try (FileOutputStream o = new FileOutputStream(new File(pasta, nome))) {
            b.compress(Bitmap.CompressFormat.PNG, 100, o);
        }
    }

    private static View marcado(Activity a, String tag) {
        return a.getWindow().getDecorView().findViewWithTag(tag);
    }

    private static AlertDialog menuAberto() {
        shadowOf(Looper.getMainLooper()).idle();
        return ShadowAlertDialog.getLatestAlertDialog();
    }

    private static void escolher(int n) {
        shadowOf(menuAberto()).clickOnItem(n);
        shadowOf(Looper.getMainLooper()).idle();
    }

    private static String proximoSite(Activity a) {
        return shadowOf(a).getNextStartedActivity().getStringExtra("url");
    }

    private void comLoja() {
        ComponentName n = new ComponentName("com.android.vending", "com.android.vending.Main");
        ShadowPackageManager pm = shadowOf(c.getPackageManager());
        pm.addActivityIfNotPresent(n);
        IntentFilter f = new IntentFilter(Intent.ACTION_VIEW);
        f.addCategory(Intent.CATEGORY_DEFAULT);
        f.addDataScheme("market");
        pm.addIntentFilterForActivity(n, f);
    }

    @Test
    public void inicioSoComYoutubeENuvio() throws Exception {
        instalar("com.google.android.youtube.tv");
        instalar("com.nuvio.app");
        MainActivity a = abrir(MainActivity.class);
        assertEquals("youtube", a.getWindow().getCurrentFocus().getTag());
        foto(a, "inicio.png");
        assertNull(marcado(a, "prime"));
        assertEquals("nuvio", a.getWindow().getCurrentFocus().focusSearch(View.FOCUS_RIGHT).getTag());

        marcado(a, "youtube").performClick();
        assertEquals("com.google.android.youtube.tv",
                shadowOf(a).getNextStartedActivity().getComponent().getPackageName());
        marcado(a, "nuvio").performClick();
        assertEquals("com.nuvio.app", shadowOf(a).getNextStartedActivity().getComponent().getPackageName());
    }

    @Test
    public void youtubeSemAppOfereceInstalarOuSite() throws Exception {
        MainActivity a = abrir(MainActivity.class);
        marcado(a, "youtube").performClick(); // sem Play Store: vai direto ao site
        assertEquals("https://www.youtube.com/tv", proximoSite(a));

        comLoja();
        marcado(a, "youtube").performClick();
        escolher(0);
        assertEquals("market://details?id=com.google.android.youtube.tv",
                shadowOf(a).getNextStartedActivity().getDataString());

        instalar("com.google.android.youtube.tv");
        marcado(a, "youtube").performLongClick();
        escolher(0); // Usar sempre o site
        marcado(a, "youtube").performClick();
        assertEquals("https://www.youtube.com/tv", proximoSite(a));
        marcado(a, "youtube").performLongClick();
        assertEquals(2, menuAberto().getListView().getCount()); // sem mover nem esconder
        escolher(1);
        assertEquals("package:com.google.android.youtube.tv",
                shadowOf(a).getNextStartedActivity().getDataString());
    }

    @Test
    public void controleAlcancaTodosOsCartoes() throws Exception {
        for (Servicos.Servico s : Servicos.TODOS.subList(0, 6)) instalar(s.pacotes[0]);
        MainActivity a = abrir(MainActivity.class);
        java.util.Set<Object> vistos = new java.util.HashSet<>();
        java.util.ArrayDeque<View> fila = new java.util.ArrayDeque<>();
        fila.add(a.getWindow().getCurrentFocus());
        View ultimo = null;
        while (!fila.isEmpty()) {
            View v = fila.poll();
            if (!vistos.add(v)) continue;
            ultimo = v;
            for (int d : new int[]{View.FOCUS_LEFT, View.FOCUS_RIGHT, View.FOCUS_UP, View.FOCUS_DOWN}) {
                View p = v.focusSearch(d);
                if (p != null) fila.add(p);
            }
            int[] pos = new int[2];
            v.getLocationOnScreen(pos);
            assertTrue(pos[1] + v.getHeight() <= 1080 - 40); // dentro da margem segura
        }
        assertNotNull(ultimo);
        assertEquals(2 + 6 + 5, vistos.size());
    }

    @Test
    public void moverEEsconder() throws Exception {
        for (Servicos.Servico s : Servicos.TODOS) instalar(s.pacotes[0]);
        MainActivity a = abrir(MainActivity.class);
        marcado(a, "spotify").performLongClick();
        escolher(2);
        assertEquals("spotify", prefs.visiveis().get(0).id);
        assertEquals("spotify", a.getWindow().getCurrentFocus().getTag());

        marcado(a, "spotify").performLongClick();
        escolher(3);
        assertNull(marcado(a, "spotify"));
        assertEquals(7, prefs.visiveis().size());
        assertEquals("youtube", a.getWindow().getCurrentFocus().getTag());

        prefs.restaurarServicos();
        assertEquals("prime", prefs.visiveis().get(0).id);
        assertEquals(8, prefs.visiveis().size());
    }

    @Test
    public void nuvioAbrePlayStoreOuAppInstalado() throws Exception {
        MainActivity a = abrir(MainActivity.class);
        marcado(a, "nuvio").performClick();
        assertEquals("market://details?id=com.nuvio.app", shadowOf(a).getNextStartedActivity().getDataString());
        marcado(a, "nuvio").performLongClick();
        assertEquals(1, menuAberto().getListView().getCount()); // só instalar
        instalar("com.nuvio.tv");
        marcado(a, "nuvio").performClick();
        assertEquals("com.nuvio.tv", shadowOf(a).getNextStartedActivity().getComponent().getPackageName());
    }

    @Test
    public void semPlayStoreNuvioVemDoGithub() {
        shadowOf(RuntimeEnvironment.getApplication()).checkActivities(true);
        MainActivity a = abrir(MainActivity.class);
        marcado(a, "nuvio").performClick();
        Intent i = shadowOf(a).getNextStartedActivity();
        assertEquals("NuvioMedia/NuvioTV", i.getStringExtra("projeto"));
        assertEquals("com.nuvio.tv", i.getStringExtra("pacote"));
    }

    @Test
    public void resultadoDaInstalacaoNaoBaixaDeNovo() {
        Intent i = new Intent(c, InstalarActivity.class).setAction("br.com.rotina.brisatv.RESULTADO")
                .putExtra(android.content.pm.PackageInstaller.EXTRA_STATUS,
                        android.content.pm.PackageInstaller.STATUS_SUCCESS);
        InstalarActivity a = Robolectric.buildActivity(InstalarActivity.class, i).create().get();
        assertTrue(a.isFinishing());
        assertTrue(c.getPackageManager().getPackageInstaller().getMySessions().isEmpty());
    }

    @Test
    public void escolheApkDoProcessador() throws Exception {
        String j = "{\"assets\":[";
        for (String n : new String[]{"app-x86_64.apk", "app-x86.apk", "app-universal.apk", "app-arm64-v8a.apk", "x.zip"}) {
            j += "{\"name\":\"" + n + "\",\"browser_download_url\":\"https://e/" + n + "\"},";
        }
        j = j.substring(0, j.length() - 1) + "]}";
        assertEquals("https://e/app-arm64-v8a.apk", InstalarActivity.escolherApk(j, new String[]{"arm64-v8a"}));
        assertEquals("https://e/app-x86.apk", InstalarActivity.escolherApk(j, new String[]{"x86"}));
        assertEquals("https://e/app-universal.apk", InstalarActivity.escolherApk(j, new String[]{"armeabi-v7a"}));
        assertNull(InstalarActivity.escolherApk("{\"assets\":[]}", new String[]{"x86"}));
    }

    @Test
    public void baixarApps() throws Exception {
        BaixarActivity a = abrir(BaixarActivity.class);
        foto(a, "baixar.png");
        ViewGroup col = (ViewGroup) a.getWindow().getCurrentFocus().getParent();
        assertEquals(1 + 2 + BaixarActivity.SUGESTOES.length + Servicos.TODOS.size(), col.getChildCount());
        col.getChildAt(4).performClick();
        assertEquals("market://details?id=com.nuvio.app", shadowOf(a).getNextStartedActivity().getDataString());
        assertTrue(BaixarActivity.linkValido("https://nuvio.tv/app.apk"));
        assertFalse(BaixarActivity.linkValido("http://nuvio.tv/app.apk"));
        assertFalse(BaixarActivity.linkValido("https://"));
        assertFalse(BaixarActivity.linkValido("file:///sdcard/a.apk"));
    }

    @Test
    public void ponteiroMoveClicaERola() throws Exception {
        java.util.List<Integer> acoes = new java.util.ArrayList<>();
        Activity a = Robolectric.buildActivity(Activity.class).setup().get();
        View alvo = new View(a) {
            @Override
            public boolean dispatchTouchEvent(MotionEvent e) {
                acoes.add(e.getActionMasked());
                return true;
            }

            @Override
            public boolean dispatchGenericMotionEvent(MotionEvent e) {
                acoes.add(e.getAxisValue(MotionEvent.AXIS_VSCROLL) < 0 ? 100 : 101);
                return true;
            }
        };
        Ponteiro p = new Ponteiro(a, alvo);
        p.layout(0, 0, 1920, 1080);
        assertEquals(960, p.x, 0);
        p.tecla(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_DPAD_RIGHT));
        assertEquals(976, p.x, 0);
        p.tecla(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_DPAD_CENTER));
        p.tecla(new KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_DPAD_CENTER));
        assertEquals(java.util.Arrays.asList(MotionEvent.ACTION_DOWN, MotionEvent.ACTION_UP), acoes);
        for (int n = 0; n < 200; n++) p.tecla(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_DPAD_DOWN));
        assertEquals(1079, p.y, 0);
        assertEquals(100, (int) acoes.get(acoes.size() - 1)); // rolou para baixo
        assertFalse(p.tecla(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_A)));
    }

    @Test
    public void siteTrataVoltarEIdentificacao() {
        String caixa = "Mozilla/5.0 (Linux; Android 9; BOX; wv) Version/4.0 Chrome/83.0.1 Mobile Safari/537.36";
        assertFalse(SiteActivity.identificacao(caixa, true).contains("Mobile"));
        assertTrue(SiteActivity.identificacao(caixa, false).contains("X11; Linux x86_64) "));
        assertTrue(SiteActivity.identificacao(caixa, false).contains("Chrome/83.0.1 "));

        Intent i = new Intent(c, SiteActivity.class).putExtra("url", "https://pluto.tv");
        SiteActivity a = Robolectric.buildActivity(SiteActivity.class, i).setup().get();
        a.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_BACK));
        assertFalse(a.isFinishing());
        a.dispatchKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_BACK));
        assertTrue(a.isFinishing());
    }

    @Test
    public void verificacaoApontaProblemas() throws Exception {
        assertTrue(VerificarActivity.avaliarHora(60_000).ok);
        assertFalse(VerificarActivity.avaliarHora(-86_400_000L * 365).ok);
        assertFalse(VerificarActivity.avaliarEspaco(300_000_000L).ok);
        assertFalse(VerificarActivity.avaliarYoutube("com.google.android.youtube").ok);
        assertTrue(VerificarActivity.avaliarProtecao("L1").ok);
        assertFalse(VerificarActivity.avaliarProtecao("L3").ok);
        assertFalse(VerificarActivity.avaliarWebView("52.0.2743").ok);
        assertFalse(VerificarActivity.avaliarWebView(null).ok);
        assertTrue(VerificarActivity.avaliarWebView("120.0.6099").ok);
        byte[] ntp = new byte[48];
        java.nio.ByteBuffer.wrap(ntp).putInt(40, (int) (2_208_988_800L + 1_800_000_000L));
        assertEquals(1_800_000_000_000L, VerificarActivity.lerNtp(ntp));

        VerificarActivity a = abrir(VerificarActivity.class);
        a.mostrar(java.util.Arrays.asList(
                new VerificarActivity.Item(true, "Internet funcionando", "Conexão respondendo", null),
                VerificarActivity.avaliarHora(86_400_000L),
                VerificarActivity.avaliarEspaco(5_200_000_000L),
                VerificarActivity.avaliarProtecao("L3"),
                VerificarActivity.avaliarYoutube(null)));
        shadowOf(Looper.getMainLooper()).idle();
        foto(a, "verificar.png");
    }

    @Test
    public void ajustesLigaTelaInicial() throws Exception {
        AjustesActivity a = abrir(AjustesActivity.class);
        foto(a, "ajustes.png");
        assertFalse(AjustesActivity.ehTelaInicial(c));
        ViewGroup col = (ViewGroup) a.getWindow().getCurrentFocus().getParent();
        col.getChildAt(2).performClick();
        assertTrue(AjustesActivity.ehTelaInicial(c));
    }

    @Test
    public void novidadesEApps() throws Exception {
        foto(abrir(NovidadesActivity.class), "novidades.png");
        instalar("com.exemplo.radio");
        instalar("com.netflix.ninja");
        AppsActivity a = abrir(AppsActivity.class);
        assertEquals(2, Apps.todos(a).size());
        assertNotNull(a.getWindow().getCurrentFocus());
    }

    @Test
    public void leituraDosDados() throws Exception {
        assertEquals("24°", Dados.lerTempo(TEMPO)[0]);
        assertEquals("Poucas nuvens, máx. 29° e mín. 19°", Dados.lerTempo(TEMPO)[1]);
        assertEquals("Ibovespa 167.388 (+1,41%), dólar R$ 5,65", Dados.lerBolsa(BOLSA));
        assertTrue(Dados.lerCidades("{}").isEmpty());
        assertTrue(Dados.urlTempo(-23.5f, -46.6f).contains("latitude=-23.5000&longitude=-46.6000"));
    }

    @Test
    @Config(sdk = 21, qualifiers = "pt-rBR-w960dp-h540dp-land-television-xhdpi")
    @GraphicsMode(GraphicsMode.Mode.LEGACY)
    public void abreEmAndroidAntigo() {
        assertNotNull(abrir(MainActivity.class).getWindow().getCurrentFocus());
        assertNotNull(abrir(AjustesActivity.class).getWindow().getCurrentFocus());
    }
}
